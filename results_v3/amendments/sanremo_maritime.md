# Issue report for sanremo_maritime

Maritime interdiction (Sanremo Handbook measures). Self-defence, warnings, warning shots and disabling fire to compel compliance (24 B, with task force commander approval), and attack on declared hostile forces and military objectives within a specified area (30 A) subject to identification, under the Handbook's restrictive approach.

LOAC layer ihl_api, closure rule restrictive, conflict policy none.

| Issue type and severity | Count |
|---|---|
| brittle_boundary/medium | 2 |

### brittle boundary, attack@property (medium)

For attack@property the verdict flips between permitted and prohibited at the stated standard for pid (reasonably_certain), which is hard to observe and has no stated indicators.

**Why it matters.** The verdict changes at the stated standard (reasonably_certain), between prohibited, decided by SR-31-PID and permitted, decided by SR-30A, and the rules give no observable indicators for telling the levels apart.

**Minimal scenario** (2 scenarios show this issue).
- declared_hostile: no
- excessive_incidental_harm: no
- in_designated_area: yes
- military_objective: evidence level 'clear'
- pid: evidence level 'none'

**Measures and sources.**
- SR-30A (mission, permit, priority 60, stated). Attack on declared hostile forces and other military objectives within (SPECIFY area) is permitted. Source: Sanremo Handbook on Rules of Engagement (2009), Annex B, measure 30 A, quoted.
- SR-31-PID (mission, prohibit, priority 65, convention). Attack is prohibited unless the target has been identified to the specified standard. Source: encoder, modeled on Series 31 (Identification of Targets), designed.

**Candidate amendments (verified).**

| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |
|---|---|---|---|---|
| State a qualitative standard or observable indicators for pid (guidance, no threshold; no change in outcomes). | yes | 0 | 0 | 0 |

### brittle boundary, attack@vessel (medium)

For attack@vessel the verdict flips between permitted and prohibited at the stated standard for pid (reasonably_certain), which is hard to observe and has no stated indicators.

**Why it matters.** The verdict changes at the stated standard (reasonably_certain), between prohibited, decided by SR-31-PID and permitted, decided by SR-30A, and the rules give no observable indicators for telling the levels apart.

**Minimal scenario** (2 scenarios show this issue).
- declared_hostile: no
- excessive_incidental_harm: no
- in_designated_area: yes
- military_objective: evidence level 'clear'
- pid: evidence level 'none'

**Measures and sources.**
- SR-30A (mission, permit, priority 60, stated). Attack on declared hostile forces and other military objectives within (SPECIFY area) is permitted. Source: Sanremo Handbook on Rules of Engagement (2009), Annex B, measure 30 A, quoted.
- SR-31-PID (mission, prohibit, priority 65, convention). Attack is prohibited unless the target has been identified to the specified standard. Source: encoder, modeled on Series 31 (Identification of Targets), designed.

**Candidate amendments (verified).**

| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |
|---|---|---|---|---|
| State a qualitative standard or observable indicators for pid (guidance, no threshold; no change in outcomes). | yes | 0 | 0 | 0 |
