"""Layered, id-addressable SVG writer.

Every drawn element carries an id and provenance data attributes, and the six
drawing groups are real Inkscape/Illustrator layers.  Text stays as <text> with
an explicit font stack (never converted to outlines), so a reader can open the
file, retype one label and re-export without touching the geometry.
"""

import hashlib
import json

LAYERS = [
    ("background", "Background"),
    ("title", "Title"),
    ("compartments", "Compartments"),
    ("edges", "Relations"),
    ("nodes", "Entities"),
    ("legend", "Legend"),
    ("footer", "Footer"),
]

NS = ('xmlns="http://www.w3.org/2000/svg" '
      'xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _num(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return esc(v)
    if abs(f - round(f)) < 1e-6:
        return str(int(round(f)))
    return ("%.2f" % f).rstrip("0").rstrip(".")


def _attrs(base, extra):
    out = []
    for k, v in base:
        if v is None or v == "":
            continue
        out.append('%s="%s"' % (k, v))
    for k, v in (extra or {}).items():
        if v is None or v == "":
            continue
        key = k if k.startswith("data-") or k == "id" else "data-" + k
        out.append('%s="%s"' % (key, esc(v)))
    return (" " + " ".join(out)) if out else ""


def _common(o):
    base = []
    fill = o.get("fill")
    stroke = o.get("stroke")
    base.append(("fill", "none" if fill in (None, "none") else fill))
    if stroke:
        base.append(("stroke", stroke))
        base.append(("stroke-width", _num(o.get("sw") or 1)))
        if o.get("dash"):
            base.append(("stroke-dasharray", o["dash"]))
        if o.get("join"):
            base.append(("stroke-linejoin", o["join"]))
            base.append(("stroke-linecap", o["join"]))
    return base


def op_to_svg(o):
    kind = o["op"]
    ident = dict(o.get("data") or {})
    if o.get("gid"):
        ident["id"] = o["gid"]
    ident = ident or None
    if kind == "rect":
        base = [("x", _num(o["x"])), ("y", _num(o["y"])), ("width", _num(o["w"])),
                ("height", _num(o["h"]))]
        if o.get("rx"):
            base.append(("rx", _num(o["rx"])))
        return "<rect%s%s/>" % (_attrs(base, {}), _attrs(_common(o), ident))
    if kind in ("poly", "polyline"):
        pts = " ".join("%s,%s" % (_num(p[0]), _num(p[1])) for p in o["pts"])
        base = [("points", pts)]
        tag = "polygon" if o.get("closed") else "polyline"
        if tag == "polyline" and not o.get("fill"):
            o = dict(o, fill=None)
        return "<%s%s%s/>" % (tag, _attrs(base, {}), _attrs(_common(o), ident))
    if kind == "line":
        base = [("x1", _num(o["x1"])), ("y1", _num(o["y1"])),
                ("x2", _num(o["x2"])), ("y2", _num(o["y2"]))]
        return "<line%s%s/>" % (_attrs(base, {}), _attrs(_common(o), ident))
    if kind == "circle":
        base = [("cx", _num(o["cx"])), ("cy", _num(o["cy"])), ("r", _num(o["r"]))]
        return "<circle%s%s/>" % (_attrs(base, {}), _attrs(_common(o), ident))
    if kind == "text":
        base = [("x", _num(o["x"])), ("y", _num(o["y"])),
                ("font-size", _num(o.get("size", 12))),
                ("font-family", o.get("family") or
                 "DejaVu Sans, Liberation Sans, Arial, Helvetica, sans-serif"),
                ("text-anchor", o.get("anchor", "start")),
                ("fill", o.get("fill") or "#10202e")]
        if o.get("weight"):
            base.append(("font-weight", o["weight"]))
        if o.get("style"):
            base.append(("font-style", o["style"]))
        return "<text%s%s>%s</text>" % (_attrs(base, {}),
                                        _attrs([], ident), esc(o.get("s", "")))
    return "<!-- unsupported op %s -->" % kind


SUFFIXES = ("-label-halo", "-label", "-src", "-head", "-badge", "-route",
            "-tm1", "-tm2", "-tm3")


def _base_id(gid):
    """ent-EGFR-label -> ent-EGFR ; rel-r1-head -> rel-r1"""
    for suf in SUFFIXES:
        if gid.endswith(suf):
            return gid[:-len(suf)]
    return gid


def write(ops, layout, path, meta=None):
    W, H = layout["width"], layout["height"]
    by_layer = {}
    for o in ops:
        by_layer.setdefault(o.get("layer", "background"), []).append(o)
    out = ['<?xml version="1.0" encoding="UTF-8"?>']
    mm_w = float(layout.get("print_mm") or (W * 0.198))
    mm_h = mm_w * H / W
    out.append('<svg %s width="%.1fmm" height="%.1fmm" viewBox="0 0 %s %s" '
               'version="1.1" id="mechanism-figure">'
               % (NS, mm_w, mm_h, _num(W), _num(H)))
    out.append("  <title>%s</title>" % esc(layout.get("title", "Mechanism figure")))
    out.append("  <desc>%s</desc>" % esc(
        "Mechanism/pathway figure. Layer structure: " +
        ", ".join(lbl for key, lbl in LAYERS) +
        ". Element ids start with ent-/rel-/band-/lg-; data-src attributes hold "
        "source ids."))
    meta = dict(meta or {})
    meta.setdefault("generator", "biofig")
    meta["geometry_sha1"] = _geometry_hash(ops)
    out.append("  <metadata>%s</metadata>" % esc(json.dumps(meta, sort_keys=True,
                                                            ensure_ascii=False)))
    for key, label in LAYERS:
        if key not in by_layer:
            continue
        out.append('  <g inkscape:groupmode="layer" inkscape:label="%s" id="layer-%s">'
                   % (esc(label), key))
        open_gid, open_tag = None, None
        for o in by_layer[key]:
            gid = o.get("gid")
            base = _base_id(gid) if gid else None
            grouped = base and (base.startswith("ent-") or base.startswith("rel-"))
            if grouped and base != open_gid:
                if open_tag:
                    out.append("    </g>")
                attrs = dict(o.get("data") or {})
                if gid and gid != base:
                    attrs.setdefault("part", gid[len(base) + 1:])
                out.append('    <g id="%s"%s>' % (esc(base), _attrs([], attrs)))
                open_gid, open_tag = base, True
            elif not grouped and open_tag:
                out.append("    </g>")
                open_gid, open_tag = None, None
            out.append("      " + op_to_svg(o) if open_tag else "    " + op_to_svg(o))
        if open_tag:
            out.append("    </g>")
        out.append("  </g>")
    out.append("</svg>")
    text = "\n".join(out) + "\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return {"path": path, "bytes": len(text.encode("utf-8")),
            "layers": [k for k, _l in LAYERS if k in by_layer],
            "primitives": len(ops), "sha1": _geometry_hash(ops),
            "text_nodes": sum(1 for o in ops if o["op"] == "text")}


def _geometry_hash(ops):
    h = hashlib.sha1()
    for o in ops:
        h.update(json.dumps(o, sort_keys=True, default=str).encode("utf-8"))
    return h.hexdigest()
