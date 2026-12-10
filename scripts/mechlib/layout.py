"""Deterministic compartment-aware layout for mechanism diagrams.

Rules that carry scientific meaning:

* bands are stacked in the order the author declared, so extracellular -> membrane
  -> cytosol -> nucleus reads top to bottom;
* a transmembrane receptor is anchored on the membrane band and physically
  crosses it, never floating inside the bilayer;
* horizontal position encodes pathway depth (longest-path layering), so an
  arrow that points leftwards is either a declared feedback loop or a mistake;
* feedback edges use an explicit return lane outside the node columns instead
  of being drawn backwards through the nodes.

No randomness and no wall-clock input, so repeated runs of the same spec produce
byte-identical geometry.
"""

from . import lexicon, textmetrics as tm

import math

FONT = 13.0
SMALL = 9.0
MIN_NODE_W = 116.0
MARGIN_L = 118.0
MARGIN_R = 96.0
MARGIN_T = 34.0
MARGIN_B = 26.0
GAP_V = 16.0


def _band_heights(spec, groups, layer):
    """Height of each band = enough rows for its busiest column."""
    out = {}
    for c in spec.compartments:
        if c["kind"] == "membrane":
            out[c["id"]] = 58.0
            continue
        per_layer = {}
        for e in groups.get(c["id"], []):
            per_layer[layer.get(e.id, 0)] = per_layer.get(layer.get(e.id, 0), 0) + 1
        rows = max([1] + list(per_layer.values()))
        out[c["id"]] = max(104.0, 52.0 + rows * 52.0)
    return out


def _layers(spec, issues):
    """Longest-path layering on forward edges; back edges become feedback."""
    ids = [e.id for e in spec.entities]
    succ = {i: [] for i in ids}
    pred = {i: [] for i in ids}
    fb = set()
    for r in spec.relations:
        s, t = spec.entity(r.source), spec.entity(r.target)
        if s is None or t is None:
            continue
        if s.id == t.id:
            fb.add(r.id)
            issues.append({"level": "warning", "code": "self_loop",
                           "detail": "relation %s links %s to itself; drawn as a "
                                     "self-loop tag, not an edge" % (r.id, s.id)})
            continue
        if r.feedback:
            fb.add(r.id)
            continue
        succ[s.id].append((t.id, r.id))
        pred[t.id].append((s.id, r.id))

    # Kahn topological order; edges inside a cycle are broken and reported.
    indeg = {i: len(pred[i]) for i in ids}
    queue = [i for i in ids if indeg[i] == 0]
    order = []
    while queue:
        queue.sort(key=lambda x: [e.idx for e in spec.entities if e.id == x][0])
        n = queue.pop(0)
        order.append(n)
        for m, rid in succ[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) < len(ids):
        remaining = [i for i in ids if i not in order]
        for n in remaining:
            for m, rid in succ[n]:
                if m in remaining:
                    fb.add(rid)
                    succ[n] = [(x, r) for (x, r) in succ[n] if r != rid]
                    pred[m] = [(x, r) for (x, r) in pred[m] if r != rid]
                    issues.append({"level": "warning", "code": "cycle_broken",
                                   "detail": "cycle through %s -> %s: relation %s is "
                                             "drawn as a feedback return lane" % (n, m, rid)})
        # redo with the cycle edges removed
        indeg = {i: len(pred[i]) for i in ids}
        queue = [i for i in ids if indeg[i] == 0]
        order = []
        while queue:
            order.sort()
            n = queue.pop(0)
            order.append(n)
            for m, _rid in succ[n]:
                indeg[m] -= 1
                if indeg[m] == 0:
                    queue.append(m)
        order += [i for i in ids if i not in order]

    layer = {i: 0 for i in ids}
    for n in order:
        for m, _rid in succ[n]:
            layer[m] = max(layer[m], layer[n] + 1)
    for r in spec.relations:
        if r.id in fb:
            layer.setdefault(r.source, 0)
            layer.setdefault(r.target, 0)
    return layer, fb, succ, pred


