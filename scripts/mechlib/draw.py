"""Turn a layout into a neutral primitive list.

Both writers (SVG and the dependency-free PDF writer) consume the same list, so
the vector exports cannot drift apart: an arrowhead that exists in the SVG also
exists in the PDF, which is exactly what the SVG-marker round-trip loses.
"""

import math

from . import lexicon, textmetrics as tm

INK = "#1f3b57"
EDGE = "#33475b"
MUTED = "#5a6b7c"
FAINT = "#cfd6de"

KIND_FILL = {
    "protein": "#dce9f7",
    "gene": "#e6f3e1",
    "complex": "#e8e6f8",
    "family": "#fdeedb",
    "cell_type": "#f1f3f5",
    "metabolite": "#fde8e8",
    "process": "none",
}

DASH_MAP = {None: None, (5, 3): "5,3", (6, 4): "6,4", (1.5, 3): "1.5,3",
            (6, 2): "6,2", (4, 3): "4,3"}


def ops_for(layout):
    ops = []
    W, H = layout["width"], layout["height"]
    x0 = layout["content"]["x0"] - 30.0
    x1 = W - 40.0
    ops.append({"op": "rect", "x": 0, "y": 0, "w": W, "h": H, "rx": 0,
                "fill": "#ffffff", "stroke": None, "sw": 0,
                "layer": "background"})
    _title(ops, layout)
    for band in layout["bands"]:
        _band(ops, band, x0, x1)
    for e in layout["edges"]:
        _edge(ops, e)
    for n in layout["nodes"]:
        _node(ops, n)
    _legend(ops, layout)
    _footer(ops, layout)
    return ops


def _title(ops, layout):
    x = layout["content"]["x0"] - 30
    ops.append({"op": "text", "x": x, "y": 34, "s": layout["title"], "size": 15.5,
                "weight": "bold", "anchor": "start", "fill": INK, "layer": "title",
                "gid": "title"})
    if layout["subtitle"]:
        ops.append({"op": "text", "x": x, "y": 51, "s": layout["subtitle"],
                    "size": 9.5, "anchor": "start", "fill": MUTED, "layer": "title",
                    "gid": "subtitle"})


def _band(ops, band, x0, x1):
    h = band["y1"] - band["y0"]
    ops.append({"op": "rect", "x": x0, "y": band["y0"], "w": x1 - x0, "h": h, "rx": 0,
                "fill": band["tint"], "stroke": None, "sw": 0,
                "layer": "compartments", "gid": "band-" + _safe(band["id"]),
                "data": {"compartment": band["id"], "kind": band["kind"]}})
    if band["kind"] == "membrane":
        for yy in (band["y0"], band["y1"]):
            ops.append({"op": "line", "x1": x0, "y1": yy, "x2": x1, "y2": yy,
                        "stroke": "#a08c6a", "sw": 2.0, "layer": "compartments",
                        "gid": "band-%s-boundary" % _safe(band["id"])})
        for yy in (band["y0"] + 5.0, band["y1"] - 5.0):
            x = x0 + 14.0
            while x < x1 - 8:
                ops.append({"op": "circle", "cx": x, "cy": yy, "r": 2.1,
                            "fill": "#cbb68e", "stroke": None, "sw": 0,
                            "layer": "compartments"})
                x += 13.0
    else:
        ops.append({"op": "line", "x1": x0, "y1": band["y1"], "x2": x1, "y2": band["y1"],
                    "stroke": FAINT, "sw": 1.0, "layer": "compartments"})
    ops.append({"op": "text", "x": x0 + 8, "y": band["y0"] + 15, "s": band["label"],
                "size": 10.5, "weight": "bold", "anchor": "start", "fill": MUTED,
                "layer": "compartments", "gid": "band-label-" + _safe(band["id"])})


