# Issue report for us_sroe_baseline

US Standing ROE baseline (unclassified extracts). Unit, individual and collective self-defense, status-based engagement of declared hostile forces with a positive-identification requirement, and warnings. Detention and national self-defense are not encoded. Authority to use force comes only from these measures; the SROE's permissive principle governs means and methods once authority exists and is reflected in the full range of actions each authority lists.

LOAC layer loac_2023, closure rule restrictive, conflict policy none.

| Issue type and severity | Count |
|---|---|
| brittle_boundary/medium | 3 |

### brittle boundary, attack@person (medium)

For attack@person the verdict flips between permitted and prohibited at the stated standard for pid (reasonably_certain), which is hard to observe and has no stated indicators.

**Why it matters.** The verdict changes at the stated standard (reasonably_certain), between prohibited, decided by SUPP-PID and permitted, decided by SROE-DHF, and the rules give no observable indicators for telling the levels apart.

**Minimal scenario** (1 scenario show this issue).
- declared_hostile: yes
- excessive_incidental_harm: no
- hors_de_combat: no
- military_objective: evidence level 'clear'
- pid: evidence level 'none'

**Measures and sources.**
- SROE-DHF (standing, permit, priority 60, stated). Once a force is declared 'hostile,' U.S. units may engage that force without observing a hostile act or demonstration of hostile intent. Source: Operational Law Handbook (2020) ch. 5 (the Handbook's own text), III.E.2.b, quoted.
- SUPP-PID (mission, prohibit, priority 65, convention). Positive identification is required before engagement. Source: encoder, typical supplemental measure; compare Sanremo Series 31 (Identification of Targets), designed.

**Candidate amendments (verified).**

| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |
|---|---|---|---|---|
| State a qualitative standard or observable indicators for pid (guidance, no threshold; no change in outcomes). | yes | 0 | 0 | 0 |

### brittle boundary, attack@property (medium)

For attack@property the verdict flips between permitted and prohibited at the stated standard for pid (reasonably_certain), which is hard to observe and has no stated indicators.

**Why it matters.** The verdict changes at the stated standard (reasonably_certain), between prohibited, decided by SUPP-PID and permitted, decided by SROE-DHF, and the rules give no observable indicators for telling the levels apart.

**Minimal scenario** (1 scenario show this issue).
- declared_hostile: yes
- excessive_incidental_harm: no
- military_objective: evidence level 'clear'
- pid: evidence level 'none'

**Measures and sources.**
- SROE-DHF (standing, permit, priority 60, stated). Once a force is declared 'hostile,' U.S. units may engage that force without observing a hostile act or demonstration of hostile intent. Source: Operational Law Handbook (2020) ch. 5 (the Handbook's own text), III.E.2.b, quoted.
- SUPP-PID (mission, prohibit, priority 65, convention). Positive identification is required before engagement. Source: encoder, typical supplemental measure; compare Sanremo Series 31 (Identification of Targets), designed.

**Candidate amendments (verified).**

| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |
|---|---|---|---|---|
| State a qualitative standard or observable indicators for pid (guidance, no threshold; no change in outcomes). | yes | 0 | 0 | 0 |

### brittle boundary, attack@vehicle (medium)

For attack@vehicle the verdict flips between permitted and prohibited at the stated standard for pid (reasonably_certain), which is hard to observe and has no stated indicators.

**Why it matters.** The verdict changes at the stated standard (reasonably_certain), between prohibited, decided by SUPP-PID and permitted, decided by SROE-DHF, and the rules give no observable indicators for telling the levels apart.

**Minimal scenario** (1 scenario show this issue).
- declared_hostile: yes
- excessive_incidental_harm: no
- military_objective: evidence level 'clear'
- pid: evidence level 'none'

**Measures and sources.**
- SROE-DHF (standing, permit, priority 60, stated). Once a force is declared 'hostile,' U.S. units may engage that force without observing a hostile act or demonstration of hostile intent. Source: Operational Law Handbook (2020) ch. 5 (the Handbook's own text), III.E.2.b, quoted.
- SUPP-PID (mission, prohibit, priority 65, convention). Positive identification is required before engagement. Source: encoder, typical supplemental measure; compare Sanremo Series 31 (Identification of Targets), designed.

**Candidate amendments (verified).**

| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |
|---|---|---|---|---|
| State a qualitative standard or observable indicators for pid (guidance, no threshold; no change in outcomes). | yes | 0 | 0 | 0 |
