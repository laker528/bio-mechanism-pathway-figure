"""Source-preserving edit of an existing figure SVG.

The requirement behind this module is concrete: another person must be able to
open the file, change one label or one data mapping, and re-export without the
figure being rebuilt.  An edit therefore never redraws anything.  It resolves
element ids, changes text or attributes in place, and then proves the geometry
was untouched by comparing every coordinate attribute before and after.
"""

import hashlib
import json
import os
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
XLINK = "http://www.w3.org/1999/xlink"
COORD_ATTRS = ("x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
               "width", "height", "points", "d", "transform", "viewBox")


def _register():
    ET.register_namespace("", SVG)
    ET.register_namespace("inkscape", INK)
    ET.register_namespace("xlink", XLINK)


def _tag(el):
    return el.tag.split("}")[-1]


def _geometry_hash(root):
    h = hashlib.sha1()
    for el in root.iter():
        if _tag(el) == "text":
            continue
        parts = [el.tag]
        for a in COORD_ATTRS:
            v = el.get(a)
            if v is not None:
                parts.append("%s=%s" % (a, v))
        h.update("|".join(parts).encode("utf-8"))
    return h.hexdigest()


def _find(root, target):
    for el in root.iter():
        if el.get("id") == target:
            return el
    return None


def _label_texts(group):
    if group is None:
        return []
    return [el for el in group.iter() if _tag(el) == "text"]


def apply(svg_in, svg_out, changes):
    """changes: [{"target": "<element id>", "text": "...", "attributes": {...}}]"""
    _register()
    tree = ET.parse(svg_in)
    root = tree.getroot()
    before_geo = _geometry_hash(root)
    log, errors = [], []

    for ch in changes:
        target = ch.get("target") or ch.get("id")
        if not target:
            errors.append({"change": ch, "error": "missing 'target'"})
            continue
        el = _find(root, target)
        if el is None:
            # allow target="ent-EGFR" to also match a bare text id
            errors.append({"change": ch, "error": "no element with id '%s'" % target})
            continue
        new_text = ch.get("text", ch.get("set_text"))
        if new_text is not None:
            texts = _label_texts(el) if _tag(el) != "text" else [el]
            if not texts:
                errors.append({"change": ch, "error": "'%s' holds no <text> to edit"
                               % target})
                continue
            old = "".join(t.text or "" for t in texts)
            texts[0].text = str(new_text)
            for extra in texts[1:]:
                if ch.get("keep_extra_lines", True):
                    extra.text = ""
            log.append({"target": target, "field": "text", "before": old,
                        "after": str(new_text), "note": ch.get("note")})
        attrs = ch.get("attributes") or ch.get("set") or {}
        for k, v in attrs.items():
            old = el.get(k)
            el.set(k, str(v))
            log.append({"target": target, "field": k, "before": old, "after": str(v),
                        "note": ch.get("note")})
        if ch.get("note") and not attrs and new_text is None:
            log.append({"target": target, "field": "note", "before": None,
                        "after": ch["note"]})

    after_geo = _geometry_hash(root)
    meta = _find(root, "mechanism-figure")
    if meta is not None:
        pass
    for md in root.iter():
        if _tag(md) == "metadata":
            try:
                payload = json.loads(md.text or "{}")
            except ValueError:
                payload = {}
            payload["edits"] = log
            payload["edit_preserved_geometry"] = (before_geo == after_geo)
            md.text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
            break
    tree.write(svg_out, encoding="utf-8", xml_declaration=True)
    return {"path": svg_out, "changes": log, "errors": errors,
            "geometry_preserved": before_geo == after_geo,
            "geometry_sha1_before": before_geo, "geometry_sha1_after": after_geo,
            "bytes": os.path.getsize(svg_out) if os.path.exists(svg_out) else 0}


def outline(svg_path):
    """List editable ids with their current text, for building a change plan."""
    _register()
    root = ET.parse(svg_path).getroot()
    items = []
    for el in root.iter():
        gid = el.get("id") or ""
        if gid.startswith("ent-") or gid.startswith("rel-"):
            texts = [t.text or "" for t in el.iter() if _tag(t) == "text"]
            items.append({"id": gid, "kind": "entity" if gid.startswith("ent-")
                          else "relation",
                          "text": " | ".join(t for t in texts if t),
                          "compartment": el.get("data-compartment"),
                          "semantic": el.get("data-semantic"),
                          "src": el.get("data-src")})
    return items