def _node(ops, n):
    st = lexicon.KIND_STYLE.get(n["kind"], lexicon.KIND_STYLE["protein"])
    fill = n.get("fill") or KIND_FILL.get(n["kind"], "#ffffff")
    dash = DASH_MAP.get(st.get("dash"))
    rx = st.get("rx", 9)
    gid = "ent-" + _safe(n["id"])
    data = {"kind": n["kind"], "compartment": n["compartment"],
            "layer": n["layer"], "src": ",".join(n["evidence"])}
    if n.get("shape") == "receptor_tm":
        ops.append({"op": "rect", "x": n["x"], "y": n["y"], "w": n["w"], "h": n["h"],
                    "rx": 8, "fill": "#e7eef7", "stroke": INK, "sw": 1.8,
                    "layer": "nodes", "gid": gid, "data": data})
        tmband = n.get("tm_band")
        if tmband:
            top = tmband[0] - 4
            hh = (tmband[1] - tmband[0]) + 8
            for k in (-1, 0, 1):
                xx = n["cx"] + k * 15 - 3.5
                ops.append({"op": "rect", "x": xx, "y": top, "w": 7, "h": hh, "rx": 0,
                            "fill": "#7d99b5", "stroke": None, "sw": 0,
                            "layer": "nodes", "gid": gid + "-tm%d" % (k + 2)})
    elif st.get("octagon"):
        h, w = n["h"], n["w"]
        c = min(h, w) * 0.24
        x, y = n["x"], n["y"]
        pts = [[x + c, y], [x + w - c, y], [x + w, y + c], [x + w, y + h - c],
               [x + w - c, y + h], [x + c, y + h], [x, y + h - c], [x, y + c]]
        ops.append({"op": "poly", "pts": pts, "closed": True, "fill": fill,
                    "stroke": INK, "sw": 1.5, "dash": dash, "layer": "nodes",
                    "gid": gid, "data": data})
    elif st.get("cut"):
        c = st["cut"]
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        pts = [[x + c, y], [x + w - c, y], [x + w, y + c], [x + w, y + h - c],
               [x + w - c, y + h], [x + c, y + h], [x, y + h - c], [x, y + c]]
        ops.append({"op": "poly", "pts": pts, "closed": True, "fill": fill,
                    "stroke": INK, "sw": 1.6, "dash": dash, "layer": "nodes",
                    "gid": gid, "data": data})
    else:
        ops.append({"op": "rect", "x": n["x"], "y": n["y"], "w": n["w"], "h": n["h"],
                    "rx": rx, "fill": fill, "stroke": INK,
                    "sw": 1.7 if n["kind"] == "gene" else 1.4, "dash": dash,
                    "layer": "nodes", "gid": gid, "data": data})
    _node_label(ops, n, gid)

    if n["evidence"]:
        ops.append({"op": "text", "x": n["x"] + n["w"] - 5, "y": n["y"] + 11,
                    "s": ",".join(n["evidence"]), "size": 7.5, "anchor": "end",
                    "fill": "#7b8b9a", "layer": "nodes",
                    "gid": gid + "-src"})


def _node_label(ops, n, gid):
    size = 13.0
    style = "italic" if n["italic"] else "normal"
    nlines = len(n["lines"])
    y0 = n["cy"] - (nlines - 1) * 8.0 + 4.4
    for i, line in enumerate(n["lines"]):
        ops.append({"op": "text", "x": n["cx"], "y": y0 + i * 16.0, "s": line,
                    "size": size, "style": style, "anchor": "middle",
                    "fill": "#10202e", "layer": "nodes",
                    "gid": gid + ("-label" if nlines == 1 else "-label%d" % i)})


