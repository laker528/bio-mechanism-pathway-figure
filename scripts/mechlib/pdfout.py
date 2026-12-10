"""Dependency-free vector PDF writer for the same primitive list as the SVG.

Why not convert the SVG?  Conversion backends differ in what they keep: MuPDF,
for example, silently drops SVG <marker> arrowheads, which would turn every
'inhibits' edge into an 'activates' edge in the PDF.  Drawing the primitives
twice from one list keeps the exported PDF semantically identical to the
editable SVG, and it works on a bare Python runtime with no third-party wheels.
"""

import math

from .textmetrics import text_width

PT_PER_PX = 0.75          # 1 px == 1/96 in == 0.75 pt
_S = [PT_PER_PX]          # active px->pt scale for the current render
_FONTS = {("normal", "normal"): "F1", ("bold", "normal"): "F2",
          ("normal", "italic"): "F3", ("bold", "italic"): "F2"}


def _rgb(hexcol):
    h = (hexcol or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    except ValueError:
        return [0, 0, 0]


def _pdfstr(s):
    out = []
    for ch in str(s):
        o = ord(ch)
        if ch in "()\\":
            out.append("\\" + ch)
        elif 32 <= o < 127:
            out.append(ch)
        elif o == 0x2013 or o == 0x2212:
            out.append("-")
        elif o == 0x2014:
            out.append("--")
        elif o == 0x2019:
            out.append("'")
        elif o in (0x2192,):
            out.append("->")
        elif o in (0x2190,):
            out.append("<-")
        elif o in (0x21BB, 0x21B7):
            out.append("~")
        elif o == 0x00B5:
            out.append("u")
        elif o in (0x03B1, 0x03B2, 0x03B3, 0x03B4):
            out.append({0x03B1: "a", 0x03B2: "b", 0x03B3: "g", 0x03B4: "d"}[o])
        else:
            out.append("?")
    return "".join(out)


def _lossy(s):
    return any(ord(c) > 126 for c in str(s))


def write(ops, layout, path, meta=None, scale=None, page_mm=None):
    """Render ops to a PDF.  Returns a manifest describing the result."""
    W, H = float(layout["width"]), float(layout["height"])
    s = scale if scale else PT_PER_PX
    if page_mm:
        s = (float(page_mm) / 25.4 * 72.0) / W
    _S[0] = s
    pw, ph = W * s, H * s
    warn = []
    text_lossy = [o for o in ops if o["op"] == "text" and _lossy(o.get("s", ""))]
    if text_lossy:
        warn.append("%d text strings contain characters outside PDF base-14 "
                    "WinAnsi and were transliterated" % len(text_lossy))

    c = []
    cur_font = None
    for o in ops:
        k = o["op"]
        if k in ("rect", "poly", "polyline", "poly"):
            pass
        if k == "rect":
            x, y = o["x"] * s, ph - (o["y"] + o["h"]) * s
            w, h = o["w"] * s, o["h"] * s
            rx = min((o.get("rx") or 0) * s, min(w, h) / 2.0)
            _paint(c, o)
            if rx > 0.2:
                _roundrect_path(c, x, y, w, h, rx)
            else:
                c.append("%.3f %.3f %.3f %.3f re" % (x, y, w, h))
            _finish(c, o)
        elif k in ("poly", "polyline"):
            pts = [(p[0] * s, ph - p[1] * s) for p in o["pts"]]
            _paint(c, o)
            c.append("%.3f %.3f m" % pts[0])
            for p in pts[1:]:
                c.append("%.3f %.3f l" % p)
            if o.get("closed") and o.get("fill") not in (None, "none"):
                c.append("h")
            _finish(c, o)
        elif k == "line":
            _paint(c, o)
            c.append("%.3f %.3f m" % (o["x1"] * s, ph - o["y1"] * s))
            c.append("%.3f %.3f l" % (o["x2"] * s, ph - o["y2"] * s))
            _finish(c, o)
        elif k == "circle":
            _paint(c, o)
            _circle_path(c, o["cx"] * s, ph - o["cy"] * s, o["r"] * s)
            _finish(c, o)
        elif k == "text":
            size = float(o.get("size", 12)) * s
            if size < 0.4:
                continue
            s_txt = _pdfstr(o.get("s", ""))
            w = text_width(o.get("s", ""), float(o.get("size", 12)),
                           bold=(o.get("weight") == "bold")) * s
            anchor = o.get("anchor", "start")
            x = o["x"] * s
            if anchor == "middle":
                x -= w / 2.0
            elif anchor == "end":
                x -= w
            y = ph - o["y"] * s
            font = _FONTS.get((o.get("weight") or "normal", o.get("style") or "normal"), "F1")
            r, g, b = _rgb(o.get("fill"))
            c.append("%.3f %.3f %.3f rg" % (r, g, b))
            if font != cur_font:
                c.append("/%s %.3f Tf" % (font, size))
                cur_font = font
            else:
                c.append("%.3f Tf" % size)
            c.append("BT %.3f %.3f Td (%s) Tj ET" % (x, y, s_txt))
    content = "\n".join(c).encode("latin-1", "replace")
    _write_pdf(path, content, pw, ph, meta or {})
    return {"backend": "biofig-internal-pdf", "path": path, "page_pt": [round(pw, 2),
                                                                         round(ph, 2)],
            "page_mm": [round(pw / 72.0 * 25.4, 1), round(ph / 72.0 * 25.4, 1)],
            "scale_pt_per_px": round(s, 4), "warnings": warn,
            "primitives": len(ops)}


def _paint(c, o):
    fill = o.get("fill")
    sc = _S[0]
    if fill in (None, "none"):
        if o.get("stroke"):
            r, g, b = _rgb(o.get("stroke"))
            c.append("%.3f %.3f %.3f RG" % (r, g, b))
            c.append("%.3f w" % ((o.get("sw") or 1) * sc))
        return
    r, g, b = _rgb(fill)
    c.append("%.3f %.3f %.3f rg" % (r, g, b))
    if o.get("stroke"):
        r2, g2, b2 = _rgb(o.get("stroke"))
        c.append("%.3f %.3f %.3f RG" % (r2, g2, b2))
        c.append("%.3f w" % ((o.get("sw") or 1) * sc))
    if o.get("dash"):
        c.append("[%s] 0 d" % " ".join("%.2f" % (float(v) * sc)
                                      for v in str(o["dash"]).split(",")))
    else:
        c.append("[] 0 d")


def _finish(c, o):
    fill = o.get("fill") not in (None, "none")
    stroke = bool(o.get("stroke"))
    if fill and stroke:
        c.append("B")
    elif fill:
        c.append("f")
    else:
        c.append("S")


def _roundrect_path(c, x, y, w, h, r):
    k = 0.5523 * r
    c.append("%.3f %.3f m" % (x + r, y))
    c.append("%.3f %.3f l" % (x + w - r, y))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (x + w - r + k, y, x + w, y + r - k, x + w, y + r))
    c.append("%.3f %.3f l" % (x + w, y + h - r))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (x + w, y + h - r + k, x + w - r + k, y + h, x + w - r, y + h))
    c.append("%.3f %.3f l" % (x + r, y + h))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (x + r - k, y + h, x, y + h - r + k, x, y + h - r))
    c.append("%.3f %.3f l" % (x, y + r))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (x, y + r - k, x + r - k, y, x + r, y))
    c.append("h")


