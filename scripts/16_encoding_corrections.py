"""Step 16. Before and after: the first encoding (kb_first/), the encoding after a first round of corrections
(kb_round1/) and the current one (kb/).

Each correction is applied one at a time, in a fixed order. After each step the exhaustive search runs on every profile
and change-impact analysis counts the verdicts that move (known facts and uncertain situations, default LOAC layers).
Round 1 must reproduce kb_round1/ and round 2 must reproduce kb/, both in every verdict and every issue (checked).
Attribution of closed issues is reported three ways: cumulative in the listed order, each round-1 step applied alone
to the first encoding, and each round-1 step left out of the full round. Provenance markers of the first encoding
(designed element, assumed priority, dependence on the closure reading) are cross-tabulated with what happened to
each first-encoding issue.

  python scripts/16_encoding_corrections.py
"""
import collections
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.amend import set_closure  # noqa: E402
from roe.impact import compare  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.schema import list_profiles, load_profile, load_vocabulary  # noqa: E402

FIRST = os.path.join(C.ROOT, "kb_first")
ROUND1 = os.path.join(C.ROOT, "kb_round1")
CURRENT = os.path.join(C.ROOT, "kb")
FINAL = ROUND1                              # source of the text that a step copies in; set per round


def _edit(d, rel, old, new, count=1):
    fn = os.path.join(d, rel)
    s = open(fn).read()
    if s.count(old) < 1:
        return False                       # already applied or superseded by another step
    s = s.replace(old, new) if count == 0 else s.replace(old, new, count)
    open(fn, "w").write(s)
    return True


def _copy(d, rel):
    shutil.copy(os.path.join(FINAL, rel), os.path.join(d, rel))


def _block(rel, start, end=None):
    """Text of the corrected file from the line starting `start` up to (not including) `end`."""
    s = open(os.path.join(FINAL, rel)).read()
    i = s.index(start)
    j = s.index(end, i + 1) if end else len(s)
    return s[i:j]


def _replace_block(d, rel, start, end, new):
    fn = os.path.join(d, rel)
    s = open(fn).read()
    if start not in s:
        return False
    i = s.index(start)
    j = s.index(end, i + 1)
    open(fn, "w").write(s[:i] + new + s[j:])
    return True


def _insert_constraint(d, block):
    """Insert a coherence-constraint block at the end of the constraints section."""
    fn = os.path.join(d, V)
    s = open(fn).read()
    if block.strip() in s:
        return
    anchor = "\n# Search-domain constraints" if "\n# Search-domain constraints" in s else "\nholders:"
    s = s.replace(anchor, "\n" + block.rstrip("\n") + "\n" + anchor, 1)
    open(fn, "w").write(s)


def _section_items(text, section):
    """Map key -> block text for the two-space-indented items of a top-level YAML section."""
    lines = text.split("\n")
    out, cur, buf, inside = {}, None, [], False
    for ln in lines:
        if ln.startswith(section + ":"):
            inside = True
            continue
        if inside:
            if ln and not ln.startswith(" "):
                break
            if ln.startswith("  ") and not ln.startswith("    ") and ln.strip().endswith(":"):
                if cur:
                    out[cur] = "\n".join(buf) + "\n"
                cur, buf = ln.strip()[:-1], [ln]
            elif cur:
                buf.append(ln)
    if cur:
        out[cur] = "\n".join(buf).rstrip(" ") + ("\n" if not "\n".join(buf).endswith("\n") else "")
    return out


