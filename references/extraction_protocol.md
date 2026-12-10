# Extraction protocol: material to mechanism spec

The figure is only as good as the edge list behind it. This protocol is the one
to follow when reading a case; the scripts cannot check whether a claim is true,
only whether the picture matches the claim.

## 1. Statement ledger

Read the material once and write a ledger before touching the spec, one line per
assertion:

```
S1 | EGF "binds" EGFR | extracellular -> membrane | direct | Fig.3a
S2 | EGFR "recruits" GRB2 after autophosphorylation | membrane -> cytosol | direct | Fig.3b
S3 | ERK "induces" FOS transcription | cytosol -> nucleus | indirect | p.6 "ERK-dependent FOS induction"
```

Each row becomes one entity pair or one relation. Sentences that name two
molecules without a verb ("EGFR and GRB2 were co-immunoprecipitated") support
*binding*, not activation. Sentences with a verb but no direction ("EGFR
regulates FOS") become `unknown` unless another sentence fixes the order.

## 2. Entity decisions

| Question | Rule | Spec consequence |
|---|---|---|
| Gene or protein? | A gene symbol names the locus/transcript; a protein name names the product. Uppercase human, title case mouse is a convention, not a guarantee. | Separate `kind` values; gene labels italic; ids `gene:FOS` / `protein:FOS` when both appear. |
| Complex or separate subunits? | A complex is a functional unit only when the material treats it as one (e.g. "the APC/C ubiquitinates"). | One `kind: complex` entity, or several entities linked by `binding`. |
| Family or member? | "ERK1/2" is a family; "ERK2" is a member. | Family entity (`kind: family`) unless the claim is member-specific. |
| Cell type or molecule? | Cell types are actors in multicellular panels. | `kind: cell_type`, own compartment or band. |
| Same symbol, different species? | Prefix or note the species when the material spans organisms. | `species` field; never merge orthologs into one node silently. |
| Synonym? | Normalise to the current symbol, keep the alias. | `label` current symbol, `synonyms` list, note the source form. |

## 3. Relation decisions

1. Take the verb from the sentence; look it up in `relation_lexicon.tsv`.
2. If the verb maps to a semantic, use it. Record `confidence`:
   `direct` for an assay in the material, `indirect` for an inference the
   material draws, `low` when the material hedges ("may", "is proposed to").
3. If the sentence states an amount change rather than activity
   ("FOS mRNA increased 3-fold"), that is activation of transcription *and* a
   data value; put the value in `data` and the mapping in `encodings`, not in
   the arrow width.
4. Loops: draw the forward direction normally and mark the return edge
   `"feedback": true`. The layout then routes it through an outside return lane,
   so it cannot be mistaken for a forward step.
5. Parallel branches: give each branch its own target; do not chain siblings.

## 4. Compartments and topology

Declare bands in the order the figure reads, top to bottom. Only distinguish
levels the material uses: an in vitro reconstitution has no nucleus.

Checks the layout enforces:

* a `receptor_tm` entity must sit in a `membrane` band and is drawn straddling
  it (bilayer motif, transmembrane helices);
* a gene in a `nucleus` band is drawn there, not in the cytosol;
* forward relations run left to right by pathway depth (longest path from the
  sources), so an arrow pointing left is either declared feedback or flagged;
* an edge spanning more than one column is routed around the node row, never
  through it.

## 5. What must be recorded as unknown

* a relation whose direction the material does not fix;
* a relation whose sign is not stated (`regulates`, `affects`);
* an entity whose identity is ambiguous (two genes with one symbol);
* a stated value with no dataset behind it.

Each gets an `unknowns[]` entry: `{"statement", "why", "handling"}`. The
handling is what the figure does — dotted `?` edge, entity omitted, or value
left out — and a reviewer must be able to redo that decision.

## 6. Data encodings

Only map numbers that exist in the material, with a locator:

```json
"encodings": [
  {"channel": "fill", "field": "log2FC_direction", "source": "S4",
   "values": {"up": "#c0392b", "down": "#2e6da4", "ns": "#c9ced4"}}
],
"entities": [{"id": "FOS", "data": {"log2FC_direction": "up"}}]
```

Colour never encodes relation type; relation type is geometry (head shape, dash,
badge), so the figure survives greyscale printing and colour-blind readers. The
validator cross-checks that every declared mapping value is used and that every
encoded entity is actually filled.