def _circle_path(c, cx, cy, r):
    k = 0.5523 * r
    c.append("%.3f %.3f m" % (cx + r, cy))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (cx + r, cy + k, cx + k, cy + r, cx, cy + r))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (cx - k, cy + r, cx - r, cy + k, cx - r, cy))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (cx - r, cy - k, cx - k, cy - r, cx, cy - r))
    c.append("%.3f %.3f %.3f %.3f %.3f %.3f c" % (cx + k, cy - r, cx + r, cy - k, cx + r, cy))
    c.append("h")


def _write_pdf(path, content, pw, ph, meta):
    objs = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.3f %.3f] "
                 "/Resources << /Font << /F1 5 0 R /F2 6 0 R /F3 7 0 R >> "
                 "/ProcSet [/PDF /Text] >> /Contents 4 0 R >>" % (pw, ph)).encode("latin-1"))
    objs.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" +
                content + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                b"/Encoding /WinAnsiEncoding >>")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
                b"/Encoding /WinAnsiEncoding >>")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique "
                b"/Encoding /WinAnsiEncoding >>")
    info = ("<< /Producer (biofig %s) /Title (%s) /Creator (biofig) >>"
            % (meta.get("version", "1.0"), _pdfstr(meta.get("title", "Mechanism figure"))))
    objs.append(info.encode("latin-1"))

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref_at = len(out)
    n = len(objs) + 1
    out += ("xref\n0 %d\n" % n).encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += ("trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (n, len(objs), xref_at)).encode()
    with open(path, "wb") as fh:
        fh.write(bytes(out))