def _node_size(e):
    label = e.label
    lines = [label]
    w = max(MIN_NODE_W, tm.text_width(label, FONT, bold=False) + 34)
    if w > 232:
        lines = tm.wrap(label, 196, FONT)
        w = max(MIN_NODE_W, max(tm.text_width(l, FONT) for l in lines) + 34)
    h = 40 if len(lines) == 1 else 40 + 16 * (len(lines) - 1)
    if e.width:
        try:
            w = max(w, float(e.width))
        except (TypeError, ValueError):
            pass
    return w, h, lines


def _fill_for(e, spec, legend_encodings, issues):
    for enc in spec.encodings:
        if str(enc.get("channel", "")).lower() not in ("fill", "colour", "color",
                                                       "node_fill"):
            continue
        field = enc.get("field")
        values = enc.get("values") or enc.get("mapping") or {}
        if not field or not isinstance(values, dict):
            continue
        key = e.data.get(field)
        if key is None:
            continue
        col = values.get(str(key))
        if col:
            legend_encodings.setdefault(str(field), {"values": values,
                                                     "source": enc.get("source")})
            return col
    return None


def build(spec):
    issues = []
    layer, fb_rels, succ, pred = _layers(spec, issues)

    # -- entity -> compartment, with hard check on membrane receptors --------
    groups = {}
    comp_of = {}
    membrane_ids = [c["id"] for c in spec.compartments if c["kind"] == "membrane"]
    default_band = None
    for c in spec.compartments:
        if c["kind"] not in ("membrane",):
            default_band = default_band or c["id"]
    for e in spec.entities:
        comp = e.compartment
        if not comp or spec.compartment(comp) is None:
            if comp:
                issues.append({"level": "warning", "code": "unknown_compartment",
                               "detail": "entity %s names compartment '%s' which is not "
                                         "declared; placed in %s"
                                         % (e.id, comp, default_band or "the only band")})
            comp = default_band or (spec.compartments[0]["id"] if spec.compartments else "cell")
        if e.shape == "receptor_tm" and comp not in membrane_ids:
            issues.append({"level": "error", "code": "receptor_off_membrane",
                           "detail": "entity %s is a transmembrane receptor but sits in "
                                     "'%s'; a receptor outside the membrane band is a "
                                     "topology error" % (e.id, comp)})
        comp_of[e.id] = comp
        groups.setdefault(comp, []).append(e)

    bands_h = _band_heights(spec, groups, layer)
    n_layers = max(layer.values()) + 1 if layer else 1
    content_w = max(560.0, spec.width - MARGIN_L - MARGIN_R)
    col_w = content_w / float(max(1, n_layers))

    nodes = []
    enc_legend = {}
    for e in spec.entities:
        w, h, lines = _node_size(e)
        lg = layer.get(e.id, 0)
        cx = MARGIN_L + (lg + 0.5) * col_w
        nodes.append({
            "id": e.id, "label": e.label, "lines": lines,
            "kind": e.kind, "compartment": comp_of[e.id],
            "x": cx - w / 2.0, "y": 0.0, "w": w, "h": h, "cx": cx,
            "italic": e.is_italic, "shape": e.shape,
            "evidence": e.evidence, "data": e.data, "note": e.note,
            "layer": lg,
            "fill": _fill_for(e, spec, enc_legend, issues),
        })
    by_id = {n["id"]: n for n in nodes}

    # -- vertical placement inside each band --------------------------------
    y = MARGIN_T + 62.0
    bands = []
    for c in spec.compartments:
        bh = bands_h[c["id"]]
        band = {"id": c["id"], "label": c["label"], "kind": c["kind"],
                "y0": y, "y1": y + bh, "tint": lexicon.COMPARTMENT_TINT.get(c["kind"], "#fbfbfb")}
        bands.append(band)
        members = [n for n in nodes if n["compartment"] == c["id"]]
        per_layer = {}
        for n in members:
            per_layer.setdefault(n["layer"], []).append(n)
        for lg in sorted(per_layer):
            col = sorted(per_layer[lg], key=lambda n: n["id"])
            total = sum(n["h"] for n in col) + GAP_V * (len(col) - 1)
            cy = band["y0"] + band["y1"] - band["y0"]
            top = band["y0"] + max(14.0, (bh - total) / 2.0)
            if c["kind"] == "membrane":
                top = (band["y0"] + band["y1"]) / 2.0 - total / 2.0
            for n in col:
                n["y"] = top
                n["band_y0"] = band["y0"]
                n["band_y1"] = band["y1"]
                top += n["h"] + GAP_V
        y += bh
    band_bottom = y

    for n in nodes:
        n["cy"] = n["y"] + n["h"] / 2.0

    # receptors must straddle the membrane band
    for b in bands:
        if b["kind"] != "membrane":
            continue
        bc = (b["y0"] + b["y1"]) / 2.0
        for n in nodes:
            if n["compartment"] == b["id"] and n["shape"] == "receptor_tm":
                n["h"] = max(n["h"], 84.0)
                n["y"] = bc - n["h"] / 2.0
                n["cy"] = n["y"] + n["h"] / 2.0
                n["tm_band"] = [b["y0"], b["y1"]]

    # -- edges --------------------------------------------------------------
    # Fan-out: several relations leaving one entity must not share a lane, or
    # two edges to sibling targets merge and read as a chain.
    fan = {}
    for r in spec.relations:
        s, t = by_id.get(r.source), by_id.get(r.target)
        if s is None or t is None:
            continue
        if s["id"] == t["id"]:
            fan.setdefault((s["id"], "self"), []).append(r.id)
            continue
        key = (s["id"], "same" if abs(t["cy"] - s["cy"]) < 2 else "cross")
        fan.setdefault(key, []).append(r.id)

    edges = []
    used_sem = []
    for r in spec.relations:
        s, t = by_id.get(r.source), by_id.get(r.target)
        if s is None or t is None:
            continue
        sem = r.semantic if r.semantic in lexicon.SEMANTICS else "unknown"
        if sem not in used_sem:
            used_sem.append(sem)
        style = lexicon.ARROW_STYLE[sem]
        if s["id"] == t["id"]:
            pts, pref, feedback = _self_loop(s), "longest", False
            edges.append({
                "id": r.id, "from": r.source, "to": r.target, "semantic": sem,
                "verb": r.verb, "badge": r.badge, "dash": style["dash"],
                "head": style["head"], "points": pts, "feedback": False,
                "evidence": r.evidence, "confidence": r.confidence,
                "label": r.verb if r.show_label else None,
                "label_pref": pref, "note": r.note,
                "width": float(r.raw.get("width", 1.8) or 1.8),
                "self_loop": True,
            })
            continue
        feedback = (r.id in fb_rels or r.feedback or t["layer"] < s["layer"]
                    or t["cx"] + 1.0 < s["cx"])
        key = (s["id"], "same" if abs(t["cy"] - s["cy"]) < 2 else "cross")
        group = fan.get(key, [r.id])
        k, n = group.index(r.id), len(group)
        offset = 0.0 if feedback else (k - (n - 1) / 2.0) * 9.0
        long_same_band = (abs(t["cy"] - s["cy"]) < 2
                          and abs(t["layer"] - s["layer"]) > 1)
        if feedback:
            pts, pref = _route(s, t, True, offset, fan_out=n > 1, nodes=nodes), "horizontal"
        elif long_same_band:
            pts, pref = _route_bypass(s, t, offset, nodes), "horizontal"
        else:
            pts, pref = _route(s, t, False, offset, fan_out=n > 1, nodes=nodes), "longest"
        edges.append({
            "id": r.id, "from": r.source, "to": r.target, "semantic": sem,
            "verb": r.verb, "badge": r.badge, "dash": style["dash"],
            "head": style["head"], "points": pts, "feedback": feedback,
            "evidence": r.evidence, "confidence": r.confidence,
            "label": r.verb if r.show_label else None,
            "label_pref": pref,
            "note": r.note,
            "width": float(r.raw.get("width", 1.8) or 1.8),
        })

    # -- legend -------------------------------------------------------------
    _place_labels(edges, nodes)
    legend = _legend(spec, used_sem, enc_legend, nodes, edges, content_w)
    height_needed = band_bottom + 34.0 + legend["h"] + MARGIN_B
    width_needed = MARGIN_L + MARGIN_R + content_w
    width = max(width_needed, spec.width)
    height = max(height_needed, spec.height)
    legend["y"] = band_bottom + 34.0
    legend["x"] = MARGIN_L - 30.0

    return {
        "width": width, "height": height,
        "content": {"x0": MARGIN_L, "y0": MARGIN_T, "x1": MARGIN_L + content_w,
                    "y1": band_bottom},
        "bands": bands, "nodes": nodes, "edges": edges, "legend": legend,
        "layers": n_layers, "issues": issues,
        "font": spec.font, "title": spec.title, "subtitle": spec.subtitle,
        "print_mm": _print_width(spec, width),
    }