def _set_item(d, rel, section, key):
    """Copy item `key` of `section` from the source version of `rel` into the working copy (insert or replace)."""
    src = _section_items(open(os.path.join(FINAL, rel)).read(), section)[key]
    if not src.endswith("\n"):
        src += "\n"
    fn = os.path.join(d, rel)
    t = open(fn).read()
    cur = _section_items(t, section)
    if key in cur:
        t = t.replace(cur[key] if cur[key].endswith("\n") else cur[key] + "\n", src, 1)
    elif section + ": {}" in t:
        t = t.replace(section + ": {}\n", section + ":\n" + src, 1)
    else:
        lines = t.split("\n")
        i = next(k for k, ln in enumerate(lines) if ln.startswith(section + ":"))
        j = i + 1
        while j < len(lines) and (lines[j].startswith(" ") or lines[j] == "" and j + 1 < len(lines) and lines[j + 1].startswith(" ")):
            j += 1
        lines[j:j] = src.rstrip("\n").split("\n")
        t = "\n".join(lines)
    open(fn, "w").write(t)


V, US, PSO, MAR, SRUF = ("vocabulary.yaml", "profiles/us_sroe_baseline.yaml", "profiles/sanremo_pso.yaml",
                         "profiles/sanremo_maritime.yaml", "profiles/us_sruf_installation.yaml")


def s_search(d):
    if "search_constraints:" not in open(os.path.join(d, V)).read():
        _edit(d, V, "\nholders:", "\n" + _block(V, "# Search-domain constraints", "holders:") + "holders:")


def s_closure(d):
    _edit(d, US, "closure: permissive", "closure: restrictive")


def s_dhf(d):
    _replace_block(d, US, "  - id: SROE-DHF", "  - id: SUPP-PID", _block(US, "  - id: SROE-DHF", "  - id: SUPP-PID"))


def s_collective(d):
    if "collective_sd_authorized:" not in open(os.path.join(d, V)).read():
        _edit(d, V, "  vital_asset_threatened:", _block(V, "  collective_sd_authorized:", "  vital_asset_threatened:") +
              "  vital_asset_threatened:")
    _replace_block(d, US, "  - id: SROE-COLL-SD", "  - id: SROE-DHF", _block(US, "  - id: SROE-COLL-SD", "  - id: SROE-DHF"))


def s_individual(d):
    _replace_block(d, US, "  - id: SROE-IND-SD", "  - id: SROE-COLL-SD", _block(US, "  - id: SROE-IND-SD", "  - id: SROE-COLL-SD"))


def s_pid_doubt(d):
    _edit(d, US, "doubt_rules: {}", _block(US, "doubt_rules:", "invariants:").rstrip("\n"))


def s_bridge(d):
    for rel, mid in (("layers/loac_2016.yaml", "LOAC-DIST-CONDUCT"), ("layers/loac_2023.yaml", "LOAC-DIST-CONDUCT"),
                     ("layers/ihl_api.yaml", "IHL-DIST-CONDUCT")):
        nxt = "  - id: LOAC-PROP" if mid.startswith("LOAC") else "  - id: IHL-PROP"
        _replace_block(d, rel, "  - id: " + mid, nxt, "")


def s_11b(d):
    _copy(d, PSO)


def s_precedence(d):
    _copy(d, MAR)
    _edit(d, US, "    priority: 65\n    priority_basis: assumed", "    priority: 65\n    priority_basis: convention")


def s_declared(d):
    _insert_constraint(d, _block(V, "  - if: {declared_hostile: true}", "  - if: {pid: true}"))


def s_standards(d):
    _replace_block(d, US, "standards:", "  pid:", _block(US, "standards:", "  pid:"))
    _set_item(d, SRUF, "standards", "hostile_intent")


def s_holder(d):
    _edit(d, V, "  any_level: Any level, on the facts and circumstances known at the time",
          "  person_on_scene: Whoever is on the scene, on the facts and circumstances known at the time (the "
          "determination may be made at any level)")
    _edit(d, US, "holder: any_level", "holder: person_on_scene", 0)
    _edit(d, SRUF, "holder: any_level", "holder: person_on_scene", 0)
    _copy(d, SRUF)


def s_layers(d):
    for l in ("loac_2016", "loac_2023", "ihl_api"):
        _copy(d, "layers/%s.yaml" % l)