def _edge(ops, e):
    pts = [(float(p[0]), float(p[1])) for p in e["points"]]
    dash = DASH_MAP.get(e["dash"])
    gid = "rel-" + _safe(e["id"])
    data = {"from": e["from"], "to": e["to"], "semantic": e["semantic"],
            "verb": e["verb"], "confidence": e["confidence"],
            "src": ",".join(e["evidence"])}
    if e["feedback"]:
        data["routing"] = "feedback-return-lane"
    ops.append({"op": "poly", "pts": pts, "closed": False, "fill": None,
                "stroke": EDGE, "sw": e["width"], "dash": dash, "layer": "edges",
                "gid": gid, "data": data, "join": "round"})
    _head(ops, pts[-2], pts[-1], e["head"], e["width"], gid)
    if e["badge"]:
        _badge(ops, pts[-2], pts[-1], str(e["badge"]), gid)
    if e.get("label"):
        _edge_label(ops, pts, e["label"], e["semantic"], gid,
                    xy=e.get("label_xy"), box=e.get("label_box"))
    if e["feedback"]:
        p = pts[1]
        ops.append({"op": "text", "x": p[0] + 4, "y": p[1] - 5, "s": "feedback",
                    "size": 7.8, "anchor": "start", "fill": MUTED, "layer": "edges",
                    "gid": gid + "-route"})


def _head(ops, p0, p1, kind, sw, gid):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    size = 11.0
    if kind == "filled":
        a = [p1[0], p1[1]]
        b = [p1[0] - size * ux + 4.4 * px, p1[1] - size * uy + 4.4 * py]
        c = [p1[0] - size * ux - 4.4 * px, p1[1] - size * uy - 4.4 * py]
        ops.append({"op": "poly", "pts": [a, b, c], "closed": True, "fill": EDGE,
                    "stroke": EDGE, "sw": 0.6, "layer": "edges", "gid": gid + "-head",
                    "data": {"head": "filled"}})
    elif kind == "open":
        b = [p1[0] - size * ux + 5.0 * px, p1[1] - size * uy + 5.0 * py]
        c = [p1[0] - size * ux - 5.0 * px, p1[1] - size * uy - 5.0 * py]
        ops.append({"op": "poly", "pts": [b, [p1[0], p1[1]], c], "closed": False,
                    "fill": None, "stroke": EDGE, "sw": max(1.2, sw * 0.9),
                    "layer": "edges", "gid": gid + "-head", "data": {"head": "open"}})
    elif kind == "tbar":
        half = 7.0
        ops.append({"op": "line", "x1": p1[0] - half * px, "y1": p1[1] - half * py,
                    "x2": p1[0] + half * px, "y2": p1[1] + half * py,
                    "stroke": EDGE, "sw": max(2.2, sw * 1.3), "layer": "edges",
                    "gid": gid + "-head", "data": {"head": "tbar"}})
    # kind == 'none' -> a plain end, deliberately no head (binding)


def _badge(ops, p0, p1, text, gid):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    bx, by = p1[0] - ux * 22.0 - uy * 11.0, p1[1] - uy * 22.0 + ux * 11.0
    ops.append({"op": "circle", "cx": bx, "cy": by, "r": 7.6, "fill": "#ffffff",
                "stroke": EDGE, "sw": 1.0, "layer": "edges", "gid": gid + "-badge",
                "data": {"badge": text}})
    ops.append({"op": "text", "x": bx, "y": by + 3.0, "s": text, "size": 8.0,
                "anchor": "middle", "fill": "#10202e", "layer": "edges",
                "gid": gid + "-badge-text"})


def _edge_label(ops, pts, text, semantic, gid, xy=None, box=None):
    if xy:
        mx, my = float(xy[0]), float(xy[1])
        w = (box[2] - box[0]) if box else (tm.text_width(text, 8.6) + 6)
    else:
        best, best_len = None, -1.0
        for i in range(len(pts) - 1):
            seg = math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            if seg > best_len:
                best, best_len = i, seg
        if best is None:
            return
        p0, p1 = pts[best], pts[best + 1]
        mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
        w = tm.text_width(text, 8.6) + 6
    ops.append({"op": "rect", "x": mx - w / 2.0, "y": my - 9.0, "w": w, "h": 11.0,
                "rx": 2, "fill": "#ffffff", "stroke": None, "sw": 0,
                "layer": "edges", "gid": gid + "-label-halo"})
    ops.append({"op": "text", "x": mx, "y": my, "s": text, "size": 8.6,
                "anchor": "middle", "fill": EDGE, "layer": "edges",
                "gid": gid + "-label", "data": {"semantic": semantic}})