def _print_width(spec, width):
    """Physical width of the exported page.

    0.198 mm/px puts 13 px body text at about 7.3 pt, i.e. journal body size,
    and keeps the page inside a normal figure column instead of producing a
    40 cm-wide PDF page.
    """
    fig = spec.raw.get("figure") or {}
    if fig.get("print_width_mm"):
        try:
            return float(fig["print_width_mm"])
        except (TypeError, ValueError):
            pass
    return max(150.0, min(330.0, width * 0.198))


def _hits(pts, s, t, nodes):
    """How many bystander boxes a route runs through."""
    ends = {s["id"], t["id"]}
    n = 0
    for b in nodes:
        if b["id"] in ends:
            continue
        box = (b["x"] + 2, b["y"] + 2, b["x"] + b["w"] - 2, b["y"] + b["h"] - 2)
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            if abs(ay - by) < 0.5:
                lo, hi = min(ax, bx), max(ax, bx)
                if box[1] < ay < box[3] and lo < box[2] and hi > box[0]:
                    n += 1
                    break
            elif abs(ax - bx) < 0.5:
                lo, hi = min(ay, by), max(ay, by)
                if box[0] < ax < box[2] and lo < box[3] and hi > box[1]:
                    n += 1
                    break
        if n > 3:
            break
    return n


