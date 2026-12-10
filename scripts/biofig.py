"""biofig: mechanism / pathway figure builder (stdlib only).

Commands are small and composable; each prints a compact JSON summary so an
agent can decide the next step without re-reading the whole figure.

  python3 biofig.py ingest    --case /input/case.json --out /app/work
  python3 biofig.py init-spec --case /input/case.json --out /app/work/spec.json
  python3 biofig.py plan      --spec /app/work/spec.json
  python3 biofig.py render    --spec /app/work/spec.json --out /app/output
  python3 biofig.py validate  --spec /app/work/spec.json --out /app/output
  python3 biofig.py result    --case /input/case.json --spec /app/work/spec.json --out /app/output
  python3 biofig.py all       --case /input/case.json --spec /app/work/spec.json --out /app/output
  python3 biofig.py edit      --svg /app/output/figure.svg --changes changes.json --out /app/output
  python3 biofig.py outline   --svg /app/output/figure.svg
  python3 biofig.py selfcheck --out /tmp/biofig-check
"""

import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mechlib import draw, edit, export, layout as layout_mod, lexicon, model  # noqa: E402
from mechlib import result as result_mod, svgout, validate  # noqa: E402

VERSION = "1.0"


def _emit(obj, quiet=False):
    if quiet:
        return
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.stdout.write(json.dumps(obj, ensure_ascii=True, indent=2) + "\n")


def _mkdir(path):
    if path and not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)
    return path


def _facts(layout, spec):
    return {
        "entities": len(layout["nodes"]),
        "relations": len(layout["edges"]),
        "columns": layout["layers"],
        "canvas_px": [round(layout["width"]), round(layout["height"])],
        "compartments": [b["id"] for b in layout["bands"]],
        "semantics": {s: sum(1 for e in layout["edges"] if e["semantic"] == s)
                      for s in spec.semantic_usage()},
        "unknown_relations": [e["id"] for e in layout["edges"]
                              if e["semantic"] == "unknown"],
        "feedback_relations": [e["id"] for e in layout["edges"] if e["feedback"]],
        "issues": layout["issues"],
    }


