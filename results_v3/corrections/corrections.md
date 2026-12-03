# Before and after: corrections to the encoding

Each step is applied on top of the previous ones. High and Medium count issues above information level after the step; Closed and Opened compare with the previous step; Known and Uncertain count verdicts that move.

| Step | Correction | Ref | High | Medium | Closed | Opened | Known | Uncertain | Closed alone | Reopened if left out | Info | Info closed | Info opened |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| first | First encoding |  | 18 | 30 | 0 | 0 | 0 | 0 |  |  | 79 | 0 | 0 |
| search | Inert direction facts left out of the search domain | D15 | 18 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 79 | 0 | 0 |
| closure | US authority to use force read as closed; the permissive sentence governs means and methods | D1 | 7 | 31 | 12 | 2 | 47 | 318 | 12 | 0 | 86 | 11 | 18 |
| dhf | Declared-hostile engagement as quoted, with identification left to its own measure | D1 | 7 | 34 | 0 | 3 | 0 | 0 | 0 | 0 | 86 | 0 | 0 |
| collective | Collective self-defense as a permission that depends on a prior authorization | D2 | 7 | 25 | 9 | 0 | 84 | 318 | 23 | 9 | 95 | 0 | 9 |
| individual | Individual self-defense quoted in full and outside the unit self-defense invariant | D3 | 7 | 25 | 0 | 0 | 0 | 0 | 0 | 0 | 95 | 0 | 0 |
| pid_doubt | US identification doubt rule, as already in the maritime profile | D10 | 4 | 25 | 3 | 0 | 0 | 3 | 3 | 3 | 95 | 0 | 0 |
| bridge | Designed LOAC rule joining distinction with conduct-based force removed | D8 | 4 | 25 | 0 | 0 | 1 | 40 | 1 | 0 | 95 | 0 | 0 |
| 11b | Sanremo 11 B as a narrowing of self-defence rather than a prohibition | D9 | 2 | 24 | 3 | 0 | 21 | 117 | 3 | 3 | 96 | 1 | 2 |
| precedence | Precedence marked as stated by the source or settled by convention | D12 | 2 | 17 | 7 | 0 | 0 | 0 | 4 | 4 | 96 | 0 | 0 |
| declared | Declared hostile forces are military objectives | D11 | 2 | 14 | 3 | 0 | 0 | 0 | 0 | 0 | 96 | 0 | 0 |
| standards | Hostile intent and the SRUF test read as qualitative standards, not missing ones | D13 | 2 | 5 | 9 | 0 | 0 | 0 | 7 | 5 | 96 | 0 | 0 |
| holder | The determination "at any level" read as left to whoever is on the scene | D13 | 2 | 5 | 0 | 0 | 0 | 344 | 2 | 0 | 96 | 0 | 0 |
| layers | LOAC layers made source-faithful (2016 speculation bar, 2023 standard, AP I scope, Art. 41(1)) | D4-D7 | 0 | 5 | 2 | 0 | 0 | 6 | 7 | 2 | 96 | 0 | 0 |
| pid_mo | Identification entails military-objective status | D10 | 0 | 5 | 0 | 0 | 0 | 0 | 3 | 0 | 96 | 0 | 0 |

Round 1 reproduces kb_round1/ in every verdict and issue: True.

## Round 2

| Step | Correction | Ref | High | Medium | Closed | Opened | Known | Uncertain | Info | Info closed | Info opened |
|---|---|---|---|---|---|---|---|---|---|---|---|
| warn | US warnings permitted; detention left out of the US profile | B4 | 0 | 5 | 0 | 0 | 28 | 230 | 85 | 11 | 0 |
| collective_doubt | Collective self-defense authorization is part of the ROE in force (unknown means not given) | B4 | 0 | 5 | 0 | 0 | 0 | 30 | 80 | 5 | 0 |
| intent | Hostile intent must be demonstrated; the on-scene judgment covers inconclusive evidence only | B3 | 0 | 5 | 0 | 0 | 0 | 200 | 80 | 0 | 0 |
| direction | Against whom a threat is directed is judged on the scene | B4 | 0 | 5 | 0 | 0 | 0 | 156 | 56 | 24 | 0 |
| membership | Membership in a declared hostile force must be established | B2 | 0 | 5 | 0 | 0 | 0 | 3 | 53 | 3 | 0 |
| threshold | Maritime identification threshold at reasonable certainty | B2 | 0 | 5 | 0 | 0 | 0 | 12 | 53 | 0 | 0 |
| objects | AP I: unknown status of an object is not established | B5 | 0 | 5 | 0 | 0 | 0 | 0 | 53 | 0 | 0 |
| hdc | Hors de combat as an objective standard assessed by whoever uses force | B minor 15 | 0 | 5 | 0 | 0 | 0 | 2 | 53 | 0 | 0 |
| text | Provenance labels, attributions and wording (no change in rules) | B minor 1 | 0 | 5 | 0 | 0 | 0 | 0 | 53 | 0 | 0 |

