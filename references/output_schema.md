# Spec schema (spec.json)

`spec_version` 1.0. Unknown keys are ignored; missing keys fall back to the
defaults below. `biofig.py plan` reports structural problems before anything is
drawn.

## Top level

| key | type | default | meaning |
|---|---|---|---|
| `case_id` | string | from `case.json` | ties the figure to the case |
| `title` / `subtitle` | string | "Mechanism figure" / "" | drawn above the panel |
| `figure` | object | see below | canvas and export settings |
| `compartments` | list | single `cell` band | drawn in `order` |
| `entities` | list | [] | nodes |
| `relations` | list | [] | typed edges |
| `sources` | object | {} | `id -> {kind, ref, locator}` |
| `encodings` | list | [] | data-to-visual mappings |
| `unknowns` | list | [] | `{statement, why, handling}` |
| `assumptions` | list | [] | decisions the figure had to make |
| `output_contract` | object | from `case.json` | echoed into `result.json` |
| `limits` | list | [] | free-text limits copied into `result.json` |

## `figure`

| key | default | note |
|---|---|---|
| `width_px`, `height_px` | 1240, 860 | minimum canvas; grows if needed |
| `dpi_export` | 300 | PNG raster resolution |
| `font_family` | `DejaVu Sans` | emitted with a fallback stack |
| `print_width_mm` | 0.198 x `width_px` | physical PDF page width |

## `compartments[]`

`id` (string, unique), `label` (drawn text), `kind` one of `extracellular`,
`membrane`, `cytosol`, `organelle`, `nucleus`, `lumen`, `cell`, `other`,
`order` (integer, top to bottom). A `membrane` band is drawn with a bilayer
motif and hosts `receptor_tm` entities.

## `entities[]`

| key | required | values |
|---|---|---|
| `id` | yes | unique; used in element ids (`ent-<id>`) |
| `label` | yes | drawn text |
| `kind` | yes | `protein`, `gene`, `complex`, `family`, `cell_type`, `metabolite`, `process` |
| `compartment` | recommended | a declared compartment id |
| `shape` | no | `receptor_tm` for a transmembrane receptor |
| `evidence` | yes | list of source ids |
| `data` | no | `{field: value}` for encodings |
| `species`, `synonyms`, `gene_symbol`, `note` | no | normalisation metadata |
| `italic` | no | overrides the gene/protein default |

## `relations[]`

| key | required | values |
|---|---|---|
| `id` | yes | unique; element id `rel-<id>` |
| `source`, `target` | yes | entity ids (synonyms resolve) |
| `verb` | yes | free text, mapped through the lexicon |
| `semantic` | no | forces one of the seven semantics |
| `confidence` | no | `direct`, `indirect`, `low`, `unspecified` |
| `feedback` | no | true for a return loop |
| `evidence` | yes | list of source ids |
| `enzyme`, `badge`, `note`, `width` | no | edge annotation / stroke width |

Seven semantics and their geometry: `activation` (solid, filled head),
`inhibition` (solid, T-bar), `binding` (plain line, no head), `modification`
(dashed, filled head, moiety badge), `transport` (dashed, open chevron),
`conversion` (solid, filled head, enzyme), `unknown` (dotted, open head, `?`).

## `encodings[]`

`channel` (`fill`), `field`, `values` (`{value: colour}`), `source`. Any entity
whose `data[field]` is a mapped value is filled with that colour, and the legend
entry is generated from the same table.

## result.json

Written by `biofig.py all|result`. Keys: `case_id`, `task`, `status`, `figure`,
`entities`, `relations` (with `arrow_encoding`), `legend`, `provenance`
(per-element and per-relation sources), `uncertainty`, `artifacts`, `checks`,
`limits`, `change_log`, `output_contract_echo`. Contract fields that the skill
cannot fill are `null` and listed in `limits`, never invented.