def _route(s, t, feedback, offset=0.0, fan_out=False, nodes=None):
    """Orthogonal route; feedback goes through an outside return lane.

    A cross-band edge enters the target from its left side whenever the target
    column holds more than one entity.  Entering from the top would make the
    edge run through the upper sibling and read as 'upper sibling -> lower
    sibling', which is a different mechanism claim.
    """
    if feedback:
        best, best_hits = None, None
        for lane_y in (t["y"] - 20.0, t["y"] - 34.0, min(s["y"], t["y"]) - 20.0,
                       t["y"] + t["h"] + 20.0):
            lane_x = s["x"] - 42.0 if t["cx"] < s["cx"] else s["x"] + s["w"] + 42.0
            if t["cx"] < s["cx"]:
                pts = [[s["x"], s["cy"]], [lane_x, s["cy"]], [lane_x, lane_y],
                       [t["cx"], lane_y], [t["cx"], t["y"]]]
            else:
                pts = [[s["x"] + s["w"], s["cy"]], [lane_x, s["cy"]], [lane_x, lane_y],
                       [t["cx"], lane_y], [t["cx"], t["y"]]]
            hits = _hits(pts, s, t, nodes) if nodes else 0
            if best is None or hits < best_hits:
                best, best_hits = pts, hits
            if hits == 0:
                break
        return best

    same_band = abs(s["cy"] - t["cy"]) < 2
    if same_band:
        y = s["cy"] + offset
        if t["cx"] > s["cx"]:
            x0, x1 = s["x"] + s["w"], t["x"]
            mx = (x0 + x1) / 2.0
            return [[x0, s["cy"]], [mx, y], [mx, t["cy"]], [x1, t["cy"]]]
        x0, x1 = s["x"], t["x"] + t["w"]
        mx = (x0 + x1) / 2.0
        return [[x0, s["cy"]], [mx, y], [mx, t["cy"]], [x1, t["cy"]]]

    lane = s["cx"] + offset
    if t["cy"] > s["cy"]:                          # downstream, lower band
        if abs(t["cx"] - s["cx"]) < 6 and not fan_out:
            return [[lane, s["y"] + s["h"]], [lane, t["y"]]]
        enter_left = t["x"] >= lane
        ex = t["x"] if enter_left else t["x"] + t["w"]
        return [[lane, s["y"] + s["h"]], [lane, t["cy"]], [ex, t["cy"]]]
    if abs(t["cx"] - s["cx"]) < 6 and not fan_out:
        return [[lane, s["y"]], [lane, t["y"] + t["h"]]]
    enter_left = t["x"] >= lane
    ex = t["x"] if enter_left else t["x"] + t["w"]
    return [[lane, s["y"]], [lane, t["cy"]], [ex, t["cy"]]]


