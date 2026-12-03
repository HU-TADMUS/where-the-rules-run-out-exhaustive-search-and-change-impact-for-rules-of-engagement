# Mutation benchmark

638 mutants (all per operator per profile, seed 20261113) and 74 benign edits. Detection rates are over non-equivalent mutants, with 95% Clopper-Pearson intervals over the enumerated mutants. Localized: a new issue names the mutated measure or fact. Adjusted: also not named by any issue of the unmutated profile (the language-model criterion). Classes: detectable by construction (*), by definition (+), semantic.

| Operator | Mutants | Equivalent | Search | Search, localized | Search, adjusted |
|---|---|---|---|---|---|
| flip_effect | 28 | 1 | 17/27 (63%; 42 to 81) | 17/27 (63%; 42 to 81) | 15/27 (56%; 35 to 75) |
| drop_condition | 60 | 4 | 1/56 (2%; 0 to 10) | 1/56 (2%; 0 to 10) | 1/56 (2%; 0 to 10) |
| add_condition | 436 | 157 | 57/279 (20%; 16 to 26) | 57/279 (20%; 16 to 26) | 53/279 (19%; 15 to 24) |
| swap_priority | 10 | 0 | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) |
| delete_doubt_rule+ | 12 | 4 | 7/8 (88%; 47 to 100) | 7/8 (88%; 47 to 100) | 5/8 (62%; 24 to 91) |
| delete_assessor+ | 30 | 12 | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) |
| shift_standard | 2 | 0 | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) |
| drop_standard+ | 2 | 0 | 2/2 (100%; 16 to 100) | 2/2 (100%; 16 to 100) | 0/2 (0%; 0 to 84) |
| remove_authority* | 1 | 0 | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) |
| add_conflicting* | 28 | 1 | 27/27 (100%; 87 to 100) | 27/27 (100%; 87 to 100) | 23/27 (85%; 66 to 96) |
| remove_measure | 29 | 6 | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) |

Class construction: search 28/28 (100%; 88 to 100), localized 28/28 (100%; 88 to 100), adjusted 24/28 (86%; 67 to 96).
Class definition: search 17/28 (61%; 41 to 78), localized 17/28 (61%; 41 to 78), adjusted 13/28 (46%; 28 to 66).
Class semantic: search 81/397 (20%; 17 to 25), localized 81/397 (20%; 17 to 25), adjusted 75/397 (19%; 15 to 23).

Overall search detection, pooled: 126/453 (28%; 24 to 32); localized: 126/453 (28%; 24 to 32); unweighted mean over 11 operators: 52%.

False alarms (new issue, or site named, on an edit that changes no verdict). Search: 0/74 (0%; 0 to 5) on benign edits, 0/185 (0%; 0 to 2) on equivalent mutants.

Missed by the search: 327. Changed verdicts per missed mutant, median (quartiles): known facts 4 (2.0 to 10.0), uncertain situations 33 (16.0 to 66.0); 281 change at least one known-fact verdict.
