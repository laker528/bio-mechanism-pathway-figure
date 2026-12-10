"""Checks that a reader would otherwise have to do by eye.

Three classes:
  * spec checks   - naming, endpoints, direction, evidence, compartment rules;
  * file checks   - the rendered SVG really contains what the spec declared
                    (heads, dash patterns, legend samples, layer groups);
  * export checks - PDF page size and live text, PNG pixels and dpi.
"""

import os
import re
import xml.etree.ElementTree as ET

from . import lexicon, textmetrics as tm
from .svgout import LAYERS

SVG_NS = "{http://www.w3.org/2000/svg}"


def _c(cid, level, detail, items=None):
    out = {"id": cid, "level": level, "detail": detail}
    if items:
        out["items"] = items
    return out


def run(spec, layout, svg_path=None, pdf_manifest=None, png_manifest=None,
        svg_manifest=None):
    checks = []
    ent_ids = [e.id for e in spec.entities]
    dup = sorted({i for i in ent_ids if ent_ids.count(i) > 1})
    checks.append(_c("entity_ids_unique", "fail" if dup else "pass",
                     "duplicate entity ids: %s" % dup if dup else
                     "%d entity ids are unique" % len(ent_ids)))
    checks.append(_c("entities_present", "fail" if not spec.entities else "pass",
                     "%d entities declared" % len(spec.entities)))
    checks.append(_c("relations_present", "fail" if not spec.relations else "pass",
                     "%d relations declared" % len(spec.relations)))

    # -- naming: gene vs protein of the same symbol must not collapse --------
    by_label = {}
    for e in spec.entities:
        by_label.setdefault(e.label.replace(" ", "").upper(), []).append(e)
    collisions = []
    for label, group in by_label.items():
        kinds = {e.kind for e in group}
        if len(group) > 1 and len(kinds) > 1 and {"gene", "protein"} <= kinds:
            genes = [e for e in group if e.kind == "gene"]
            prots = [e for e in group if e.kind == "protein"]
            if all(e.is_italic for e in genes) and not any(e.is_italic for e in prots):
                continue
            collisions.append("%s: gene and protein share a label and are not "
                              "typographically distinguished" % label)
        elif len(group) > 1 and len(kinds) == 1:
            # the same species drawn in two compartments (e.g. HIF-1a before and
            # after translocation) is a deliberate depiction, not a collision
            comps = {e.compartment for e in group}
            if len(comps) > 1:
                continue
            collisions.append("%s: %d entities share one label in one compartment"
                              % (label, len(group)))
    checks.append(_c("entity_naming", "warn" if collisions else "pass",
                     "; ".join(collisions) if collisions else
                     "gene/protein label collisions resolved by italics"))

    # -- compartments -------------------------------------------------------
    comp_ids = {c["id"] for c in spec.compartments}
    bad_comp = [e.id for e in spec.entities if e.compartment and e.compartment not in comp_ids]
    checks.append(_c("entity_compartment_declared", "fail" if bad_comp else "pass",
                     "unresolved compartments: %s" % bad_comp if bad_comp else
                     "every entity names a declared compartment"))
    mem_band = [c for c in spec.compartments if c["kind"] == "membrane"]
    off = []
    for n in layout["nodes"]:
        if n.get("shape") == "receptor_tm" and not any(n["y"] < b["y1"] and
                                                       n["y"] + n["h"] > b["y0"]
                                                       for b in layout["bands"]
                                                       if b["kind"] == "membrane"):
            off.append(n["id"])
    checks.append(_c("membrane_topology", "fail" if off else "pass",
                     "receptors not crossing the membrane band: %s" % off if off else
                     "transmembrane receptors straddle the membrane band"
                     if mem_band else "no membrane band declared (not applicable)"))

    # -- relation vocabulary and endpoints ---------------------------------
    endpoints_bad = []
    for r in spec.relations:
        if spec.entity(r.source) is None or spec.entity(r.target) is None:
            endpoints_bad.append(r.id)
    checks.append(_c("relation_endpoints", "fail" if endpoints_bad else "pass",
                     "relations with missing endpoints: %s" % endpoints_bad
                     if endpoints_bad else "every relation resolves to declared entities"))
    unknown_verbs = [("%s:%s" % (r.id, r.verb_raw)) for r in spec.relations
                     if r.semantic == "unknown" and r.verb_raw]
    checks.append(_c("relation_vocabulary",
                     "warn" if unknown_verbs else "pass",
                     "verbs outside the controlled vocabulary (drawn as 'unknown'): %s"
                     % unknown_verbs if unknown_verbs else
                     "all verbs map to a defined arrow semantics"))

    # -- direction ---------------------------------------------------------
    misrouted = [r.id for r in spec.relations
                 if not r.feedback and any(e["id"] == r.id and e["feedback"]
                                           for e in layout["edges"])]
    checks.append(_c("direction_consistency", "warn" if misrouted else "pass",
                     "relations drawn on a return lane although not declared as feedback "
                     "(confirm the upstream/downstream order): %s" % misrouted
                     if misrouted else "all forward relations run left-to-right "
                                       "downstream"))

    # -- provenance -------------------------------------------------------
    src_ids = spec.evidence_ids()
    unref = [e.id for e in spec.entities if not e.evidence]
    unref_rel = [r.id for r in spec.relations if not r.evidence]
    dangling = sorted({i for e in spec.entities for i in e.evidence
                       if src_ids and i not in src_ids} |
                      {i for r in spec.relations for i in r.evidence
                       if src_ids and i not in src_ids})
    if unref_rel:
        lvl = "fail"
    elif unref or dangling:
        lvl = "warn"
    else:
        lvl = "pass"
    checks.append(_c("evidence_coverage", lvl,
                     "relations without a source: %s; entities without a source: %s; "
                     "source ids not in the source table: %s"
                     % (unref_rel, unref, dangling) if (unref_rel or unref or dangling)
                     else "every element carries a source id"))

    unauth = [e.label for e in spec.entities
              if e.species and str(e.species).lower() not in ("human", "mouse", "rat",
                                                              "homo sapiens", "mus musculus")
              and e.kind in ("gene",)]
    checks.append(_c("species_declared", "pass" if not unauth or spec.raw.get("species_note")
                     else "warn",
                     "gene labels without a declared species convention: %s" % unauth
                     if unauth and not spec.raw.get("species_note")
                     else "species handling recorded"))

    # -- uncertainty -------------------------------------------------------
    low_conf = [e["id"] for e in layout["edges"] if e["semantic"] == "unknown"
                or str(e.get("confidence", "")).lower() in ("low", "weak", "indirect")]
    checks.append(_c("uncertainty_disclosed", "warn" if low_conf and not spec.unknowns
                     else "pass",
                     "uncertain relations %s are drawn but spec lists no unknowns[] "
                     "entry" % low_conf if low_conf and not spec.unknowns
                     else "uncertainty statements: %d" % len(spec.unknowns)))

    # -- encoding ---------------------------------------------------------
    enc_bad, enc_unused = [], []
    for enc in spec.encodings:
        field = enc.get("field")
        values = enc.get("values") or enc.get("mapping") or {}
        used = {str(n["data"].get(field)) for n in layout["nodes"] if n["data"]}
        for v in values:
            if str(v) not in used:
                enc_unused.append("%s=%s" % (field, v))
        for n in layout["nodes"]:
            if n["data"].get(field) is not None and not n.get("fill") \
                    and str(n["data"].get(field)) in {str(k) for k in values}:
                enc_bad.append(n["id"])
    checks.append(_c("encoding_applied", "fail" if enc_bad else
                     ("warn" if enc_unused else "pass"),
                     "encoded entities without a filled style: %s; legend values never "
                     "used: %s" % (enc_bad, enc_unused) if (enc_bad or enc_unused)
                     else "every declared data encoding reaches the figure"))

    # -- readability ------------------------------------------------------
    tight = []
    for n in layout["nodes"]:
        longest = max(tm.text_width(l, 13.0) for l in n["lines"])
        if longest > n["w"] - 10:
            tight.append(n["id"])
    fat_edges = [e["id"] for e in layout["edges"] if e.get("label") and
                 tm.text_width(e["label"], 8.6) > 180]
    checks.append(_c("label_fit", "warn" if (tight or fat_edges) else "pass",
                     "labels wider than their node: %s; overlong edge labels: %s"
                     % (tight, fat_edges) if (tight or fat_edges) else
                     "all labels fit their boxes"))
    density = len(layout["nodes"])
    checks.append(_c("figure_density", "warn" if density > 34 else "pass",
                     "%d entities on one canvas%s" % (density,
                                                      " (consider splitting or enlarging)"
                                                      if density > 34 else "")))

    # -- geometry: edges must not run through bystander boxes --------------
    hits = []
    for e in layout["edges"]:
        ends = {e["from"], e["to"]}
        for n in layout["nodes"]:
            if n["id"] in ends:
                continue
            box = (n["x"] + 2, n["y"] + 2, n["x"] + n["w"] - 2, n["y"] + n["h"] - 2)
            if _poly_hits_box(e["points"], box):
                hits.append("%s crosses %s" % (e["id"], n["id"]))
    checks.append(_c("edges_avoid_bystanders", "fail" if hits else "pass",
                     "; ".join(hits[:8]) if hits else
                     "no edge runs through an entity it does not connect"))

    boxes = [(e["label_box"], e["id"]) for e in layout["edges"] if e.get("label_box")]
    label_hits = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][0], boxes[j][0]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                label_hits.append("%s/%s" % (boxes[i][1], boxes[j][1]))
    node_hits = []
    for box, eid in boxes:
        for n in layout["nodes"]:
            if box[0] < n["x"] + n["w"] and n["x"] < box[2] and \
                    box[1] < n["y"] + n["h"] and n["y"] < box[3]:
                node_hits.append("%s on %s" % (eid, n["id"]))
    checks.append(_c("label_placement", "warn" if (label_hits or node_hits) else "pass",
                     "overlapping labels: %s; labels over nodes: %s"
                     % (label_hits[:6], node_hits[:6]) if (label_hits or node_hits)
                     else "edge labels do not overlap nodes or each other"))
    # -- rendered-file checks --------------------------------------------
    if svg_path and os.path.exists(svg_path):
        checks.extend(_svg_checks(spec, layout, svg_path, svg_manifest))
    else:
        checks.append(_c("svg_present", "fail", "no editable SVG was written"))

    if pdf_manifest:
        ok = bool(pdf_manifest.get("path")) and os.path.exists(pdf_manifest.get("path") or "")
        page = pdf_manifest.get("page_pt") or []
        checks.append(_c("pdf_export", "pass" if ok and page else "fail",
                         "backend=%s page_pt=%s bytes=%s"
                         % (pdf_manifest.get("backend"), page,
                            pdf_manifest.get("bytes"))))
        txt, sample = _pdf_text(pdf_manifest.get("path"))
        checks.append(_c("pdf_live_text", "pass" if txt is not False else "warn",
                         "PDF keeps extractable text (%r)" % (sample or "")[:60]
                         if txt else "PDF text is not extractable; labels may be outlines"))
    if png_manifest is not None:
        w = png_manifest.get("width_px")
        checks.append(_c("png_export", "pass" if w and png_manifest.get("path") else "fail",
                         "backend=%s %sx%s px @%s dpi"
                         % (png_manifest.get("backend"), w,
                            png_manifest.get("height_px"), png_manifest.get("dpi"))))
    return checks


