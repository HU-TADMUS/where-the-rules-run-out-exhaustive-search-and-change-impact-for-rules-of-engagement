# Mutation benchmark

203 mutants (up to 8 per operator per profile, seed 20261113) and 74 benign edits. Detection rates are over non-equivalent mutants, with 95% Clopper-Pearson intervals over the enumerated mutants. Localized: a new issue names the mutated measure or fact. Adjusted: also not named by any issue of the unmutated profile (the language-model criterion). Classes: detectable by construction (*), by definition (+), semantic.

| Operator | Mutants | Equivalent | Search | Search, localized | Search, adjusted | LLM gemma4:26b raw | LLM gemma4:26b adjusted | Either, adjusted |
|---|---|---|---|---|---|---|---|---|
| flip_effect | 27 | 1 | 17/26 (65%; 44 to 83) | 17/26 (65%; 44 to 83) | 15/26 (58%; 37 to 77) | 25/26 (96%; 80 to 100) | 7/26 (27%; 12 to 48) | 20/26 (77%; 56 to 91) |
| drop_condition | 32 | 2 | 1/30 (3%; 0 to 17) | 1/30 (3%; 0 to 17) | 1/30 (3%; 0 to 17) | 28/30 (93%; 78 to 99) | 4/30 (13%; 4 to 31) | 5/30 (17%; 6 to 35) |
| add_condition | 32 | 5 | 5/27 (19%; 6 to 38) | 5/27 (19%; 6 to 38) | 4/27 (15%; 4 to 34) | 24/27 (89%; 71 to 98) | 3/27 (11%; 2 to 29) | 7/27 (26%; 11 to 46) |
| swap_priority | 10 | 0 | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) | 6/10 (60%; 26 to 88) | 10/10 (100%; 69 to 100) | 0/10 (0%; 0 to 31) | 6/10 (60%; 26 to 88) |
| delete_doubt_rule+ | 12 | 4 | 7/8 (88%; 47 to 100) | 7/8 (88%; 47 to 100) | 5/8 (62%; 24 to 91) | 1/8 (12%; 0 to 53) | 0/8 (0%; 0 to 37) | 5/8 (62%; 24 to 91) |
| delete_assessor+ | 30 | 12 | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) | 8/18 (44%; 22 to 69) | 1/18 (6%; 0 to 27) | 1/18 (6%; 0 to 27) | 8/18 (44%; 22 to 69) |
| shift_standard | 2 | 0 | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) | 0/2 (0%; 0 to 84) |
| drop_standard+ | 2 | 0 | 2/2 (100%; 16 to 100) | 2/2 (100%; 16 to 100) | 0/2 (0%; 0 to 84) | 1/2 (50%; 1 to 99) | 1/2 (50%; 1 to 99) | 1/2 (50%; 1 to 99) |
| remove_authority* | 1 | 0 | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) | 1/1 (100%; 2 to 100) | 0/1 (0%; 0 to 98) | 1/1 (100%; 2 to 100) |
| add_conflicting* | 27 | 1 | 26/26 (100%; 87 to 100) | 26/26 (100%; 87 to 100) | 22/26 (85%; 65 to 96) | 26/26 (100%; 87 to 100) | 8/26 (31%; 14 to 52) | 23/26 (88%; 70 to 98) |
| remove_measure | 28 | 5 | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) | 0/23 (0%; 0 to 15) |

Class construction: search 27/27 (100%; 87 to 100), localized 27/27 (100%; 87 to 100), adjusted 23/27 (85%; 66 to 96); LLM gemma4:26b raw 27/27 (100%; 87 to 100), adjusted 8/27 (30%; 14 to 50).
Class definition: search 17/28 (61%; 41 to 78), localized 17/28 (61%; 41 to 78), adjusted 13/28 (46%; 28 to 66); LLM gemma4:26b raw 3/28 (11%; 2 to 28), adjusted 2/28 (7%; 1 to 24).
Class semantic: search 29/118 (25%; 17 to 33), localized 29/118 (25%; 17 to 33), adjusted 26/118 (22%; 15 to 31); LLM gemma4:26b raw 87/118 (74%; 65 to 81), adjusted 14/118 (12%; 7 to 19).

Overall search detection, pooled: 73/173 (42%; 35 to 50); localized: 73/173 (42%; 35 to 50); unweighted mean over 11 operators: 53%.

False alarms (new issue, or site named, on an edit that changes no verdict). Search: 0/74 (0%; 0 to 5) on benign edits, 0/30 (0%; 0 to 12) on equivalent mutants.
LLM reviewer gemma4:26b, raw: 117/173 (68%; 60 to 75) non-equivalent, 9/30 (30%; 15 to 49) equivalent, 55/74 (74%; 63 to 84) benign. Adjusted: 24/173 (14%; 9 to 20), 1/30 (3%; 0 to 17), 5/74 (7%; 2 to 15). Calls without a parseable answer: 3.

Missed by the search: 100. Changed verdicts per missed mutant, median (quartiles): known facts 4.0 (0.0 to 12.0), uncertain situations 45.0 (18.25 to 83.75); 74 change at least one known-fact verdict.