Verdict transitions per step (known facts; uncertain situations, summed over facts and sources of doubt):

- closure. Known: permitted: -> prohibited: 47. Uncertain: permitted -> prohibited 108; permitted -> judgment(any_level) 104; permitted -> indeterminate 91; judgment(commander) -> prohibited 7.
- collective. Known: approval:secretary_of_defense -> prohibited: 36; approval:secretary_of_defense -> permitted: 36; prohibited: -> permitted: 12. Uncertain: approval:secretary_of_defense -> prohibited 66; approval:secretary_of_defense -> permitted 66; indeterminate -> permitted 48; approval:secretary_of_defense -> indeterminate 36.
- pid_doubt. Known: none. Uncertain: indeterminate -> prohibited 3.
- bridge. Known: prohibited: -> permitted: 1. Uncertain: judgment(on_scene_commander) -> permitted 14; prohibited -> judgment(on_scene_commander) 8; indeterminate -> permitted 7; prohibited -> indeterminate 6.
- 11b. Known: prohibited: -> permitted: 21. Uncertain: prohibited -> permitted 48; indeterminate -> permitted 43; prohibited -> indeterminate 12; judgment(on_scene_commander) -> permitted 8.
- holder. Known: none. Uncertain: judgment(any_level) -> judgment(person_on_scene) 344.
- layers. Known: none. Uncertain: prohibited -> judgment(commander) 4; indeterminate -> judgment(commander) 2.
- warn. Known: prohibited: -> permitted: 28. Uncertain: prohibited -> permitted 80; indeterminate -> permitted 78; judgment(person_on_scene) -> permitted 72.
- collective_doubt. Known: none. Uncertain: indeterminate -> prohibited 30.
- intent. Known: none. Uncertain: judgment(person_on_scene) -> prohibited 94; judgment(on_scene_commander) -> judgment(person_on_scene) 53; judgment(on_scene_commander) -> prohibited 49; judgment(on_scene_commander) -> approval:task_force_commander 4.
- direction. Known: none. Uncertain: indeterminate -> judgment(person_on_scene) 156.
- membership. Known: none. Uncertain: indeterminate -> prohibited 3.
- threshold. Known: none. Uncertain: incoherent -> prohibited 8; permitted -> prohibited 4.
- hdc. Known: none. Uncertain: judgment(commander) -> judgment(person_on_scene) 2.

Round 2 reproduces kb/ in every verdict and issue: True; files identical: True.

## First-encoding issues: what closed them, and the provenance markers

| Closed by | Flagged | Not flagged |
|---|---|---|
| verdicts | 27 | 2 |
| annotation or domain | 11 | 3 |
| persists | 5 | 0 |

| Type | Severity | Issues | Closed by step (cumulative order) |
|---|---|---|---|
| brittle_boundary | medium | 5 | still open 5 |
| epistemic_gap | high | 6 | pid_doubt 3, layers 2, closure 1 |
| invariant_violation | high | 12 | closure 10, 11b 2 |
| priority_ambiguity | medium | 14 | collective 9, precedence 4, 11b 1 |
| unguided_discretion | medium | 11 | standards 7, declared 3, closure 1 |

Issues opened along the way: unguided_discretion|warn@person|hostile_intent at closure (medium); unguided_discretion|warn@vehicle|hostile_intent at closure (medium); priority_ambiguity|attack@person|SUPP-PID at dhf (medium); priority_ambiguity|attack@vehicle|SUPP-PID at dhf (medium); priority_ambiguity|attack@property|SUPP-PID at dhf (medium)
