---
name: bio-mechanism-pathway-figure
description: Build a publication-ready biological mechanism or pathway figure from source material (case text, paper excerpts, notes, PDF), or make a source-preserving edit to an existing figure SVG. Use when a task asks for a mechanism diagram, signalling pathway schematic, entity-relation graph of a biological process, figure redraw/relabel, or an editable figure plus PDF/PNG exports with per-element provenance. Produces a layered editable SVG, vector PDF, PNG preview, result.json and a check report; refuses to invent direction, entity type or evidence that the material does not state.
---

# Biological mechanism and pathway figures

A mechanism figure is a set of claims, not decoration. This skill turns material
into a **mechanism specification** (entities, typed relations, compartments,
provenance), lays it out under anatomical and topological constraints, and
renders one editable source into SVG + PDF + PNG from a single primitive list.
Every arrow type, compartment and legend entry is generated from the same data,
so the picture cannot contradict its legend.

Output contract per case: `figure.svg` (editable), `figure.pdf`, `figure.png`
(from the export ladder; `result.json` and the manifest name the backend, and a
missing rasterizer is recorded as a limit), `result.json`, `figure_checks.json`,
`figure_manifest.json`, plus `spec.json` (the machine-readable edge list behind
the picture).

## 0. Locate the skill and the inputs

```bash
SKILL=/skills/weekly-skill          # installed path; adjust if the skill sits elsewhere
ls "$SKILL/scripts/biofig.py" || SKILL="$(dirname "$(find / -name biofig.py -path '*scripts*' 2>/dev/null | head -1)")/.."
mkdir -p /app/work /app/output
```

Read the actual inputs before anything else: `/input/case.json` and the case
`task.md`. Do not infer material from the case id or from a figure label.

## 1. Inspect the case instead of guessing its schema

```bash
python3 "$SKILL/scripts/biofig.py" ingest --case /input/case.json --out /app/work
```

`ingest` reports top-level keys, `output_contract`, long text fields and any
files bundled beside the case. Use `output_contract` to name your outputs
exactly as the case asks. If the material is a PDF, extract text with the
runtime's `pdftotext`/`pymupdf` first; read figures as images, not as text.

## 2. Extract the mechanism

Work from statements, not from nouns. For each sentence that asserts something,
record one relation; for each participant, one entity. Follow
`references/extraction_protocol.md` (this is the part that decides correctness):

* **Entity kind** — gene, protein, complex, family, cell type, metabolite,
  process. A gene and its protein are two entities; the gene label is italic,
  the protein upright, so a reader cannot merge them.
* **Verb to semantics** — map the material's own verb through
  `references/relation_lexicon.md`. `promotes/induces/recruits` -> activation,
  `inhibits/suppresses/blocks` -> inhibition (T-bar), `binds/associates` ->
  binding (no head), `phosphorylates/ubiquitinates` -> modification (dashed +
  moiety badge), `transports/translocates` -> transport, `converts/catalyzes` ->
  conversion. A word that is not in the lexicon and not decidable from the
  sentence becomes `unknown` (dotted, `?`) — never a default activation.
* **Compartments** — declare only the levels the material distinguishes
  (extracellular, plasma membrane, cytosol, organelle, nucleus). A receptor
  that spans the membrane needs `"shape": "receptor_tm"` and
  `"compartment": "<membrane band id>"`.
* **Direction** — upstream entity first. If the material states association
  without direction, do not invent an order: set `"feedback": true` only for a
  real loop, otherwise use an `unknown` semantic and record the gap in
  `unknowns[]`.
* **Provenance** — every entity and relation carries `evidence: ["S1"]` and
  `sources` maps `S1` to `{kind, ref, locator}` (paper section, figure panel,
  line number, dataset row).

## 3. Write the spec

```bash
python3 "$SKILL/scripts/biofig.py" init-spec --case /input/case.json --out /app/work/spec.json
```

Then fill it. Minimum shape (full schema: `references/output_schema.md`):

```json
{
  "case_id": "<from case.json>",
  "title": "<figure title>",
  "compartments": [
    {"id": "extracellular", "label": "Extracellular space", "kind": "extracellular", "order": 0},
    {"id": "membrane", "label": "Plasma membrane", "kind": "membrane", "order": 1},
    {"id": "cytosol", "label": "Cytosol", "kind": "cytosol", "order": 2},
    {"id": "nucleus", "label": "Nucleus", "kind": "nucleus", "order": 3}
  ],
  "entities": [
    {"id": "EGFR", "label": "EGFR", "kind": "protein", "compartment": "membrane",
     "shape": "receptor_tm", "evidence": ["S2"]},
    {"id": "FOS", "label": "FOS", "kind": "gene", "compartment": "nucleus", "evidence": ["S3"]}
  ],
  "relations": [
    {"id": "r1", "source": "EGFR", "target": "FOS", "verb": "activates",
     "confidence": "indirect", "evidence": ["S3"]}
  ],
  "sources": {"S2": {"kind": "paper", "ref": "Fig. 3b", "locator": "p.4"}},
  "unknowns": []
}
```