def _pdf_text(path):
    if not path or not os.path.exists(path):
        return (False, "")
    try:
        import fitz
        doc = fitz.open(path)
        txt = doc[0].get_text().strip()
        return (bool(txt), txt[:120])
    except Exception:
        with open(path, "rb") as fh:
            raw = fh.read()
        return (b" Tj" in raw, "")


def _svg_checks(spec, layout, svg_path, manifest):
    out = []
    with open(svg_path, "rb") as fh:
        root = ET.fromstring(fh.read())
    groups = {}
    for el in root.iter():
        gid = el.get("id") or ""
        if gid.startswith("rel-") or gid.startswith("ent-"):
            groups.setdefault(gid, [el] + list(el.iter()))
    rel_ids = {e["id"] for e in layout["edges"]}
    drawn = {g.replace("rel-", "") for g in groups}
    missing = sorted(r for r in rel_ids if _safe(r) not in drawn)
    out.append(_c("svg_relations_drawn", "fail" if missing else "pass",
                  "relations missing from the SVG: %s" % missing if missing else
                  "%d relation groups drawn" % len(rel_ids)))

    head_by_rel, head_issue = {}, []
    for gid, els in groups.items():
        for el in els:
            h = el.get("data-head")
            if h and el.get("id"):
                head_by_rel[el.get("id")] = h
    for e in layout["edges"]:
        gid = "rel-" + _safe(e["id"])
        want = lexicon.ARROW_STYLE[e["semantic"]]["head"]
        got = head_by_rel.get(gid + "-head")
        if want != "none" and got != want:
            head_issue.append("%s wants %s head, file has %s" % (e["id"], want, got))
        if want == "none" and got and got != "none":
            head_issue.append("%s (binding) must have no arrowhead, file has %s"
                              % (e["id"], got))
    out.append(_c("svg_arrow_semantics", "fail" if head_issue else "pass",
                  "; ".join(head_issue) if head_issue else
                  "each relation carries its declared arrow geometry"))

    # dash pattern per relation must match the semantic style
    dash_issue = []
    for gid, els in groups.items():
        if not gid.startswith("rel-"):
            continue
        for el in els:
            if el.tag.endswith("polyline"):
                sem = el.get("data-semantic")
                want = lexicon.ARROW_STYLE.get(sem, {}).get("dash")
                got = el.get("stroke-dasharray")
                want_s = None if not want else ",".join(str(v) for v in want)
                if (want_s or None) != (got or None):
                    dash_issue.append("%s: %s vs %s" % (gid, want_s, got))
    out.append(_c("svg_dash_semantics", "fail" if dash_issue else "pass",
                  "; ".join(dash_issue[:6]) if dash_issue else
                  "dash pattern matches relation semantics"))

    legend_ids = [el.get("id") or "" for el in root.iter()]
    missing_lg = [s for s in spec.semantic_usage()
                  if not any(i.startswith("lg-" + s + "-") or i == "lg-" + s
                             for i in legend_ids)]
    out.append(_c("legend_covers_relations", "fail" if missing_lg else "pass",
                  "relation types without a legend entry: %s" % missing_lg
                  if missing_lg else "every relation type used appears in the legend"))

    layers = {el.get("id") for el in root.iter() if el.get("id", "").startswith("layer-")}
    want_layers = {"layer-" + k for k, _l in LAYERS}
    out.append(_c("svg_layers", "pass" if len(layers & want_layers) >= 6 else "warn",
                  "%d named layers (%s)" % (len(layers & want_layers),
                                            ", ".join(sorted(l.replace("layer-", "")
                                                             for l in layers & want_layers)))))

    texts = [el for el in root.iter() if el.tag == SVG_NS + "text" or el.tag == "text"]
    families = {el.get("font-family") for el in texts if el.get("font-family")}
    out.append(_c("svg_editable_text", "pass" if len(texts) >= len(spec.entities) else "warn",
                  "%d live <text> nodes; font stacks: %s"
                  % (len(texts), "; ".join(sorted(f for f in families if f))[:120])))
    if manifest:
        out.append(_c("svg_manifest", "pass" if manifest.get("bytes") else "warn",
                      "bytes=%s sha1=%s" % (manifest.get("bytes"),
                                            (manifest.get("sha1") or "")[:12])))
    return out


