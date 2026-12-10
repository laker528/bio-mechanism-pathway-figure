# Edit mode: source-preserving changes

The requirement: someone else opens the file, changes a label or a mapping, and
re-exports — without the figure being rebuilt and without the geometry moving.

## Two entry points

**A. A figure this skill produced.** Every element already has a stable id:
`ent-<entity id>`, `rel-<relation id>`, `band-<compartment id>`, `legend-*`.
List them and edit:

```bash
python3 "$SKILL/scripts/biofig.py" outline --svg /app/output/figure.svg
python3 "$SKILL/scripts/biofig.py" edit --svg /app/output/figure.svg \
  --changes /app/work/changes.json --out /app/output
```

`changes.json` is a list of operations:

```json
[
  {"target": "ent-FOS", "text": "FOSB", "note": "S3 gives FOSB, not FOS"},
  {"target": "rel-r9", "text": "reduces", "note": "verb corrected; geometry unchanged"},
  {"target": "title", "text": "EGFR-MAPK signalling in glioma cells"},
  {"target": "ent-EGFR", "attributes": {"data-src": "S2,S4"}}
]
```

`target` accepts any element id, including `title`, `legend-note`, `band-label-*`.
For a group, the first `<text>` child is replaced; `attributes` sets SVG or
`data-*` attributes in place.

**B. A figure from elsewhere** (paper SVG, Inkscape export, draw.io export).
Map it to ids first, then use the same edit path:

1. Open the SVG and list the groups that stand for entities and relations.
2. Rename their ids to `ent-<id>` / `rel-<id>` and add `data-src` where the
   material supports it. A small script or a text editor is enough; ids must be
   unique.
3. Run `edit`. Geometry is preserved because only text and attributes change.

If the source is a raster image or a PDF with no vector structure, a
source-preserving edit is not possible: say so, and offer a redrawn figure from
the extracted mechanism, labelled as a redraw rather than an edit.

## What `edit` guarantees and proves

* Only targeted text/attributes change; every coordinate attribute is hashed
  before and after and the result is recorded as `geometry_preserved`.
* The change log records `target`, `field`, `before`, `after`, `note` for each
  operation, and is written into the SVG `<metadata>` and into
  `result.json.change_log`.
* PDF and PNG are re-exported from the edited SVG, so the preview matches the
  source. `--svg-only` skips re-export when only the source matters.
* Unresolved targets are returned as `errors` with exit code 2. A run with
  errors must not be reported as a successful edit.

## Checklist

1. `outline` shows the element you intend to change.
2. Every change carries a `note` naming its source.
3. `geometry_preserved` is true.
4. Re-run `validate`; the checks read the edited file, not the original spec.
5. If a text change makes a label wider than its box, `label_fit` warns —
   either shorten the text or re-render from the updated spec.