def _self_loop(n):
    """Autoregulation / autophosphorylation: a small loop on the node itself."""
    top = n["y"]
    x_in = n["cx"] - n["w"] * 0.22
    x_out = n["cx"] + n["w"] * 0.22
    lift = 22.0
    return [[x_in, top], [x_in, top - lift], [x_out, top - lift], [x_out, top]]


def _route_bypass(s, t, offset, nodes):
    """Edge spanning several columns in one band: go round the node row.

    A straight line from column 1 to column 4 would run through the boxes in
    columns 2 and 3 and read as if those entities relayed the signal.
    """
    sib_above = [n for n in nodes if n["id"] != t["id"]
                 and n["compartment"] == t["compartment"]
                 and n["layer"] == t["layer"] and n["y"] < t["y"] - 1]
    sib_below = [n for n in nodes if n["id"] != t["id"]
                 and n["compartment"] == t["compartment"]
                 and n["layer"] == t["layer"] and n["y"] > t["y"] + 1]
    room_top = min(s["y"], t["y"]) - s["band_y0"]
    room_bot = s["band_y1"] - max(s["y"] + s["h"], t["y"] + t["h"])
    upper = (not sib_above) and room_top > 26
    if not upper and (sib_below or room_bot < 22):
        upper = bool(room_top > 22)
    lane = (s["band_y0"] + 15.0 + offset * 0.5) if upper else \
           (s["band_y1"] - 15.0 - offset * 0.5)
    rightward = t["cx"] > s["cx"]
    x_exit = (s["x"] + s["w"]) if rightward else s["x"]
    x_edge = x_exit + 13.0 if rightward else x_exit - 13.0
    y_end = t["y"] if upper else t["y"] + t["h"]
    return [[x_exit, s["cy"]], [x_edge, s["cy"]], [x_edge, lane], [t["cx"], lane],
            [t["cx"], y_end]]