# ---------------------------------------------------------------- ingest ----
def _scan(path, out_dir, depth=3):
    """Describe the case file without assuming its schema."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    try:
        data = json.loads(raw)
        parsed = True
    except ValueError:
        data, parsed = None, False
    info = {"case_path": path, "bytes": len(raw.encode("utf-8")),
            "json_valid": parsed,
            "top_level_keys": sorted(data.keys()) if isinstance(data, dict) else None}
    if parsed:
        contract = None
        if isinstance(data, dict):
            contract = data.get("output_contract") or data.get("contract")
        info["output_contract"] = contract
        info["case_id"] = data.get("case_id") if isinstance(data, dict) else None
        blobs = []

        def walk(node, trail):
            if len(trail) > depth:
                return
            if isinstance(node, dict):
                for k, v in node.items():
                    walk(v, trail + [str(k)])
            elif isinstance(node, list):
                for i, v in enumerate(node[:12]):
                    walk(v, trail + ["[%d]" % i])
            elif isinstance(node, str) and len(node) > 120:
                blobs.append({"path": ".".join(trail), "chars": len(node),
                              "head": node[:160].replace("\n", " ")})
        walk(data, [])
        info["long_text_fields"] = blobs[:20]
        info["materials"] = _find_files(os.path.dirname(os.path.abspath(path)))
    if out_dir:
        _mkdir(out_dir)
        with open(os.path.join(out_dir, "case_scan.json"), "w", encoding="utf-8") as fh:
            json.dump(info, fh, ensure_ascii=False, indent=2)
    return info


def _find_files(root, limit=60):
    out = []
    for base, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(base, f)
            try:
                rel = os.path.relpath(p, root)
                out.append({"path": rel, "bytes": os.path.getsize(p)})
            except OSError:
                continue
            if len(out) >= limit:
                return out
    return out


def cmd_ingest(args):
    info = _scan(args.case, args.out)
    _emit(info)
    return 0


# ------------------------------------------------------------- init-spec ----
DEFAULT_SPEC = {
    "spec_version": "1.0",
    "case_id": None,
    "title": "Mechanism figure",
    "subtitle": "",
    "figure": {"width_px": 1240, "height_px": 860, "dpi_export": 300,
               "font_family": "DejaVu Sans"},
    "compartments": [{"id": "cell", "label": "Cell", "kind": "cell", "order": 0}],
    "entities": [],
    "relations": [],
    "sources": {},
    "encodings": [],
    "unknowns": [],
    "assumptions": [],
    "_todo": ["replace the default compartment with the compartments the material "
              "actually distinguishes, top to bottom",
              "one entity per molecular species; keep gene and protein apart",
              "one relation per statement, with the material's own verb",
              "sources: id -> {kind, ref, locator} for every claim drawn"],
}


def cmd_init_spec(args):
    spec = json.loads(json.dumps(DEFAULT_SPEC))
    case = None
    if args.case and os.path.exists(args.case):
        with open(args.case, "r", encoding="utf-8") as fh:
            try:
                case = json.load(fh)
            except ValueError:
                case = None
    if isinstance(case, dict):
        spec["case_id"] = case.get("case_id") or case.get("id")
        contract = case.get("output_contract") or case.get("contract")
        if contract:
            spec["output_contract"] = contract
        if case.get("title"):
            spec["title"] = case["title"]
    if args.title:
        spec["title"] = args.title
    _mkdir(os.path.dirname(os.path.abspath(args.out)))
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    _emit({"spec": args.out, "case_id": spec["case_id"],
           "contract_fields": sorted((spec.get("output_contract") or {}) .keys())
           if isinstance(spec.get("output_contract"), dict) else None,
           "todo": spec["_todo"]})
    return 0


# ------------------------------------------------------------------ plan ----
def cmd_plan(args):
    spec = model.load(args.spec)
    lay = layout_mod.build(spec)
    facts = _facts(lay, spec)
    facts["spec_summary"] = spec.summary()
    _emit(facts)
    return 0 if not [i for i in lay["issues"] if i["level"] == "error"] else 2


# ---------------------------------------------------------------- render ----
def _render(spec, out_dir, basename, dpi, do_png=True, page_mm=None):
    _mkdir(out_dir)
    lay = layout_mod.build(spec)
    ops = draw.ops_for(lay)
    svg_path = os.path.join(out_dir, basename + ".svg")
    pdf_path = os.path.join(out_dir, basename + ".pdf")
    png_path = os.path.join(out_dir, basename + ".png")

    lay["font"] = spec.font
    meta = {"title": spec.title, "case_id": spec.case_id, "version": VERSION,
            "spec_sha1": _file_sha1(spec.path) if spec.path else None,
            "sources": sorted(spec.evidence_ids()),
            "_ops": ops}
    for o in ops:
        if o["op"] == "text":
            o.setdefault("family", spec.font +
                         ", Liberation Sans, Arial, Helvetica, sans-serif")
    svg_man = svgout.write(ops, lay, svg_path, meta={k: v for k, v in meta.items()
                                                     if not k.startswith("_")})
    pdf_man = None
    pdf_err = None
    try:
        pdf_man = export.to_pdf(svg_path, pdf_path, lay, dpi, meta,
                                page_mm=page_mm or lay.get("print_mm"))
    except Exception as exc:                      # noqa: BLE001
        pdf_err = "%s: %s" % (type(exc).__name__, exc)
    png_man = None
    if do_png:
        png_man = export.to_png(svg_path, png_path, pdf_path, lay, dpi)
        if not png_man.get("path"):
            png_man = None
    man = {"figure": {"canvas_px": [lay["width"], lay["height"]], "dpi": dpi,
                      "print_mm": lay.get("print_mm"),
                      "print_size_mm": [round(lay.get("print_mm") or 0, 1),
                                        round((lay.get("print_mm") or 0) *
                                              lay["height"] / lay["width"], 1)]},
           "svg": svg_man, "pdf": pdf_man, "png": png_man,
           "pdf_error": pdf_err,
           "layout": {"columns": lay["layers"],
                      "edges": [{"id": e["id"], "from": e["from"], "to": e["to"],
                                 "semantic": e["semantic"], "feedback": e["feedback"]}
                                for e in lay["edges"]],
                      "nodes": [{"id": n["id"], "layer": n["layer"],
                                 "compartment": n["compartment"]} for n in lay["nodes"]],
                      "issues": lay["issues"]}}
    with open(os.path.join(out_dir, basename + "_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
    return lay, svg_man, pdf_man, png_man, pdf_err


def _file_sha1(path):
    if not path or not os.path.exists(path):
        return None
    return export.sha1(path)


def cmd_render(args):
    spec = model.load(args.spec)
    lay, svg_man, pdf_man, png_man, pdf_err = _render(
        spec, args.out, args.basename, args.dpi, do_png=not args.no_png,
        page_mm=args.page_mm)
    _emit({"ok": bool(svg_man and pdf_man and (png_man or args.no_png)),
           "svg": {"path": svg_man["path"], "bytes": svg_man["bytes"]},
           "pdf": {"path": pdf_man["path"], "backend": pdf_man["backend"],
                   "page_pt": pdf_man.get("page_pt")} if pdf_man else None,
           "png": {"path": png_man["path"], "backend": png_man["backend"],
                   "px": [png_man.get("width_px"), png_man.get("height_px")]}
           if png_man else None,
           "pdf_error": pdf_err,
           "facts": _facts(lay, spec)})
    return 0


# -------------------------------------------------------------- validate ----
def _load_man(out_dir, basename):
    p = os.path.join(out_dir, basename + "_manifest.json")
    if not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


def cmd_validate(args):
    spec = model.load(args.spec)
    lay = layout_mod.build(spec)
    man = _load_man(args.out, args.basename) or {}
    svg_path = os.path.join(args.out, args.basename + ".svg")
    checks = validate.run(spec, lay, svg_path if os.path.exists(svg_path) else None,
                          man.get("pdf"), man.get("png"), man.get("svg"))
    summ = validate.summary(checks)
    with open(os.path.join(args.out, args.basename + "_checks.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"summary": summ, "checks": checks}, fh, ensure_ascii=False, indent=2)
    _emit({"summary": summ, "checks": checks} if args.verbose else summ)
    return 0 if summ["verdict"] != "fail" else 2


# ---------------------------------------------------------------- result ----
def cmd_result(args):
    spec = model.load(args.spec)
    lay = layout_mod.build(spec)
    man = _load_man(args.out, args.basename) or {}
    svg_path = os.path.join(args.out, args.basename + ".svg")
    checks = validate.run(spec, lay, svg_path if os.path.exists(svg_path) else None,
                          man.get("pdf"), man.get("png"), man.get("svg"))
    case = None
    if args.case and os.path.exists(args.case):
        with open(args.case, "r", encoding="utf-8") as fh:
            try:
                case = json.load(fh)
            except ValueError:
                case = None
    limits = list(args.limit or [])
    if man.get("pdf_error"):
        limits.append("PDF backend fallback failed: %s" % man["pdf_error"])
    if not man.get("png"):
        limits.append("no PNG backend available in this runtime")
    limits.extend(spec.raw.get("limits") or [])
    paths = {"editable_svg": svg_path if os.path.exists(svg_path) else None,
             "pdf": (man.get("pdf") or {}).get("path"),
             "png": (man.get("png") or {}).get("path"),
             "figure_manifest": os.path.join(args.out, args.basename + "_manifest.json"),
             "checks": os.path.join(args.out, args.basename + "_checks.json"),
             "graph_spec": os.path.abspath(args.spec)}
    payload = result_mod.build(case, spec, lay, paths, checks,
                               status=args.status, limits=limits,
                               change_log=man.get("change_log"))
    out = os.path.join(args.out, "result.json")
    result_mod.write(payload, out)
    _emit({"result": out, "status": args.status,
           "checks": payload["checks"]["summary"],
           "artifacts": {k: v for k, v in paths.items() if v}})
    return 0


def cmd_all(args):
    spec = model.load(args.spec)
    lay, svg_man, pdf_man, png_man, pdf_err = _render(
        spec, args.out, args.basename, args.dpi, do_png=not args.no_png)
    svg_path = os.path.join(args.out, args.basename + ".svg")
    checks = validate.run(spec, lay, svg_path, pdf_man, png_man, svg_man)
    man = _load_man(args.out, args.basename) or {}
    case = None
    if args.case and os.path.exists(args.case):
        with open(args.case, "r", encoding="utf-8") as fh:
            try:
                case = json.load(fh)
            except ValueError:
                case = None
    limits = list(args.limit or [])
    if pdf_err:
        limits.append("PDF backend chain fell back to an error: %s" % pdf_err)
    for w in ((pdf_man or {}).get("warnings") or []):
        limits.append("PDF export: %s" % w)
    if not png_man:
        limits.append("no PNG backend available in this runtime")
    status = args.status
    if status == "auto":
        s = validate.summary(checks)
        status = "success" if s["verdict"] == "pass" else (
            "partial" if s["verdict"] == "pass_with_warnings" else "partial")
    paths = {"editable_svg": svg_path, "pdf": (pdf_man or {}).get("path"),
             "png": (png_man or {}).get("path"),
             "figure_manifest": os.path.join(args.out, args.basename + "_manifest.json"),
             "checks": os.path.join(args.out, args.basename + "_checks.json"),
             "graph_spec": os.path.abspath(args.spec)}
    payload = result_mod.build(case, spec, lay, paths, checks, status=status,
                               limits=limits, change_log=man.get("change_log"))
    result_mod.write(payload, os.path.join(args.out, "result.json"))
    with open(os.path.join(args.out, args.basename + "_checks.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"summary": validate.summary(checks), "checks": checks}, fh,
                  ensure_ascii=False, indent=2)
    _emit({"ok": status != "failed", "status": status,
           "artifacts": {k: v for k, v in paths.items() if v},
           "checks": payload["checks"]["summary"],
           "facts": _facts(lay, spec)})
    return 0


# ------------------------------------------------------------------ edit ----
def cmd_edit(args):
    with open(args.changes, "r", encoding="utf-8") as fh:
        changes = json.load(fh)
    if isinstance(changes, dict):
        changes = changes.get("changes", [])
    out_svg = os.path.join(args.out, args.basename + ".svg")
    _mkdir(args.out)
    res = edit.apply(args.svg, out_svg, changes)
    man = _load_man(args.out, args.basename) or {}
    dpi = args.dpi or (man.get("figure", {}) or {}).get("dpi", 300)
    pdf_man = png_man = None
    if not args.svg_only:
        cw = man.get("figure", {}).get("canvas_px", [1240, 860])[0]
        ch = man.get("figure", {}).get("canvas_px", [1240, 860])[1]
        fake_layout = {"width": cw, "height": ch,
                       "print_mm": man.get("figure", {}).get("print_mm", cw * 0.198)}
        pdf_path = os.path.join(args.out, args.basename + ".pdf")
        png_path = os.path.join(args.out, args.basename + ".png")
        try:
            pdf_man = export.to_pdf(out_svg, pdf_path, fake_layout, dpi, {"_ops": []},
                                    page_mm=fake_layout["print_mm"])
        except Exception as exc:                  # noqa: BLE001
            pdf_man = {"path": None, "error": str(exc)}
        if pdf_man.get("path"):
            png_man = export.to_png(out_svg, png_path, pdf_path, fake_layout, dpi)
            if not png_man.get("path"):
                png_man = None
    man.setdefault("change_log", []).extend(res["changes"])
    man["edit"] = {"changes": res["changes"], "errors": res["errors"],
                   "geometry_preserved": res["geometry_preserved"]}
    with open(os.path.join(args.out, args.basename + "_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
    _emit({"svg": out_svg, "changes": len(res["changes"]), "errors": res["errors"],
           "geometry_preserved": res["geometry_preserved"],
           "pdf": (pdf_man or {}).get("path"), "png": (png_man or {}).get("path")})
    return 0 if not res["errors"] else 2


def cmd_outline(args):
    _emit({"elements": edit.outline(args.svg)})
    return 0


# ------------------------------------------------------------- selfcheck ----
DEMO = {
    "spec_version": "1.0",
    "case_id": "SELFCHECK-EXAMPLE",
    "title": "EXAMPLE - not a case result: RTK to transcription",
    "subtitle": "Synthetic demo used only to check that the pipeline runs",
    "figure": {"width_px": 1180, "height_px": 900, "dpi_export": 300},
    "compartments": [
        {"id": "extracellular", "label": "Extracellular space", "kind": "extracellular",
         "order": 0},
        {"id": "membrane", "label": "Plasma membrane", "kind": "membrane", "order": 1},
        {"id": "cytosol", "label": "Cytosol", "kind": "cytosol", "order": 2},
        {"id": "nucleus", "label": "Nucleus", "kind": "nucleus", "order": 3},
    ],
    "entities": [
        {"id": "EGF", "label": "EGF", "kind": "protein", "compartment": "extracellular",
         "evidence": ["S1"]},
        {"id": "EGFR", "label": "EGFR", "kind": "protein", "compartment": "membrane",
         "shape": "receptor_tm", "evidence": ["S1"]},
        {"id": "GRB2", "label": "GRB2", "kind": "protein", "compartment": "cytosol",
         "evidence": ["S2"]},
        {"id": "SOS", "label": "SOS1", "kind": "protein", "compartment": "cytosol",
         "evidence": ["S2"]},
        {"id": "RAS", "label": "RAS", "kind": "protein", "compartment": "cytosol",
         "evidence": ["S2"]},
        {"id": "ERK", "label": "ERK1/2", "kind": "protein", "compartment": "cytosol",
         "evidence": ["S2"]},
        {"id": "FOS", "label": "FOS", "kind": "gene", "compartment": "nucleus",
         "evidence": ["S3"]},
        {"id": "DUSP6", "label": "DUSP6", "kind": "gene", "compartment": "nucleus",
         "evidence": ["S3"]},
        {"id": "SPRY", "label": "SPRY2", "kind": "protein", "compartment": "cytosol",
         "evidence": ["S3"]},
    ],
    "relations": [
        {"id": "r1", "source": "EGF", "target": "EGFR", "verb": "binds",
         "evidence": ["S1"]},
        {"id": "r2", "source": "EGFR", "target": "GRB2", "verb": "recruits",
         "evidence": ["S2"]},
        {"id": "r3", "source": "GRB2", "target": "SOS", "verb": "recruits",
         "evidence": ["S2"]},
        {"id": "r4", "source": "SOS", "target": "RAS", "verb": "activates",
         "evidence": ["S2"]},
        {"id": "r5", "source": "RAS", "target": "ERK", "verb": "activates",
         "evidence": ["S2"]},
        {"id": "r6", "source": "ERK", "target": "FOS", "verb": "activates",
         "evidence": ["S3"]},
        {"id": "r7", "source": "ERK", "target": "DUSP6", "verb": "upregulates",
         "evidence": ["S3"]},
        {"id": "r8", "source": "DUSP6", "target": "ERK", "verb": "dephosphorylates",
         "evidence": ["S3"], "feedback": True},
        {"id": "r9", "source": "SPRY", "target": "RAS", "verb": "inhibits",
         "evidence": ["S3"]},
        {"id": "r10", "source": "EGFR", "target": "EGFR", "verb": "phosphorylates",
         "evidence": ["S2"], "note": "autophosphorylation"},
    ],
    "sources": {"S1": {"kind": "text", "ref": "demo paragraph 1"},
                "S2": {"kind": "text", "ref": "demo paragraph 2"},
                "S3": {"kind": "text", "ref": "demo paragraph 3"}},
    "unknowns": [{"statement": "ERK -> FOS direction assumed from canonical MAPK "
                               "signalling", "why": "demo text states association only"}],
}


def cmd_selfcheck(args):
    out = args.out or os.path.join(tempfile.gettempdir(), "biofig-selfcheck")
    _mkdir(out)
    spec_path = os.path.join(out, "demo_spec.json")
    with open(spec_path, "w", encoding="utf-8") as fh:
        json.dump(DEMO, fh, ensure_ascii=False, indent=2)
    spec = model.load(spec_path)
    lay, svg_man, pdf_man, png_man, pdf_err = _render(spec, out, "figure", 300)
    svg_path = os.path.join(out, "figure.svg")
    checks = validate.run(spec, lay, svg_path, pdf_man, png_man, svg_man)
    summ = validate.summary(checks)

    changes = [{"target": "ent-FOS", "text": "FOSB", "note": "selfcheck relabel"},
               {"target": "rel-r9", "text": "reduces"}]
    with open(os.path.join(out, "changes.json"), "w", encoding="utf-8") as fh:
        json.dump(changes, fh)
    ed = edit.apply(svg_path, os.path.join(out, "figure_edited.svg"), changes)
    outline = edit.outline(svg_path)
    ok = {
        "svg_written": bool(svg_man.get("bytes")),
        "pdf_written": bool(pdf_man and pdf_man.get("path")),
        "png_written": bool(png_man and png_man.get("path")),
        "checks_pass": summ["verdict"] != "fail",
        "edit_applied": len(ed["changes"]) >= 2 and not ed["errors"],
        "edit_preserved_geometry": ed["geometry_preserved"],
        "outline_has_ids": len(outline) >= len(spec.entities),
        "no_unknown_semantics": not [c for c in checks
                                     if c["id"] == "svg_arrow_semantics"
                                     and c["level"] == "fail"],
    }
    _emit({"out_dir": out, "ok": ok, "checks": summ,
           "pdf": (pdf_man or {}).get("backend"), "png": (png_man or {}).get("backend"),
           "pdf_error": pdf_err})
    return 0 if all(ok.values()) else 2


# ------------------------------------------------------------------- main ---
def main(argv=None):
    p = argparse.ArgumentParser(prog="biofig", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version="biofig " + VERSION)
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("ingest", help="describe /input/case.json without assuming its schema")
    s.add_argument("--case", required=True)
    s.add_argument("--out")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("init-spec", help="write a skeleton mechanism spec")
    s.add_argument("--case")
    s.add_argument("--out", required=True)
    s.add_argument("--title")
    s.set_defaults(func=cmd_init_spec)

    s = sub.add_parser("plan", help="dry layout: columns, compartments, issues")
    s.add_argument("--spec", required=True)
    s.set_defaults(func=cmd_plan)

    for name, fn in (("render", cmd_render), ("all", cmd_all)):
        s = sub.add_parser(name, help="render SVG+PDF+PNG" if name == "render"
                           else "render, validate and write result.json")
        s.add_argument("--spec", required=True)
        s.add_argument("--out", required=True)
        s.add_argument("--case")
        s.add_argument("--basename", default="figure")
        s.add_argument("--dpi", type=int, default=300)
        s.add_argument("--page-mm", type=float, default=None)
        s.add_argument("--no-png", action="store_true")
        s.add_argument("--limit", action="append")
        if name == "all":
            s.add_argument("--status", default="auto",
                           choices=["auto", "success", "partial", "stuck", "failed"])
        s.set_defaults(func=fn)

    s = sub.add_parser("validate", help="run the check suite on rendered files")
    s.add_argument("--spec", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--basename", default="figure")
    s.add_argument("--verbose", action="store_true")
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("result", help="assemble result.json")
    s.add_argument("--spec", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--case")
    s.add_argument("--basename", default="figure")
    s.add_argument("--status", default="success",
                   choices=["success", "partial", "stuck", "failed"])
    s.add_argument("--limit", action="append")
    s.set_defaults(func=cmd_result)

    s = sub.add_parser("edit", help="source-preserving edit of an existing figure SVG")
    s.add_argument("--svg", required=True)
    s.add_argument("--changes", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--basename", default="figure")
    s.add_argument("--dpi", type=int)
    s.add_argument("--svg-only", action="store_true")
    s.set_defaults(func=cmd_edit)

    s = sub.add_parser("outline", help="list editable ids in an SVG")
    s.add_argument("--svg", required=True)
    s.set_defaults(func=cmd_outline)

    s = sub.add_parser("selfcheck", help="run the built-in demo end to end")
    s.add_argument("--out")
    s.set_defaults(func=cmd_selfcheck)

    args = p.parse_args(argv)
    if not getattr(args, "func", None):
        p.print_help()
        return 1
    try:
        return args.func(args)
    except model.SpecError as exc:
        _emit({"error": "spec", "detail": str(exc)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
