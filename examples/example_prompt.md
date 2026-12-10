# Minimal example (illustrative, not a case result)

Input: `example_case.json` — synthetic three-paragraph material, written for this
documentation. Output: `figure.svg`, `figure.pdf`, `figure.png`, rendered from
`example_spec.json`.

```bash
SKILL=<path to this skill directory>
python3 "$SKILL/scripts/biofig.py" ingest   --case "$SKILL/examples/example_case.json" --out /tmp/ex
python3 "$SKILL/scripts/biofig.py" render   --spec "$SKILL/examples/example_spec.json" --out /tmp/ex
python3 "$SKILL/scripts/biofig.py" validate --spec "$SKILL/examples/example_spec.json" --out /tmp/ex
python3 "$SKILL/scripts/biofig.py" edit     --svg /tmp/ex/figure.svg \
    --changes "$SKILL/examples/example_changes.json" --out /tmp/ex
```

## How the material became the spec

| material sentence | spec entry |
|---|---|
| "EGF binds EGFR at the cell surface" | `r1 EGF -binds-> EGFR`, EGF in `extracellular`, EGFR `receptor_tm` in `membrane` |
| "ligand-bound EGFR recruits GRB2 and SOS1" | `r2 EGFR -recruits-> GRB2`, `r3 GRB2 -recruits-> SOS1` |
| "activates RAS and then ERK1/2" | `r4 SOS1 -activates-> RAS`, `r5 RAS -activates-> ERK1/2` |
| "ERK1/2 induces FOS and DUSP6" | `r6 ERK -activates-> FOS`, `r7 ERK -upregulates-> DUSP6` |
| "DUSP6 dephosphorylates ERK1/2 as a negative feedback loop" | `r8 DUSP6 -dephosphorylates-> ERK`, `feedback: true` |
| "SPRY2 inhibits RAS" | `r9 SPRY2 -inhibits-> RAS` (bypass lane: spans three columns) |
| "EGFR autophosphorylation" (implied by "ligand-bound") | `r10 EGFR -phosphorylates-> EGFR`, drawn as a self-loop |

`FOS` and `DUSP6` are genes (`italic`, square box) because the claim is about
transcription; the kinases are proteins (upright, rounded box).

## What the example is not

It is not a case result, not a benchmark score and not evidence about any real
dataset. The title of the rendered figure says `EXAMPLE` for the same reason:
an illustrative artefact must not be mistaken for a measured one.