def s_pid_mo(d):
    _insert_constraint(d, _block(V, "  - if: {pid: true}", "\n# Search-domain constraints"))


STEPS = [
    ("search", "Inert direction facts left out of the search domain", "D15", s_search),
    ("closure", "US authority to use force read as closed; the permissive sentence governs means and methods", "D1", s_closure),
    ("dhf", "Declared-hostile engagement as quoted, with identification left to its own measure", "D1", s_dhf),
    ("collective", "Collective self-defense as a permission that depends on a prior authorization", "D2", s_collective),
    ("individual", "Individual self-defense quoted in full and outside the unit self-defense invariant", "D3", s_individual),
    ("pid_doubt", "US identification doubt rule, as already in the maritime profile", "D10", s_pid_doubt),
    ("bridge", "Designed LOAC rule joining distinction with conduct-based force removed", "D8", s_bridge),
    ("11b", "Sanremo 11 B as a narrowing of self-defence rather than a prohibition", "D9", s_11b),
    ("precedence", "Precedence marked as stated by the source or settled by convention", "D12", s_precedence),
    ("declared", "Declared hostile forces are military objectives", "D11", s_declared),
    ("standards", "Hostile intent and the SRUF test read as qualitative standards, not missing ones", "D13", s_standards),
    ("holder", "The determination \"at any level\" read as left to whoever is on the scene", "D13", s_holder),
    ("layers", "LOAC layers made source-faithful (2016 speculation bar, 2023 standard, AP I scope, Art. 41(1))", "D4-D7", s_layers),
    ("pid_mo", "Identification entails military-objective status", "D10", s_pid_mo),
]


def r_warn(d):
    _edit(d, US, "  - [attack, property]\n  - [detain, person]\nmeasures:", "  - [attack, property]\nmeasures:")
    if "SROE-WARN" not in open(os.path.join(d, US)).read():
        _edit(d, US, "  - id: SUPP-PID", _block(US, "  - id: SROE-WARN", "  - id: SUPP-PID") + "  - id: SUPP-PID")


def r_collective(d):
    _set_item(d, V, "predicates", "threat_to_others")
    _set_item(d, US, "doubt_rules", "collective_sd_authorized")


def r_intent(d):
    for rel in (US, SRUF, PSO, MAR):
        _set_item(d, rel, "doubt_rules", "hostile_intent")
        _set_item(d, rel, "assessors", "hostile_intent")


def r_direction(d):
    for rel in (US, SRUF, PSO, MAR):
        for q in ("threat_to_force", "threat_to_others", "threat_to_property", "individual_threatened"):
            _set_item(d, rel, "assessors", q)


def r_membership(d):
    _set_item(d, V, "predicates", "declared_hostile")
    for rel in (US, MAR):
        _set_item(d, rel, "doubt_rules", "declared_hostile")


def r_threshold(d):
    _set_item(d, MAR, "standards", "pid")


def r_objects(d):
    for l in ("ihl_api", "ihl_api_substantial"):
        rel = "layers/%s.yaml" % l
        _set_item(d, rel, "doubt_rules", "military_objective")
        _set_item(d, rel, "assessors", "military_objective")


def r_hdc(d):
    for l in ("loac_2016", "loac_2016_literal", "loac_2023", "ihl_api", "ihl_api_substantial"):
        _set_item(d, "layers/%s.yaml" % l, "assessors", "hors_de_combat")


def r_text(d):
    """Provenance and wording only: copy every file of the current version."""
    for rel in [V] + ["profiles/%s.yaml" % p for p in list_profiles(CURRENT)] + \
            ["layers/%s" % f for f in os.listdir(os.path.join(CURRENT, "layers"))]:
        shutil.copy(os.path.join(CURRENT, rel), os.path.join(d, rel))


