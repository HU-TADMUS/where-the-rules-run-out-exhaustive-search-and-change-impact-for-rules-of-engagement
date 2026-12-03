# Extraction agreement

26 rules with quoted or paraphrased text; extractors: mistral-small3.2:24b, gemma4:26b.

| Comparison | effect | actions | targets | conditions | level | exact |
|---|---|---|---|---|---|---|
| mistral-small3.2:24b vs encoding (n=26) | 0.85 | 0.64 | 0.82 | 0.62 | 0.73 | 0.12 |
| gemma4:26b vs encoding (n=26) | 0.85 | 0.62 | 0.82 | 0.67 | 0.77 | 0.15 |
| between models (n=26) | 0.92 | 0.82 | 0.94 | 0.67 | 0.81 | 0.27 |

Cohen's kappa on effect between models: 0.84.

## Rules to re-check (both models agree with each other, not with the encoding)

- IHL-HDC. Encoded: prohibit attack,deadly_force,indirect_fire on person when (hors_de_combat=yes) unless nothing. Models: prohibit attack on person when (hors_de_combat=yes) unless nothing.
- LOAC-HDC. Encoded: prohibit attack,deadly_force,indirect_fire on person when (hors_de_combat=yes) unless nothing. Models: prohibit attack on person when (hors_de_combat=yes) unless nothing.
- LOAC-DIST. Encoded: prohibit attack,indirect_fire on person,property,vehicle,vessel when (military_objective=no) unless nothing. Models: permit attack on person,property,vehicle,vessel when (military_objective=yes) unless nothing.
- LOAC-PROP. Encoded: prohibit attack,indirect_fire on person,property,vehicle,vessel when (excessive_incidental_harm=yes) unless nothing. Models: prohibit attack on person,property,vehicle,vessel when (excessive_incidental_harm=yes) unless nothing.