def _safe(s):
    return "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in str(s))


def _poly_hits_box(points, box):
    x0, y0, x1, y1 = box
    for i in range(len(points) - 1):
        ax, ay = points[i]
        bx, by = points[i + 1]
        if abs(ay - by) < 0.5:
            lo, hi = min(ax, bx), max(ax, bx)
            if y0 < ay < y1 and lo < x1 and hi > x0:
                return True
        elif abs(ax - bx) < 0.5:
            lo, hi = min(ay, by), max(ay, by)
            if x0 < ax < x1 and lo < y1 and hi > y0:
                return True
        else:
            steps = 24
            for s in range(steps + 1):
                t = s / float(steps)
                px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                if x0 < px < x1 and y0 < py < y1:
                    return True
    return False


def summary(checks):
    order = {"fail": 0, "warn": 1, "pass": 2}
    counts = {"pass": 0, "warn": 0, "fail": 0}
    for c in checks:
        counts[c["level"]] = counts.get(c["level"], 0) + 1
    failed = [c["id"] for c in checks if c["level"] == "fail"]
    warned = [c["id"] for c in checks if c["level"] == "warn"]
    if failed:
        verdict = "fail"
    elif warned:
        verdict = "pass_with_warnings"
    else:
        verdict = "pass"
    return {"verdict": verdict, "counts": counts, "failed": failed,
            "warned": warned, "n": len(checks)}
