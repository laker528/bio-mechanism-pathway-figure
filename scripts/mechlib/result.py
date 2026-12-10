"""result.json assembly.

The contract fields of the original case are echoed verbatim; anything this
Skill cannot fill is left null with a note in `limits` instead of being
invented.  The figure is reported as an edge list as well as a picture, because
the edge list is the part a reviewer can check against the source.
"""

import json
import os

from . import lexicon


def _model_payload(spec, layout):
    ents = []
    for n in layout["nodes"]:
        ents.append({
            "id": n["id"], "label": n["label"], "kind": n["kind"],
            "compartment": n["compartment"], "column": n["layer"],
            "sources": n["evidence"], "data": n["data"] or {},
        })
    rels = []
    for e in layout["edges"]:
        st = lexicon.ARROW_STYLE[e["semantic"]]
        rels.append({
            "id": e["id"], "source": e["from"], "target": e["to"],
            "verb": e["verb"], "semantic": e["semantic"],
            "arrow_encoding": {"head": st["head"], "dash": st["dash"]},
            "confidence": e["confidence"], "sources": e["evidence"],
            "routing": "feedback-return-lane" if e["feedback"] else "forward",
        })
    return ents, rels


def build(case, spec, layout, paths, checks, status="success", limits=None,
          change_log=None, extra=None):
    ents, rels = _model_payload(spec, layout)
    payload = {
        "case_id": (case or {}).get("case_id") or spec.case_id,
        "task": "biological_mechanism_pathway",
        "status": status,
        "figure": {
            "title": spec.title,
            "canvas_px": [round(layout["width"], 1), round(layout["height"], 1)],
            "font_family": spec.font,
            "compartments": [{"id": b["id"], "label": b["label"], "kind": b["kind"],
                              "order": i} for i, b in enumerate(layout["bands"])],
            "pathway_depth_columns": layout["layers"],
        },
        "entities": ents,
        "relations": rels,
        "legend": [{"group": it["group"],
                    "label": it["label"],
                    "semantic": it.get("semantic"),
                    "kind": it.get("kind"),
                    "value": it.get("value")}
                   for col in layout["legend"]["cols"] for it in col["items"]],
        "provenance": {
            "sources": spec.sources,
            "per_element": {n["id"]: n["evidence"] for n in layout["nodes"]},
            "per_relation": {e["id"]: e["evidence"] for e in layout["edges"]},
        },
        "uncertainty": {
            "unknowns": spec.unknowns,
            "assumptions": spec.assumptions,
            "low_confidence_relations": [e["id"] for e in layout["edges"]
                                         if str(e["confidence"]).lower()
                                         in ("low", "weak", "indirect", "unspecified")],
        },
        "artifacts": {k: v for k, v in paths.items() if v},
        "checks": {"summary": {"verdict": _verdict(checks)},
                   "items": checks},
        "limits": list(limits or []),
        "change_log": change_log or [],
    }
    if extra:
        payload.update(extra)
    payload["checks"]["summary"] = _summary(checks)
    _echo_contract(payload, case, spec)
    return payload


def _verdict(checks):
    return "fail" if any(c["level"] == "fail" for c in checks) else "pass"


def _summary(checks):
    counts = {"pass": 0, "warn": 0, "fail": 0}
    for c in checks:
        counts[c["level"]] = counts.get(c["level"], 0) + 1
    return {"verdict": _verdict(checks), "counts": counts,
            "failed": [c["id"] for c in checks if c["level"] == "fail"],
            "warned": [c["id"] for c in checks if c["level"] == "warn"]}


ALIASES = {
    "editable_source": ("artifacts", "editable_svg"),
    "editable": ("artifacts", "editable_svg"),
    "editable_svg": ("artifacts", "editable_svg"),
    "source_file": ("artifacts", "editable_svg"),
    "svg": ("artifacts", "editable_svg"),
    "exports": ("exports", None),
    "export": ("exports", None),
    "exported_files": ("exports", None),
    "formats": ("exports", None),
    "result": ("result", None),
    "result_file": ("result", None),
    "result_json": ("result", None),
    "checks": ("checks", "summary"),
    "validation": ("checks", "summary"),
    "validation_report": ("checks", "summary"),
    "entities": ("entities", None),
    "entity_list": ("entities", None),
    "relations": ("relations", None),
    "edges": ("relations", None),
    "edge_list": ("relations", None),
    "legend": ("legend", None),
    "provenance": ("provenance", None),
    "sources": ("provenance", None),
    "uncertainty": ("uncertainty", None),
    "unknowns": ("uncertainty", None),
    "figure": ("figure", None),
    "diagram": ("figure", None),
    "status": ("status", None),
    "case_id": ("case_id", None),
}


def _resolve(payload, key):
    if key in payload:
        return payload[key], True
    low = str(key).lower()
    if low in ALIASES:
        top, sub = ALIASES[low]
        if top == "exports":
            arts = payload.get("artifacts") or {}
            vals = [arts.get(k) for k in ("pdf", "png") if arts.get(k)]
            return (vals or None), bool(vals)
        if top == "result":
            return ("result.json", True)
        if sub:
            node = payload.get(top) or {}
            if isinstance(node, dict) and sub in node:
                return node[sub], True
            return None, False
        val = payload.get(top)
        return val, val is not None
    return None, False


def _echo_contract(payload, case, spec):
    """Copy every declared contract field; never drop one silently."""
    contract = {}
    for src in ((case or {}).get("output_contract"), spec.contract):
        if isinstance(src, dict):
            contract.update(src)
        elif isinstance(src, list):
            for k in src:
                contract[str(k)] = None
    if not contract:
        return
    echo = {}
    unmapped = []
    for key, declared in contract.items():
        val, ok = _resolve(payload, key)
        if not ok and isinstance(declared, str):
            val, ok = _resolve(payload, declared)
        echo[key] = val
        if not ok:
            unmapped.append({"field": key, "declared": declared,
                             "reason": "no Skill-side value; see artifacts/checks"})
    payload["output_contract_echo"] = echo
    if unmapped:
        payload.setdefault("limits", []).append(
            "output_contract fields without a direct Skill value: %s"
            % ", ".join(u["field"] for u in unmapped))
        payload["output_contract_unmapped"] = unmapped


def write(payload, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return {"path": path, "bytes": os.path.getsize(path)}
