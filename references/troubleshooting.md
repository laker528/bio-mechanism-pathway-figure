# Checks and troubleshooting

`validate` reads the rendered files, not the spec, so a converter that drops
something is caught. Exit code 2 means at least one `fail`.

| check | level when it triggers | what to do |
|---|---|---|
| `entity_ids_unique` | fail | duplicate ids merge two species into one node; rename |
| `entity_naming` | warn | gene and protein share a label without italics; split them |
| `entity_compartment_declared` | fail | entity names a compartment that does not exist |
| `membrane_topology` | fail | receptor does not cross the membrane band; set `shape: receptor_tm` and the membrane compartment |
| `relation_endpoints` | fail | relation points at an undeclared entity; check synonyms |
| `relation_vocabulary` | warn | verb fell outside the lexicon and was drawn as `unknown`; add the mapping or accept the `?` |
| `direction_consistency` | warn | a relation runs upstream; confirm the order or set `feedback: true` |
| `evidence_coverage` | fail / warn | a relation (fail) or an entity (warn) has no source id |
| `species_declared` | warn | gene labels span species without a stated convention |
| `uncertainty_disclosed` | warn | dotted/low-confidence edges without an `unknowns[]` entry |
| `encoding_applied` | fail / warn | a mapped value never reaches a fill (fail) or never used (warn) |
| `label_fit` | warn | label wider than its box; shorten or widen |
| `figure_density` | warn | more than 34 entities; split the panel |
| `edges_avoid_bystanders` | fail | an edge runs through an entity it does not connect — split columns or add a `process` node |
| `label_placement` | warn | labels overlap each other or a node; reduce label length or enlarge the canvas |
| `svg_present` / `svg_relations_drawn` | fail | missing source or missing relation group |
| `svg_arrow_semantics` | fail | the file's arrowhead disagrees with the declared semantic — the most serious export bug |
| `svg_dash_semantics` | fail | dash pattern disagrees with the semantic |
| `legend_covers_relations` | fail | a relation type used in the figure has no legend row |
| `svg_layers` | warn | fewer than six named layers; the source is harder to edit |
| `svg_editable_text` | warn | too few live `<text>` nodes; text may have been outlined |
| `pdf_export` | fail | no PDF, or no page box |
| `pdf_live_text` | warn | PDF text is not extractable; keep the SVG as source of record |
| `png_export` | fail | no raster preview |

## Common failures

**`spawn EPERM` / converter missing.** The backend ladder falls through to the
built-in PDF writer; if PNG also fails, install one of `cairosvg`, `inkscape`,
`rsvg-convert` or `pymupdf`. `pdf_error` in `figure_manifest.json` names what
failed.

**PDF page looks huge or tiny.** Set `figure.print_width_mm`. Default is
0.198 mm per canvas px.

**Text missing in the PDF.** The built-in writer uses base-14 fonts and
transliterates non-WinAnsi characters; prefer cairosvg or pymupdf when the
labels are not Latin.

**Everything is one column.** Layering uses relations, so an entity with no
incoming relation sits at column 0. Connect it, or give it `"column": n` to
place it explicitly.

**A branch looks like a chain.** Two relations leaving one entity must go to two
different targets; if the layout merges them, check that both relations exist in
the spec (fan-out lanes keep them apart).

**`direction_consistency` warns on a real loop.** Set `"feedback": true` on the
return edge so it is drawn on a return lane and labelled as a loop.

**The figure is cut at the bottom.** The legend height is computed from its
content; increase `figure.height_px` or split the legend by removing unused
encodings.

## Self-check

```bash
python3 "$SKILL/scripts/biofig.py" selfcheck --out /tmp/biofig-check
```

Builds a synthetic example (clearly marked `EXAMPLE`), runs every check, performs
an edit and verifies that geometry is preserved. Exit 0 means the runtime can
produce SVG, PDF and PNG here.
