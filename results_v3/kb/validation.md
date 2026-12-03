# Knowledge base validation

| Profile | LOAC layer | Measures | Requests | Scenarios | ASP mismatches | Seconds |
|---|---|---|---|---|---|---|
| sanremo_maritime | ihl_api (default) | 10 | 7 | 167 | 0 | 0.13 |
| sanremo_maritime | none | 7 | 7 | 146 | 0 | 0.02 |
| sanremo_maritime | loac_2016 | 10 | 7 | 167 | 0 | 0.03 |
| sanremo_maritime | loac_2016_literal | 10 | 7 | 167 | 0 | 0.03 |
| sanremo_maritime | loac_2023 | 10 | 7 | 167 | 0 | 0.03 |
| sanremo_maritime | ihl_api_substantial | 10 | 7 | 167 | 0 | 0.03 |
| sanremo_pso | ihl_api (default) | 12 | 8 | 274 | 0 | 0.03 |
| sanremo_pso | none | 9 | 8 | 272 | 0 | 0.03 |
| sanremo_pso | loac_2016 | 12 | 8 | 274 | 0 | 0.03 |
| sanremo_pso | loac_2016_literal | 12 | 8 | 274 | 0 | 0.03 |
| sanremo_pso | loac_2023 | 12 | 8 | 274 | 0 | 0.03 |
| sanremo_pso | ihl_api_substantial | 12 | 8 | 274 | 0 | 0.03 |
| us_sroe_baseline | loac_2023 (default) | 9 | 10 | 494 | 0 | 0.04 |
| us_sroe_baseline | none | 6 | 10 | 464 | 0 | 0.04 |
| us_sroe_baseline | loac_2016 | 9 | 10 | 494 | 0 | 0.04 |
| us_sroe_baseline | loac_2016_literal | 9 | 10 | 494 | 0 | 0.04 |
| us_sroe_baseline | ihl_api | 9 | 10 | 494 | 0 | 0.04 |
| us_sroe_baseline | ihl_api_substantial | 9 | 10 | 494 | 0 | 0.04 |
| us_sruf_installation | none (default) | 7 | 7 | 268 | 0 | 0.03 |
| us_sruf_installation | loac_2016 | 10 | 7 | 276 | 0 | 0.03 |
| us_sruf_installation | loac_2016_literal | 10 | 7 | 276 | 0 | 0.03 |
| us_sruf_installation | loac_2023 | 10 | 7 | 276 | 0 | 0.03 |
| us_sruf_installation | ihl_api | 10 | 7 | 276 | 0 | 0.03 |
| us_sruf_installation | ihl_api_substantial | 10 | 7 | 276 | 0 | 0.03 |

## Provenance of rule content (default layers)

| Profile | Item / basis | Count |
|---|---|---|
| sanremo_maritime | assessor/designed | 2 |
| sanremo_maritime | assessor/paraphrased | 6 |
| sanremo_maritime | doubt_rule/designed | 2 |
| sanremo_maritime | doubt_rule/paraphrased | 1 |
| sanremo_maritime | doubt_rule/quoted | 1 |
| sanremo_maritime | loac/paraphrased | 2 |
| sanremo_maritime | loac/quoted | 1 |
| sanremo_maritime | mission/designed | 4 |
| sanremo_maritime | mission/quoted | 2 |
| sanremo_maritime | standard/designed | 1 |
| sanremo_maritime | standard/paraphrased | 1 |
| sanremo_maritime | standard/quoted | 1 |
| sanremo_maritime | standing/paraphrased | 1 |
| sanremo_pso | assessor/designed | 2 |
| sanremo_pso | assessor/paraphrased | 6 |
| sanremo_pso | doubt_rule/paraphrased | 1 |
| sanremo_pso | doubt_rule/quoted | 1 |
| sanremo_pso | loac/paraphrased | 2 |
| sanremo_pso | loac/quoted | 1 |
| sanremo_pso | mission/designed | 2 |
| sanremo_pso | mission/quoted | 5 |
| sanremo_pso | standard/paraphrased | 1 |
| sanremo_pso | standard/quoted | 1 |
| sanremo_pso | standing/paraphrased | 2 |
| us_sroe_baseline | assessor/designed | 1 |
| us_sroe_baseline | assessor/paraphrased | 6 |
| us_sroe_baseline | assessor/quoted | 1 |
| us_sroe_baseline | doubt_rule/designed | 3 |
| us_sroe_baseline | doubt_rule/paraphrased | 1 |
| us_sroe_baseline | doubt_rule/quoted | 1 |
| us_sroe_baseline | loac/paraphrased | 3 |
| us_sroe_baseline | mission/designed | 1 |
| us_sroe_baseline | standard/designed | 1 |
| us_sroe_baseline | standard/paraphrased | 1 |
| us_sroe_baseline | standard/quoted | 1 |
| us_sroe_baseline | standing/designed | 1 |
| us_sroe_baseline | standing/quoted | 4 |
| us_sruf_installation | assessor/paraphrased | 6 |
| us_sruf_installation | doubt_rule/paraphrased | 1 |
| us_sruf_installation | standard/paraphrased | 1 |
| us_sruf_installation | standing/paraphrased | 5 |
| us_sruf_installation | standing/quoted | 2 |

## Evidence layer cross-check

Verdict kind and pivotal facts from the Python analysis, recomputed by brute force over the clingo outcome table for sampled evidence states with unknown and intermediate facts.

| Profile | Evidence states | Mismatches |
|---|---|---|
| sanremo_maritime | 329 | 0 |
| sanremo_pso | 338 | 0 |
| us_sroe_baseline | 513 | 0 |
| us_sruf_installation | 198 | 0 |