STEPS2 = [
    ("warn", "US warnings permitted; detention left out of the US profile", "B4", r_warn),
    ("collective_doubt", "Collective self-defense authorization is part of the ROE in force (unknown means not given)", "B4", r_collective),
    ("intent", "Hostile intent must be demonstrated; the on-scene judgment covers inconclusive evidence only", "B3", r_intent),
    ("direction", "Against whom a threat is directed is judged on the scene", "B4", r_direction),
    ("membership", "Membership in a declared hostile force must be established", "B2", r_membership),
    ("threshold", "Maritime identification threshold at reasonable certainty", "B2", r_threshold),
    ("objects", "AP I: unknown status of an object is not established", "B5", r_objects),
    ("hdc", "Hors de combat as an objective standard assessed by whoever uses force", "B minor 15", r_hdc),
    ("text", "Provenance labels, attributions and wording (no change in rules)", "B minor 1", r_text),
]


def issues_of(d, with_info=False):
    """Issues above information level, keyed by (profile, issue key); with_info also returns the set of
    information-level keys."""
    v = load_vocabulary(os.path.join(d, "vocabulary.yaml"))
    out, info = {}, set()
    for pid in list_profiles(d):
        p = load_profile(pid, v, kb_dir=d)
        for i in find_issues(p, v):
            if i.severity != "info":
                out[(pid, i.key)] = i
            else:
                info.add((pid, i.key))
    return (out, info) if with_info else out


def provenance(d):
    v = load_vocabulary(os.path.join(d, "vocabulary.yaml"))
    marks = {}
    for pid in list_profiles(d):
        p = load_profile(pid, v, kb_dir=d)
        by = {m.id: m for m in p.measures}
        other = set_closure("restrictive" if p.closure == "permissive" else "permissive").apply(p)
        keys_other = {i.key for i in find_issues(other, v) if i.severity != "info"}
        for i in find_issues(p, v):
            if i.severity == "info":
                continue
            bases = {by[m].src().get("basis") for m in i.measures if m in by}
            for q in i.preds:
                for coll in (p.standards, p.assessors, p.doubt_rules):
                    x = coll.get(q)
                    if x is not None and x.source:
                        bases.add(dict(x.source).get("basis"))
            marks[(pid, i.key)] = {"designed": "designed" in bases,
                                   "assumed_priority": i.type == "priority_ambiguity" or any(
                                       by[m].priority_basis == "assumed" for m in i.measures if m in by),
                                   "closure_dependent": i.key not in keys_other}
    return marks


def verdict_changes(d0, d1):
    """Known-fact and uncertain verdict changes between two knowledge-base directories, default layers, summed over
    profiles, compared over the second version's vocabulary; also per profile."""
    v0 = load_vocabulary(os.path.join(d0, "vocabulary.yaml"))
    v1 = load_vocabulary(os.path.join(d1, "vocabulary.yaml"))
    tot, per = [0, 0], {}
    moves = {"known": collections.Counter(), "uncertain": collections.Counter()}
    for pid in list_profiles(d1):
        a, b = load_profile(pid, v0, kb_dir=d0), load_profile(pid, v1, kb_dir=d1)
        r = compare(a, b, v1, with_issues=False)
        per[pid] = (r["changed"], r["uncertain_changed"])
        tot[0] += r["changed"]
        tot[1] += r["uncertain_changed"]
        moves["known"].update(r["truth_moves"])
        for label, n in r["uncertainty_moves"].items():      # aggregate by transition, over facts and sources
            moves["uncertain"][label.split(": ", 1)[-1]] += n
    verdict_changes.moves = moves
    return tot, per


