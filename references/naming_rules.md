# Naming and identity rules

Most wrong mechanism figures are wrong at the level of naming: a gene merged
with its protein, two synonyms drawn as two nodes, a family drawn as one member.

## Gene versus protein

| aspect | gene | protein |
|---|---|---|
| label style | italic (`FOS`) | upright (`FOS`) |
| box shape | square corners | rounded corners |
| id convention | `gene:FOS` when both appear | `protein:FOS` when both appear |
| what an arrow means | transcription, chromatin binding | activity, complex formation, modification |

A statement about mRNA is a statement about the gene's output, not about the
protein's activity. "FOS mRNA increased" is transcription activation into the
gene node; "FOS protein was stabilized" is a protein-level claim.

## Species and orthologs

Human symbols are uppercase, mouse symbols title case, but the material decides.
When a figure mixes species, record `species` per entity and state the
convention in `subtitle`; never merge orthologs into one node without saying so.

## Synonyms and legacy symbols

Keep the material's spelling in `label`, the current symbol in `gene_symbol`, and
the older form in `synonyms`. Relations may reference any of them; the loader
resolves synonyms to one entity, which is what prevents the same molecule being
drawn twice.

## Families, members and complexes

* `ERK1/2` is a family: one entity, `kind: family`, dashed outline.
* `ERK2` is a member: its own entity when the claim is member-specific.
* A complex that acts as one unit is one `kind: complex` entity; its subunits
  are separate entities only if the material makes claims about them
  individually.

## Evidence strength on the canvas

`confidence` is not decoration: `direct` (assay in the material), `indirect`
(inference the material draws), `low` (hedged: "may", "is proposed to"). Any
`low` edge must have a matching `unknowns[]` entry, because a reader is entitled
to know which arrows are the author's inference.