def _place_labels(edges, nodes):
    """Pack edge labels without covering nodes or each other.

    Candidate slots walk along the preferred segment, step off it
    perpendicular, and finally try the clear space above and below the node
    row (the usual journal placement for a label on a very short link).
    Positions are fixed here, not at draw time, so the checks can verify them.
    """
    nmap = {n["id"]: n for n in nodes}
    occupied = [[n["x"] - 2, n["y"] - 2, n["x"] + n["w"] + 2, n["y"] + n["h"] + 2]
                for n in nodes]
    for e in edges:
        if not e.get("label"):
            continue
        pts = e["points"]
        w = tm.text_width(e["label"], 8.6) + 8
        h = 11.0
        pref = e.get("label_pref")
        segs = []
        for i in range(len(pts) - 1):
            dx = abs(pts[i + 1][0] - pts[i][0])
            dy = abs(pts[i + 1][1] - pts[i][1])
            if pref == "horizontal" and dy > 1.0:
                continue
            segs.append((math.hypot(dx, dy), i))
        if not segs:
            segs = [(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]), i)
                    for i in range(len(pts) - 1)]
        segs.sort(reverse=True)

        cands = []
        for _len, i in segs[:2]:
            p0, p1 = pts[i], pts[i + 1]
            vertical = abs(p1[0] - p0[0]) < 1.0
            for frac in (0.5, 0.38, 0.62, 0.28, 0.72):
                mx = p0[0] + (p1[0] - p0[0]) * frac
                my = p0[1] + (p1[1] - p0[1]) * frac
                for off in (0, -13, 13, -24, 24):
                    cands.append((mx + off, my) if vertical else (mx, my + off))
        src, dst = nmap.get(e["from"]), nmap.get(e["to"])
        if src and dst and abs(src["cy"] - dst["cy"]) < 2:
            y_top = min(src["y"], dst["y"]) - 8.0
            y_bot = max(src["y"] + src["h"], dst["y"] + dst["h"]) + 14.0
            mx = (src["cx"] + dst["cx"]) / 2.0
            cands += [(mx, y_top), (mx, y_bot)]

        chosen, placed = None, True
        for x, y in cands:
            box = [x - w / 2.0, y - h + 2, x + w / 2.0, y + 2]
            if not _overlaps(box, occupied):
                chosen = (x, y, box)
                break
        if not chosen:
            placed = False
            p0, p1 = pts[0], pts[-1]
            x, y = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            chosen = (x, y, [x - w / 2.0, y - h + 2, x + w / 2.0, y + 2])
        e["label_xy"] = [round(chosen[0], 2), round(chosen[1], 2)]
        e["label_box"] = [round(v, 2) for v in chosen[2]]
        e["label_placed"] = placed
        occupied.append(chosen[2])


def _overlaps(box, boxes, pad=1.0):
    for b in boxes:
        if (box[0] - pad < b[2] and b[0] - pad < box[2]
                and box[1] - pad < b[3] and b[1] - pad < box[3]):
            return True
    return False


def _legend(spec, used_sem, enc_legend, nodes, edges, content_w):
    items = []
    for sem in used_sem:
        st = lexicon.ARROW_STYLE[sem]
        echo = []
        for r in edges:
            if r["semantic"] == sem and r["label"] and r["label"] not in echo:
                echo.append(r["label"])
        items.append({"group": "relation", "semantic": sem,
                      "label": st["label"] + ((" (used as: " + ", ".join(echo[:3]) + ")")
                                              if echo else ""),
                      "glyph": st["glyph"]})
    kinds = []
    for n in nodes:
        if n["kind"] not in kinds:
            kinds.append(n["kind"])
    for k in kinds:
        st = lexicon.KIND_STYLE.get(k, lexicon.KIND_STYLE["protein"])
        items.append({"group": "kind", "kind": k, "label": st["legend"]})
    for field, meta in enc_legend.items():
        for val, col in (meta.get("values") or {}).items():
            items.append({"group": "encoding", "field": field, "value": val,
                          "color": col,
                          "label": "%s = %s" % (field, val)})
    for b in spec.compartments:
        items.append({"group": "compartment", "label": b["label"],
                      "tint": lexicon.COMPARTMENT_TINT.get(b["kind"], "#fbfbfb")})

    sample_w = 56.0
    col_min = 300.0
    ncols = max(1, min(4, int(max(1.0, content_w + 56.0) // col_min)))
    per_col = (len(items) + ncols - 1) // ncols if items else 1
    row_h = 21.0
    h = 26.0 + per_col * row_h + 22.0
    cols = []
    for i in range(ncols):
        chunk = items[i * per_col:(i + 1) * per_col]
        if chunk:
            wmax = max(tm.text_width(it["label"], 9.5) for it in chunk)
            cols.append({"items": chunk, "w": sample_w + 12 + wmax + 26})
    total_w = sum(c["w"] for c in cols)
    if total_w > content_w + 56.0:
        scale = (content_w + 56.0) / total_w
        for c in cols:
            c["w"] *= scale
    return {"w": min(total_w, content_w + 56.0), "h": h, "cols": cols,
            "row_h": row_h, "sample_w": sample_w,
            "note": "Geometry, not colour, encodes relation type; colour encodes "
                    "expression data only."}