def run_round(start, steps, source, skip=None, only=None):
    """Apply `steps` to a copy of `start`; return per-step rows, closures and the final directory (caller removes)."""
    global FINAL
    FINAL = source
    tmp = tempfile.mkdtemp(prefix="kbsteps_")
    d = os.path.join(tmp, "kb")
    shutil.copytree(start, d)
    prev_dir = os.path.join(tmp, "prev")
    shutil.copytree(start, prev_dir)
    prev, prev_info = issues_of(d, with_info=True)
    rows, closed_by, opened = [], {}, []
    for key, label, ref, fn in steps:
        if (skip and key in skip) or (only and key not in only):
            continue
        fn(d)
        cur, cur_info = issues_of(d, with_info=True)
        (kc, uc), per = verdict_changes(prev_dir, d)
        mv = verdict_changes.moves
        gone = [k for k in prev if k not in cur]
        new = [k for k in cur if k not in prev]
        for k in gone:
            closed_by.setdefault(k, (key, per.get(k[0], (0, 0))))
        opened += [{"step": key, "profile": k[0], "issue": k[1], "severity": cur[k].severity} for k in new]
        rows.append({"step": key, "label": label, "ref": ref, "high": sum(i.severity == "high" for i in cur.values()),
                     "medium": sum(i.severity == "medium" for i in cur.values()), "closed": len(gone),
                     "opened": len(new), "known_changed": kc, "uncertain_changed": uc,
                     "info": len(cur_info), "info_closed": len(prev_info - cur_info), "info_opened": len(cur_info - prev_info),
                     "known_moves": dict(mv["known"].most_common()), "uncertain_moves": dict(mv["uncertain"].most_common())})
        shutil.rmtree(prev_dir)
        shutil.copytree(d, prev_dir)
        prev, prev_info = cur, cur_info
    return rows, closed_by, opened, d, tmp


def same_semantics(d, ref):
    (kc, uc), _ = verdict_changes(d, ref)
    return kc == 0 and uc == 0 and set(issues_of(d)) == set(issues_of(ref))


