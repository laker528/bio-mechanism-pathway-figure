# bio-mechanism-pathway-figure

A skill for turning biological mechanism material into a figure that can be
checked: entities and typed relations first, then a constrained layout, then one
editable SVG as the source of every export.

A mechanism figure is a claim set. Each arrow asserts a type (activation,
inhibition, binding, modification, transport, conversion) and a direction; each
box asserts an entity kind (gene, protein, complex, family, cell type) and a
compartment. This skill makes those assertions explicit in `spec.json`, draws
them, and validates that the drawn file still says what the spec says.

## What it produces

| artefact | content |
|---|---|
| `figure.svg` | layered, id-addressable, live `<text>`; edit one label and re-export |
| `figure.pdf` | vector, page size in mm, real text layer |
| `figure.png` | raster preview at `dpi_export` (default 300) |
| `spec.json` | the mechanism itself: entities, typed edges, sources, unknowns |
| `result.json` | case id, contract fields, edge list, provenance, uncertainty, checks, limits |
| `figure_checks.json` | 27 checks over spec, file and exports |
| `figure_manifest.json` | geometry hash, backends used, page and pixel sizes |

## Install

Python 3.8+ standard library only for the SVG and the built-in PDF writer. A PNG
preview needs one rasterizer; without one the run reports `png: null` instead of
writing a file.

```bash
pip install cairosvg pymupdf      # or install inkscape / rsvg-convert
```

Place the directory where the harness expects it (`/skills/weekly-skill`) or run
it in place:

```bash
python3 scripts/biofig.py --version
python3 scripts/biofig.py selfcheck --out /tmp/biofig-check
```

`selfcheck` builds a synthetic, clearly-marked `EXAMPLE` figure, runs every
check, performs an edit and verifies the geometry hash is unchanged.

## Typical run

```bash
python3 scripts/biofig.py ingest    --case /input/case.json --out /app/work
python3 scripts/biofig.py init-spec --case /input/case.json --out /app/work/spec.json
# ... edit spec.json: entities, relations, sources, unknowns ...
python3 scripts/biofig.py plan      --spec /app/work/spec.json
python3 scripts/biofig.py all       --case /input/case.json --spec /app/work/spec.json --out /app/output
python3 scripts/biofig.py validate  --spec /app/work/spec.json --out /app/output --verbose
```

## Method

1. **Extract** — statement ledger, then spec. Verb to semantics through a
   controlled lexicon; direction only when the material fixes it. Gene and
   protein stay separate entities.
2. **Lay out** — compartments stack in declared order; columns encode pathway
   depth; receptors straddle the membrane band; long edges detour around the
   node row; feedback uses a return lane outside the columns; labels are packed
   against node boxes.
3. **Render once, export twice** — the layout produces one primitive list, which
   is serialised to SVG and to PDF. Arrowheads are explicit paths, because
   SVG `<marker>` heads are dropped by some converters, which would silently
   turn inhibitions into activations.
4. **Validate the file** — the checks read the rendered SVG/PDF/PNG and compare
   them with the spec: arrowhead per semantic, dash pattern, legend coverage,
   edges through bystander boxes, label overlaps, page size, live text.
5. **Report** — `result.json` carries the edge list, per-element provenance,
   uncertainty, contract echo and any limits. Unfillable contract fields are
   `null` and named in `limits`.

## Determinism and repetition

Same spec, same bytes: no randomness, no timestamps in the artwork, ordering by
declaration. Three runs of one case produce identical geometry hashes, which is
what makes "structure consistent across repetitions" checkable rather than
asserted.

## Limits

* It draws what the material states; it cannot decide whether a claim is true.
* Very large networks (>34 entities) read poorly at one canvas; split them.
* Free-text verbs outside the lexicon fall back to an explicit `unknown` edge
  rather than a guessed direction.
* A raster-only source cannot be edited in a source-preserving way; the skill
  says so instead of pretending.
* The built-in PDF writer uses base-14 fonts; non-Latin labels are best exported
  through cairosvg or pymupdf when available.

## Files

```
SKILL.md                 workflow the agent follows
scripts/biofig.py        CLI: ingest, init-spec, plan, render, validate, result, all, edit, outline, selfcheck
scripts/mechlib/         model, lexicon, layout, draw, svgout, pdfout, export, validate, edit, result
references/              extraction protocol, relation lexicon, schema, style, edit mode, naming, troubleshooting
examples/                one synthetic input, its spec and its rendered SVG (all marked EXAMPLE)
```
