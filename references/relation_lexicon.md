# Relation lexicon: verb → semantics → arrow geometry

Look up the verb the material actually uses; the `semantic` column decides the
drawn geometry, and geometry (not colour) carries the meaning. A verb that is
not listed here, and whose sign and direction cannot be read from the sentence,
becomes `unknown` (dotted shaft, open head, `?`) — never a default activation.

| verb | semantic | arrow geometry | moiety badge | note |
|---|---|---|---|---|
| activates | activation | solid shaft, filled arrowhead | | canonical positive regulation |
| promotes | activation | solid shaft, filled arrowhead | | |
| induces | activation | solid shaft, filled arrowhead | | transcriptional induction counts as activation |
| enhances | activation | solid shaft, filled arrowhead | | |
| upregulates | activation | solid shaft, filled arrowhead | | state the level measured (mRNA/protein) in the spec note |
| stimulates | activation | solid shaft, filled arrowhead | | |
| recruits | activation | solid shaft, filled arrowhead | | recruitment to a complex or to chromatin |
| drives | activation | solid shaft, filled arrowhead | | |
| maintains | activation | solid shaft, filled arrowhead | | positive maintenance, not a switch |
| inhibits | inhibition | solid shaft, flat T-bar | | T-bar touches the target, no arrowhead |
| suppresses | inhibition | solid shaft, flat T-bar | | |
| represses | inhibition | solid shaft, flat T-bar | | |
| blocks | inhibition | solid shaft, flat T-bar | | |
| attenuates | inhibition | solid shaft, flat T-bar | | |
| reduces | inhibition | solid shaft, flat T-bar | | only when the material states a reduction of the target's activity or amount |
| downregulates | inhibition | solid shaft, flat T-bar | | |
| degrades | inhibition | solid shaft, flat T-bar | | consider 'ubiquitinates' + 'degrades' as two edges when both are stated |
| binds | binding | plain line, no head at either end | | physical association without stated direction |
| interacts | interacts with | plain line, no head at either end | | |
| associates | associates with | plain line, no head at either end | | |
| forms complex with | forms a complex with | plain line, no head at either end | | prefer a complex entity when the complex is a functional unit |
| dimerizes with | dimerizes with | plain line, no head at either end | | |
| phosphorylates | modification | dashed shaft, filled head | P | stamp the residue (e.g. Y1068) in the edge note when stated |
| dephosphorylates | modification | dashed shaft, filled head | P | |
| ubiquitinates | modification | dashed shaft, filled head | Ub | state the linkage (K48/K63) in the note when stated |
| deubiquitinates | modification | dashed shaft, filled head | Ub | |
| acetylates | modification | dashed shaft, filled head | Ac | |
| deacetylates | modification | dashed shaft, filled head | Ac | |
| methylates | modification | dashed shaft, filled head | Me | |
| sumoylates | modification | dashed shaft, filled head | SUMO | |
| glycosylates | modification | dashed shaft, filled head | Gly | |
| cleaves | modification | dashed shaft, filled head | cut | proteolytic processing |
| transports | transport | dashed shaft, open chevron | | draw from the source compartment into the target compartment |
| translocates | transport | dashed shaft, open chevron | | |
| imports | transport | dashed shaft, open chevron | | |
| exports | transport | dashed shaft, open chevron | | |
| secretes | transport | dashed shaft, open chevron | | |
| releases | transport | dashed shaft, open chevron | | |
| traffics | transport | dashed shaft, open chevron | | |
| endocytoses | transport | dashed shaft, open chevron | | |
| converts | conversion | solid shaft, filled head | | enzyme named in 'enzyme' on the edge |
| catalyzes | conversion | solid shaft, filled head | | |
| produces | conversion | solid shaft, filled head | | |
| generates | conversion | solid shaft, filled head | | |
| regulates | unknown | dotted shaft, open head | ? | direction and sign not stated: ask for it or keep 'unknown' |
| modulates | unknown | dotted shaft, open head | ? | |
| affects | unknown | dotted shaft, open head | ? | |
| controls | unknown | dotted shaft, open head | ? | |
| influences | unknown | dotted shaft, open head | ? | |
| is associated with | unknown | dotted shaft, open head | ? | association in a cohort is not a mechanism |
| correlates with | unknown | dotted shaft, open head | ? | |
| links | unknown | dotted shaft, open head | ? | |

## Applying the table

1. Match the verb as written; for an inflected form use its base form from the
   table ("phosphorylated" → `phosphorylates`, "induced" → `induces`).
2. A sign-carrying verb outranks a generic one: "inhibits the induction of …"
   is inhibition, not activation, and "regulates" records `unknown` only when no
   other clause fixes the sign.
3. Modification rows name the enzyme's action, so the enzyme is the source and
   the modified entity the target; put the residue or linkage in the edge note
   when the material states it.
4. A verb outside the table whose semantic is nonetheless unambiguous from the
   sentence may be drawn by setting `semantic` on the edge explicitly; keep the
   original verb in `verb` and say why in the edge note.
5. Anything still ambiguous goes to `unknowns[]` with a reason and the handling,
   never to a guessed arrow.