def _legend(ops, layout):
    lg = layout["legend"]
    x0, y0 = lg["x"], lg["y"]
    ops.append({"op": "rect", "x": x0, "y": y0, "w": lg["w"], "h": lg["h"], "rx": 6,
                "fill": "#ffffff", "stroke": FAINT, "sw": 1.0, "layer": "legend",
                "gid": "legend-box"})
    ops.append({"op": "text", "x": x0 + 10, "y": y0 + 16, "s": "Legend", "size": 10.5,
                "weight": "bold", "anchor": "start", "fill": INK, "layer": "legend",
                "gid": "legend-title"})
    cx = x0 + 10
    for ci, col in enumerate(lg["cols"]):
        ry = y0 + 30
        for k, it in enumerate(col["items"]):
            _legend_item(ops, cx, ry, it, lg["sample_w"], "%s%d%d" % (ci, k, 0))
            ry += lg["row_h"]
        cx += col["w"]
    if layout["legend"].get("note"):
        ops.append({"op": "text", "x": x0 + 10, "y": y0 + lg["h"] - 6,
                    "s": lg["note"], "size": 8.2, "anchor": "start", "fill": MUTED,
                    "layer": "legend", "gid": "legend-note"})


def _legend_item(ops, x, y, it, sample_w, uid="0"):
    grp = it["group"]
    if grp == "relation":
        st = lexicon.ARROW_STYLE[it["semantic"]]
        ops.append({"op": "line", "x1": x + 4, "y1": y - 3, "x2": x + sample_w - 10,
                    "y2": y - 3, "stroke": EDGE, "sw": 1.8,
                    "dash": DASH_MAP.get(st["dash"]), "layer": "legend",
                    "gid": "lg-" + it["semantic"] + "-" + uid})
        _head(ops, (x + 4, y - 3), (x + sample_w - 10, y - 3), st["head"], 1.8,
              "lg-" + it["semantic"] + "-" + uid)
    elif grp == "kind":
        st = lexicon.KIND_STYLE.get(it["kind"], lexicon.KIND_STYLE["protein"])
        ops.append({"op": "rect", "x": x + 6, "y": y - 12, "w": 26, "h": 14,
                    "rx": st.get("rx", 5), "fill": KIND_FILL.get(it["kind"], "#ffffff"),
                    "stroke": INK, "sw": 1.2, "dash": DASH_MAP.get(st.get("dash")),
                    "layer": "legend", "gid": "lg-kind-" + it["kind"] + "-" + uid})
    elif grp == "encoding":
        ops.append({"op": "rect", "x": x + 8, "y": y - 13, "w": 13, "h": 12, "rx": 2,
                    "fill": it.get("color") or "#ffffff", "stroke": INK, "sw": 0.9,
                    "layer": "legend",
                    "gid": "lg-enc-" + _safe(str(it.get("field")) + "-" + str(it.get("value"))) + "-" + uid})
    else:
        ops.append({"op": "rect", "x": x + 8, "y": y - 13, "w": 13, "h": 12, "rx": 2,
                    "fill": it.get("tint") or "#ffffff", "stroke": FAINT, "sw": 0.9,
                    "layer": "legend", "gid": "lg-comp-" + uid})
    ops.append({"op": "text", "x": x + sample_w + 4, "y": y, "s": it["label"],
                "size": 9.2, "anchor": "start", "fill": "#22323f", "layer": "legend",
                "gid": "lg-text-" + uid})


def _footer(ops, layout):
    y = layout["height"] - 8
    ops.append({"op": "text", "x": layout["content"]["x0"] - 30, "y": y,
                "s": "Editable source: .svg (named layers and ids); exports: .pdf, .png",
                "size": 8.0, "anchor": "start", "fill": "#8a99a8", "layer": "footer",
                "gid": "footer"})


def _safe(s):
    out = []
    for ch in str(s):
        out.append(ch if (ch.isalnum() or ch in "._-") else "_")
    return "".join(out)
