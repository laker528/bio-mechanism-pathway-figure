# Style specification

Fixed so that repeated runs and different cases look like one series, and so a
reader can decode the figure without guessing.

## Canvas and type

* White background, no border around the page.
* Body label 13 px in the display unit; edge labels 8.6 px; band labels 10.5 px
  bold; title 15.5 px bold; source tags 7.5 px.
* Font stack `DejaVu Sans, Liberation Sans, Arial, Helvetica, sans-serif`. Text
  is emitted as `<text>`, never as outlines; the SVG stays retypeable.
* Print width defaults to 0.198 mm per px, which puts body text near 7.3 pt —
  journal body size — instead of producing an oversized page.

## Compartments

| kind | tint | treatment |
|---|---|---|
| extracellular | `#f7fbff` | plain band |
| membrane | `#f2ece0` | bilayer motif: two rules + lipid-head dots; receptors straddle it |
| cytosol | `#f6f9f2` | plain band |
| organelle | `#fdf6ef` | plain band |
| nucleus | `#f4f1fa` | plain band |

The membrane band is 58 px tall; a `receptor_tm` entity is at least 84 px tall
and is centred on the band, so it physically crosses the bilayer.

## Entity shapes

| kind | shape | label |
|---|---|---|
| protein | rounded rect (`rx` 9), fill `#dce9f7` | upright |
| gene | square rect (`rx` 0), fill `#e6f3e1` | italic |
| complex | cut corners, fill `#e8e6f8` | upright |
| family | cut corners, dashed outline, fill `#fdeedb` | upright |
| cell type | stadium (`rx` = half height), fill `#f1f3f5` | upright |
| metabolite | octagon, fill `#fde8e8` | upright |
| process | dashed rounded rect, no fill | upright |

Shape is redundant with the label style on purpose: a reader who loses colour or
resolution still separates a gene from its protein.

## Relation geometry

| semantic | shaft | end | extra |
|---|---|---|---|
| activation | solid 1.8 px | filled triangle 11 px | |
| inhibition | solid 1.8 px | flat T-bar 14 px, 2.3 px thick | touches the target, no triangle |
| binding | solid 1.8 px | none | deliberately headless |
| modification | dashed 5/3 | filled triangle | moiety badge (P, Ub, Ac, Me, SUMO) |
| transport | dashed 6/4 | open chevron | crosses compartment boundaries |
| conversion | solid | filled triangle | enzyme label on the edge |
| unknown | dotted 1.5/3 | open chevron | `?` badge |

Arrowheads are drawn as explicit paths, not SVG markers. Markers are silently
dropped by some SVG-to-PDF converters, which would turn every inhibition into an
activation in the PDF.

## Routing

* Columns encode pathway depth (longest path from sources); rows encode
  compartment.
* Forward same-band edges leave the right edge and enter the left edge through a
  mid-gap vertical.
* A forward edge spanning more than one column detours through a lane at the top
  (or bottom) of the band, so it never runs through an intervening box.
* Cross-band edges drop to the target's row and enter its left edge; a fan of
  edges from one entity gets parallel lanes 9 px apart.
* Feedback edges use a return lane outside the node columns and are labelled on
  the horizontal part of that lane.
* Edge labels are packed against node boxes and each other; a label that cannot
  be placed is reported by `label_placement`.

## Legend

Generated from the figure, never hand-written: one row per relation type used
(with the verbs that instantiated it), one row per entity kind used, one row per
data encoding value, one row per compartment. The legend therefore cannot drift
from the picture; `legend_covers_relations` fails the build if a relation type
has no entry.

## Provenance on the canvas

Each entity and each relation carries its source ids: a small tag at the node's
upper-right (`S1`), and `data-src` on the element group. The full table lives in
`result.json.provenance`.
