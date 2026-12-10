"""Export ladder: SVG -> PDF/PNG with an explicit, recorded backend.

Backends are tried in fidelity order and every attempt is logged, so a missing
converter never turns into a silent lie: result.json states which backend made
the file and the checks that could not run without it.
"""

import hashlib
import os
import shutil
import subprocess

from . import pdfout

PNG_MIN_DPI = 200


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _try(fn):
    try:
        out = fn()
        return True, out, None
    except Exception as exc:                       # noqa: BLE001 - recorded, not raised
        return False, None, "%s: %s" % (type(exc).__name__, exc)


def _run(cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=180)
    if proc.returncode != 0:
        raise RuntimeError("exit %d: %s" % (proc.returncode,
                                           proc.stderr.decode("utf-8", "replace")[:300]))


def to_pdf(svg_path, pdf_path, layout, dpi, meta, page_mm=None):
    attempts = []

    def via_cairosvg():
        import cairosvg
        cairosvg.svg2pdf(url=svg_path, write_to=pdf_path)
        return "cairosvg"

    def via_inkscape():
        exe = shutil.which("inkscape") or shutil.which("inkscape.exe")
        if not exe:
            raise RuntimeError("inkscape not found")
        _run([exe, svg_path, "--export-type=pdf", "--export-filename=" + pdf_path])
        return "inkscape"

    def via_rsvg():
        exe = shutil.which("rsvg-convert")
        if not exe:
            raise RuntimeError("rsvg-convert not found")
        _run([exe, "-f", "pdf", "-o", pdf_path, svg_path])
        return "rsvg-convert"

    def via_fitz():
        import fitz
        doc = fitz.open(svg_path)
        pdf_bytes = doc.convert_to_pdf()
        with open(pdf_path, "wb") as fh:
            fh.write(pdf_bytes)
        return "pymupdf-svg"

    def via_internal():
        ops = meta["_ops"]
        res = pdfout.write(ops, layout, pdf_path, meta=meta, page_mm=page_mm)
        meta["_pdf_warnings"] = res.get("warnings") or []
        return "biofig-internal-pdf"

    for name, fn in (("cairosvg", via_cairosvg), ("inkscape", via_inkscape),
                     ("rsvg-convert", via_rsvg), ("pymupdf", via_fitz),
                     ("internal", via_internal)):
        ok, backend, err = _try(fn)
        attempts.append({"backend": name, "ok": ok, "error": err})
        if ok and os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 800:
            return {"path": pdf_path, "backend": backend, "bytes": os.path.getsize(pdf_path),
                    "sha1": sha1(pdf_path), "attempts": attempts,
                    "warnings": meta.get("_pdf_warnings") or [],
                    "page_pt": _page_size(pdf_path)}
        if ok:
            attempts[-1]["error"] = "output missing or too small"
    raise RuntimeError("no PDF backend succeeded: %s" % attempts)


def to_png(svg_path, png_path, pdf_path, layout, dpi, attempts_log=None):
    attempts = attempts_log if attempts_log is not None else []
    scale = float(dpi) / 96.0

    def via_cairosvg():
        import cairosvg
        cairosvg.svg2png(url=svg_path, write_to=png_path, scale=scale)
        return "cairosvg"

    def via_inkscape():
        exe = shutil.which("inkscape") or shutil.which("inkscape.exe")
        if not exe:
            raise RuntimeError("inkscape not found")
        _run([exe, svg_path, "--export-type=png", "--export-filename=" + png_path,
              "--export-dpi=%d" % int(dpi)])
        return "inkscape"

    def via_rsvg():
        exe = shutil.which("rsvg-convert")
        if not exe:
            raise RuntimeError("rsvg-convert not found")
        _run([exe, "-d", str(int(dpi)), "-p", str(int(dpi)), "-o", png_path, svg_path])
        return "rsvg-convert"

    def via_fitz():
        import fitz
        doc = fitz.open(pdf_path)
        pix = doc[0].get_pixmap(dpi=int(dpi))
        pix.save(png_path)
        return "pymupdf-pdf"

    for name, fn in (("cairosvg", via_cairosvg), ("inkscape", via_inkscape),
                     ("rsvg-convert", via_rsvg), ("pymupdf", via_fitz)):
        ok, backend, err = _try(fn)
        attempts.append({"backend": name, "ok": ok, "error": err})
        if ok and os.path.exists(png_path) and os.path.getsize(png_path) > 1000:
            w, h = _png_size(png_path)
            return {"path": png_path, "backend": backend, "bytes": os.path.getsize(png_path),
                    "sha1": sha1(png_path), "width_px": w, "height_px": h,
                    "dpi": int(dpi), "attempts": attempts}
    return {"path": None, "backend": None, "attempts": attempts,
            "error": "no PNG backend available (install cairosvg, inkscape, "
                     "rsvg-convert or pymupdf)"}


def _page_size(pdf_path):
    try:
        import fitz
        doc = fitz.open(pdf_path)
        r = doc[0].rect
        return [round(r.width, 2), round(r.height, 2)]
    except Exception:
        with open(pdf_path, "rb") as fh:
            head = fh.read(2000).decode("latin-1", "replace")
        import re
        m = re.search(r"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", head)
        if m:
            return [round(float(m.group(3)), 2), round(float(m.group(4)), 2)]
    return None


def _png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return (None, None)
    w = int.from_bytes(head[16:20], "big")
    h = int.from_bytes(head[20:24], "big")
    return (w, h)


def pdf_text_present(pdf_path):
    """True if the PDF keeps real text operators (not outlines-only)."""
    try:
        import fitz
        doc = fitz.open(pdf_path)
        return len(doc[0].get_text().strip()) > 0, doc[0].get_text()[:200]
    except Exception:
        try:
            with open(pdf_path, "rb") as fh:
                raw = fh.read()
            return (b" Tj" in raw or b" TJ" in raw), ""
        except Exception:
            return (None, "")
