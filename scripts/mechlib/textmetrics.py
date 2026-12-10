"""Deterministic text metrics without external fonts.

Widths follow the Helvetica AFM advance widths (units per 1000 em).  The same
table drives node sizing, label halos, legend layout and PDF text placement so
that the SVG view and the PDF view agree on where every string ends.
"""

_ASCII_W = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667,
    "'": 191, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333,
    ".": 278, "/": 278, ":": 278, ";": 278, "<": 584, "=": 584, ">": 584,
    "?": 556, "@": 1015, "[": 278, "\\": 278, "]": 278, "^": 469, "_": 556,
    "`": 333, "{": 334, "|": 260, "}": 334, "~": 584,
}
for _c in "0123456789":
    _ASCII_W[_c] = 556
for _c, _w in zip(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    [667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833,
     722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611],
):
    _ASCII_W[_c] = _w
for _c, _w in zip(
    "abcdefghijklmnopqrstuvwxyz",
    [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833,
     556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500],
):
    _ASCII_W[_c] = _w

# Cyrillic/Greek/CJK fall back to a fixed advance; CJK is full-width.
_WIDE_RANGES = ((0x2E80, 0x9FFF), (0xAC00, 0xD7AF), (0xF900, 0xFAFF),
                (0xFF00, 0xFF60))


def char_width(ch, size):
    o = ord(ch)
    if o < 128:
        return _ASCII_W.get(ch, 556) / 1000.0 * size
    if o in (0x2013, 0x2014):            # en/em dash
        return 1.0 * size
    if o in (0x2192, 0x2190, 0x2191, 0x2193, 0x21BB, 0x21B7):
        return 1.0 * size
    if o in (0x02264,):
        return 1.0 * size
    for lo, hi in _WIDE_RANGES:
        if lo <= o <= hi:
            return 1.0 * size
    return 0.56 * size


def text_width(s, size, bold=False):
    w = sum(char_width(c, size) for c in str(s))
    return w * (1.045 if bold else 1.0)


def wrap(text, max_w, size, bold=False):
    """Greedy wrap on spaces; CJK characters may break anywhere."""
    words, lines, cur = str(text).split(" "), [], ""
    for word in words:
        cand = word if not cur else cur + " " + word
        if text_width(cand, size, bold) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    out = []
    for line in lines:
        if text_width(line, size, bold) <= max_w:
            out.append(line)
            continue
        chunk = ""
        for ch in line:
            if text_width(chunk + ch, size, bold) > max_w and chunk:
                out.append(chunk)
                chunk = ch
            else:
                chunk += ch
        if chunk:
            out.append(chunk)
    return out or [""]


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)