Write the spec before drawing. It is the deliverable a reviewer can check line
by line, and it regenerates every export.

## 4. Dry-run the layout

```bash
python3 "$SKILL/scripts/biofig.py" plan --spec /app/work/spec.json
```

The summary lists entities, relations per semantic, column count, canvas size,
`unknown_relations`, `feedback_relations` and `issues`. Fix errors now: a
receptor outside the membrane band, an entity in an undeclared compartment, a
relation whose endpoints do not exist. Exit code 2 means an error-level issue.

## 5. Render and validate

```bash
python3 "$SKILL/scripts/biofig.py" all \
  --case /input/case.json --spec /app/work/spec.json --out /app/output
```

`all` writes the SVG, PDF, PNG, `figure_manifest.json`, `figure_checks.json` and
`result.json` in one pass. The PDF/PNG come from a backend ladder
(cairosvg -> inkscape -> rsvg-convert -> pymupdf, then the built-in PDF writer);
the manifest records which backend ran, and `png: null` with a limit entry when
no rasterizer exists. Re-run `validate` after any spec change:

```bash
python3 "$SKILL/scripts/biofig.py" validate --spec /app/work/spec.json --out /app/output --verbose
```

Treat every `fail` as a defect to fix, not a warning to hide: missing
arrowheads, dash patterns that disagree with the declared semantics, a legend
entry with no matching relation, edges that cross an entity they do not
connect, labels sitting on top of boxes, relations without a source.

## 6. Source-preserving edit (when the case supplies an existing figure)

```bash
python3 "$SKILL/scripts/biofig.py" outline --svg /app/output/figure.svg   # editable ids + current text
cat > /app/work/changes.json <<'EOF'
[{"target": "ent-FOS", "text": "FOSB", "note": "corrected symbol per S3"},
 {"target": "rel-r9", "text": "reduces"}]
EOF
python3 "$SKILL/scripts/biofig.py" edit --svg /app/output/figure.svg \
  --changes /app/work/changes.json --out /app/output
```

`edit` changes only the targeted text/attributes, re-exports PDF and PNG, and
proves the geometry is untouched (coordinate hash before/after). If it reports
`geometry_preserved: false` or unresolved targets, do not claim a
source-preserving edit. See `references/edit_mode.md` for editing a figure that
was not produced by this skill (map its elements to ids first).

## 7. Finish honestly

`result.json` carries `case_id`, every `output_contract` field (echoed, with any
unfillable field set to null and listed under `limits`), the entity list, the
edge list with semantics and encodings, provenance, uncertainty, artifact
paths, the check summary and the change log.

Before you stop, confirm: each relation has a source id; `unknowns[]` explains
every dotted edge; the legend shows every relation type used; PDF page size and
PNG pixel size are recorded; `status` is `success`, `partial`, `stuck` or
`failed` and matches what actually exists. A `partial` result that names its
missing piece is worth more than a complete-looking figure with invented
content.

## Failure handling

| Situation | Action |
|---|---|
| `case.json` missing or unreadable | Say so; render nothing; `status: failed` with the reason in `limits`. |
| Material gives no direction | `unknown` semantic + `unknowns[]` entry; do not default to activation. |
| Same symbol used for gene and protein | Two entities, italic vs upright, distinct ids (`gene:FOS`, `protein:FOS`). |
| Verb absent from the lexicon | Normalise with `references/relation_lexicon.md`; if still ambiguous, `unknown`. |
| No rasterizer in the runtime (no cairosvg, inkscape, rsvg-convert, pymupdf) | The built-in writer still produces the vector PDF with live text. No PNG is written: `result.json` records `png: null`, `limits` says so, and the SVG/PDF stand as the deliverables. |
| Canvas too dense (>34 entities) | Split into panels or enlarge `figure.width_px`/`height_px`; `figure_density` warns. |
| Non-Latin labels | SVG keeps them; the built-in PDF writer transliterates. Prefer cairosvg/pymupdf when present and state the backend. |
| Export produces no text layer | `pdf_live_text` warns; keep the SVG as the editable source of record. |

## Limits

This skill draws what the material states. It does not compute statistics,
choose between competing literature claims, or decide whether a mechanism is
true. Layout is deterministic for a given spec; visual polish is bounded by the
canvas size, so very large networks need to be split. See `README.md` for the
method and the reproducibility notes.