def main():
    first, first_info = issues_of(FIRST, with_info=True)
    marks = provenance(FIRST)
    rows1, closed1, opened1, d1, tmp1 = run_round(FIRST, STEPS, ROUND1)
    ok1 = same_semantics(d1, ROUND1)
    shutil.rmtree(tmp1)
    rows2, closed2, opened2, d2, tmp2 = run_round(ROUND1, STEPS2, CURRENT)
    ok2 = same_semantics(d2, CURRENT)
    identical2 = all(open(os.path.join(d2, r)).read() == open(os.path.join(CURRENT, r)).read()
                     for r in [V] + ["profiles/%s.yaml" % p for p in list_profiles(CURRENT)])
    shutil.rmtree(tmp2)
    # attribution: each round-1 step alone on the first encoding, and each left out of the full round
    alone, left_out = {}, {}
    r1_issues = set(issues_of(ROUND1))
    for key, _, _, _ in STEPS:
        rows, cb, _, d, tmp = run_round(FIRST, STEPS, ROUND1, only={key})
        alone[key] = sum(1 for k in first if k in cb)
        shutil.rmtree(tmp)
        rows, cb, _, d, tmp = run_round(FIRST, STEPS, ROUND1, skip={key})
        left_out[key] = sum(1 for k in issues_of(d) if k in first and k not in r1_issues)
        shutil.rmtree(tmp)
    per_issue = []
    for k, i in first.items():
        step, (kc, uc) = closed1.get(k, ("still open", (0, 0)))
        kind = "persists" if step == "still open" else ("verdicts" if kc + uc > 0 else "annotation or domain")
        per_issue.append({"profile": k[0], "issue": k[1], "type": i.type, "severity": i.severity, "closed_by": step,
                          "closing_step_changes_verdicts": kind, **marks.get(k, {})})
    flag = lambda r: bool(r.get("designed") or r.get("assumed_priority") or r.get("closure_dependent"))
    xt = collections.Counter((r["closing_step_changes_verdicts"], flag(r)) for r in per_issue)
    head = [{"step": "first", "label": "First encoding", "ref": "", "high": sum(i.severity == "high" for i in first.values()),
             "medium": sum(i.severity == "medium" for i in first.values()), "closed": 0, "opened": 0,
             "known_changed": 0, "uncertain_changed": 0, "info": len(first_info), "info_closed": 0, "info_opened": 0}]
    C.write_json(os.path.join(C.RESULTS, "corrections", "corrections.json"),
                 {"steps": head + rows1, "steps_round2": rows2, "issues": per_issue, "opened": opened1 + opened2,
                  "round1_reproduces_kb_round1": ok1, "round2_reproduces_kb": ok2, "round2_files_identical": identical2,
                  "alone": alone, "left_out": left_out,
                  "crosstab": {"%s|%s" % (a, "flagged" if b else "not flagged"): n for (a, b), n in xt.items()}})
    md = ["# Before and after: corrections to the encoding", "",
          "Each step is applied on top of the previous ones. High and Medium count issues above information level after "
          "the step; Closed and Opened compare with the previous step; Known and Uncertain count verdicts that move.", "",
          "| Step | Correction | Ref | High | Medium | Closed | Opened | Known | Uncertain | Closed alone | Reopened if left out | Info | Info closed | Info opened |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in head + rows1:
        md.append("| %s | %s | %s | %d | %d | %d | %d | %d | %d | %s | %s | %d | %d | %d |" % (
            r["step"], r["label"], r["ref"], r["high"], r["medium"], r["closed"], r["opened"], r["known_changed"],
            r["uncertain_changed"], alone.get(r["step"], ""), left_out.get(r["step"], ""), r["info"], r["info_closed"],
            r["info_opened"]))
    md += ["", "Round 1 reproduces kb_round1/ in every verdict and issue: %s." % ok1, "",
           "## Round 2", "", "| Step | Correction | Ref | High | Medium | Closed | Opened | Known | Uncertain | Info | Info closed | Info opened |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    md += ["| %s | %s | %s | %d | %d | %d | %d | %d | %d | %d | %d | %d |" % (
        r["step"], r["label"], r["ref"], r["high"], r["medium"], r["closed"], r["opened"], r["known_changed"],
        r["uncertain_changed"], r["info"], r["info_closed"], r["info_opened"]) for r in rows2]
    md += ["", "Verdict transitions per step (known facts; uncertain situations, summed over facts and sources of doubt):", ""]
    for r in rows1 + rows2:
        if r["known_moves"] or r["uncertain_moves"]:
            md.append("- %s. Known: %s. Uncertain: %s." % (
                r["step"], "; ".join("%s %d" % kv for kv in list(r["known_moves"].items())[:4]) or "none",
                "; ".join("%s %d" % kv for kv in list(r["uncertain_moves"].items())[:4]) or "none"))
    md += ["", "Round 2 reproduces kb/ in every verdict and issue: %s; files identical: %s." % (ok2, identical2), "",
           "## First-encoding issues: what closed them, and the provenance markers", "",
           "| Closed by | Flagged | Not flagged |", "|---|---|---|"]
    for kind in ("verdicts", "annotation or domain", "persists"):
        md.append("| %s | %d | %d |" % (kind, xt[(kind, True)], xt[(kind, False)]))
    agg = collections.defaultdict(collections.Counter)
    for r in per_issue:
        agg[(r["type"], r["severity"])][r["closed_by"]] += 1
    md += ["", "| Type | Severity | Issues | Closed by step (cumulative order) |", "|---|---|---|---|"]
    for (t, sv), c in sorted(agg.items()):
        md.append("| %s | %s | %d | %s |" % (t, sv, sum(c.values()), ", ".join("%s %d" % kv for kv in c.most_common())))
    if opened1 or opened2:
        md += ["", "Issues opened along the way: " + "; ".join("%s at %s (%s)" % (o["issue"], o["step"], o["severity"])
                                                             for o in opened1 + opened2)]
    C.write_text(os.path.join(C.RESULTS, "corrections", "corrections.md"), "\n".join(md))
    C.manifest(os.path.join(C.RESULTS, "corrections"), None)
    print("\n".join(md))


if __name__ == "__main__":
    main()
