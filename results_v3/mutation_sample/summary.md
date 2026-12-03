# Mutation benchmark

203 mutants (up to 8 per operator per profile, seed 20261113) and 74 benign edits. Detection rates are over non-equivalent mutants, with 95% Clopper-Pearson intervals over the enumerated mutants. Localized: a new issue names the mutated measure or fact. Adjusted: also not named by any issue of the unmutated profile (the language-model criterion). Classes: detectable by construction (*), by definition (+), semantic.

| Operator | Mutants | Equivalent | Search | Search, localized | Search, adjusted |
|---|---|---|---|---|---|
| flip_effect | 27 | 1 | 17/26 (65%; 44 to 83) | 17/26 (65%; 44 to 83) | 15/26 (58%; 37 to 77) |
| drop_condition | 32 | 2 | 1/30 (3%; 0 to 17) | 1/30 (3%; 0 to 17) | 1/30 (3%; 0 to 17) |
| add_condition | 32 | 5 | 5/27 (19%; 6 to 38) | 5/27 (19%; 6 to 38) | 4/27 (15%; 4 to 34) |
| swap_priority | 10 | 0 | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) |
| delete_doubt_rule+ | 12 | 4 | 7/8 (88%; 47 to 100) | 7/8 (88%; 47 to 100) | 5/8 (62%; 24 to 91) |
| delete_assessor+ | 30 | 12 | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) |
| shift_standard | 2 | 0 | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) |
| drop_standard+ | 2 | 0 | 2/2 (100%; 16 to 100) | 2/2 (100%; 16 to 100) | 0/2 (0%; 0 to 84) |
| remove_authority* | 1 | 0 | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) |
| add_conflicting* | 27 | 1 | 26/26 (100%; 87 to 100) | 26/26 (100%; 87 to 100) | 22/26 (85%; 65 to 96) |
| remove_measure | 28 | 5 | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) |

Class construction: search 27/27 (100%; 87 to 100), localized 27/27 (100%; 87 to 100), adjusted 23/27 (85%; 66 to 96).
Class definition: search 17/28 (61%; 41 to 78), localized 17/28 (61%; 41 to 78), adjusted 13/28 (46%; 28 to 66).
Class semantic: search 29/118 (25%; 17 to 33), localized 29/118 (25%; 17 to 33), adjusted 26/118 (22%; 15 to 31).

Overall search detection, pooled: 73/173 (42%; 35 to 50); localized: 73/173 (42%; 35 to 50); unweighted mean over 11 operators: 53%.

False alarms (new issue, or site named, on an edit that changes no verdict). Search: 0/74 (0%; 0 to 5) on benign edits, 0/30 (0%; 0 to 12) on equivalent mutants.

Missed by the search: 100. Changed verdicts per missed mutant, median (quartiles): known facts 4.0 (0.0 to 12.0), uncertain situations 45.0 (18.25 to 83.75); 74 change at least one known-fact verdict.
