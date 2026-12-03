# Sensitivity to the closure rule

| Profile | Closure switch | Known-fact verdicts changed | Uncertain verdicts changed | Issues before | Issues after | Added | Removed |
|---|---|---|---|---|---|---|---|
| sanremo_maritime | restrictive to permissive | 32 of 167 | 155 of 520 | 2 | 3 | {'invariant_violation': 1} |  |
| sanremo_pso | restrictive to permissive | 6 of 274 | 91 of 1014 | 0 | 0 |  |  |
| us_sroe_baseline | restrictive to permissive | 73 of 494 | 560 of 1897 | 3 | 3 |  |  |
| us_sruf_installation | restrictive to permissive | 9 of 268 | 83 of 1151 | 0 | 0 |  |  |

Transitions (uncertain situations, summed over facts and sources of doubt):

- sanremo_maritime: prohibited -> permitted 94; judgment(person_on_scene) -> permitted 40; indeterminate -> permitted 16; prohibited -> judgment(commander) 4; prohibited -> judgment(person_on_scene) 1
- sanremo_pso: prohibited -> permitted 33; judgment(person_on_scene) -> permitted 30; indeterminate -> permitted 27; prohibited -> judgment(person_on_scene) 1
- us_sroe_baseline: prohibited -> permitted 315; judgment(person_on_scene) -> permitted 157; indeterminate -> permitted 82; prohibited -> judgment(commander) 3; prohibited -> judgment(person_on_scene) 3
- us_sruf_installation: prohibited -> permitted 30; indeterminate -> permitted 25; judgment(person_on_scene) -> permitted 24; prohibited -> judgment(person_on_scene) 4
