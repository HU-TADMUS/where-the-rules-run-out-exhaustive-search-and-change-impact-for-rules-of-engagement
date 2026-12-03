"""Step 8. Propose typed amendments for each issue and verify them by re-running the search and the impact analysis.
Amendments are advisory options for the drafter, never automatic edits.

  python scripts/08_amend_and_impact.py [--profiles a,b] [--max-options 4]
  python scripts/08_amend_and_impact.py --compare us_sroe_baseline@loac_2016 us_sroe_baseline@loac_2023

The compare mode runs the change-impact analysis between any two profile versions (id or id@layer).
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.amend import propose  # noqa: E402
from roe.impact import compare  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.report import render_profile_report  # noqa: E402
from roe.schema import load_profile, validate_profile  # noqa: E402


def load_version(spec, vocab):
    pid, _, layer = spec.partition("@")
    p = load_profile(pid, vocab, loac_override=layer or None)
    validate_profile(p, vocab)
    return p


def impact_md(rep):
    md = ["# Change impact: %s to %s" % (rep["a"], rep["b"]), "",
          "Scenarios with known facts that change verdict: %d of %d." % (rep["changed"], rep["scenarios"]),
          "Uncertain situations that change verdict: %d of %d." % (rep["uncertain_changed"], rep["uncertain_scenarios"]), ""]
    if rep["directions"]:
        md += ["Direction of change: " + ", ".join("%s %d" % kv for kv in sorted(rep["directions"].items())) + ".", ""]
    for title, key in (("Verdict moves (known facts)", "truth_moves"), ("Verdict moves under uncertainty", "uncertainty_moves")):
        if rep[key]:
            md += ["## " + title, "", "| Move | Scenarios |", "|---|---|"]
            md += ["| %s | %d |" % (k, v) for k, v in rep[key].items()]
            md.append("")
    for title, key in (("New issues", "new_issues"), ("Closed issues", "closed_issues")):
        items = [i for i in rep.get(key, []) if i["severity"] != "info"]
        if items:
            md += ["## " + title, ""] + ["- %s (%s): %s" % (i["type"], i["request"], i["summary"]) for i in items] + [""]
    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="")
    ap.add_argument("--max-options", type=int, default=4)
    ap.add_argument("--compare", nargs=2, metavar=("OLD", "NEW"))
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "amendments"))
    args = ap.parse_args()
    vocab = C.load_vocabulary()
    if args.compare:
        a, b = (load_version(s, vocab) for s in args.compare)
        rep = compare(a, b, vocab)
        stem = C.safe("%s__%s" % (a.id, b.id))
        out = os.path.join(C.RESULTS, "impact")
        C.write_json(os.path.join(out, stem + ".json"), rep)
        C.write_text(os.path.join(out, stem + ".md"), impact_md(rep))
        print(impact_md(rep))
        return
    _, profiles = C.load_kb([x for x in args.profiles.split(",") if x])
    md = ["# Amendment verification summary", "",
          "A clean fix closes the issue and opens no new non-info issue.", "",
          "| Profile | Issues | With a clean fix | Options tried | Clean options |", "|---|---|---|---|---|"]
    by_type = collections.Counter()
    clean_by_type = collections.Counter()
    subst_by_type = collections.Counter()
    tight_by_type = collections.Counter()
    opt_kinds = collections.Counter()
    for p in profiles:
        issues = [i for i in find_issues(p, vocab) if i.severity != "info"]
        opts, n_opts, n_clean, n_fixed = {}, 0, 0, 0
        for i in issues:
            res = propose(i, p, vocab, args.max_options)
            opts[i.key] = res
            clean = [r for r in res if r["closes_issue"] and r["n_new_issues"] == 0]
            n_opts += len(res)
            n_clean += len(clean)
            n_fixed += int(bool(clean))
            by_type[i.type] += 1
            clean_by_type[i.type] += int(bool(clean))
            subst = [r for r in clean if r["changed_scenarios"] or r["uncertain_changed"]]
            subst_by_type[i.type] += int(bool(subst))
            tight_by_type[i.type] += int(any(r["loosening_moves"] == 0 for r in subst))
            for r in res:
                kind = ("not clean" if r not in clean else "clean, annotation only" if r not in subst else
                        "clean, changes verdicts, some toward permission" if r["loosening_moves"] else
                        "clean, changes verdicts, none toward permission")
                opt_kinds[kind] += 1
        C.write_json(os.path.join(args.out, C.safe(p.id) + ".json"),
                     {"profile": p.id, "issues": [dict(i.to_dict(), amendments=opts[i.key]) for i in issues]})
        C.write_text(os.path.join(args.out, C.safe(p.id) + ".md"), render_profile_report(p, vocab, issues, opts))
        md.append("| %s | %d | %d | %d | %d |" % (p.id, len(issues), n_fixed, n_opts, n_clean))
    md += ["", "| Issue type | Issues | With a clean fix | With a clean fix that changes some verdict | "
           "With such a fix that moves no verdict toward permission |", "|---|---|---|---|---|"]
    md += ["| %s | %d | %d | %d | %d |" % (t, by_type[t], clean_by_type[t], subst_by_type[t], tight_by_type[t])
           for t in sorted(by_type)]
    md += ["| total | %d | %d | %d | %d |" % (sum(by_type.values()), sum(clean_by_type.values()),
                                             sum(subst_by_type.values()), sum(tight_by_type.values()))]
    md += ["", "| Option kind | Options |", "|---|---|"] + ["| %s | %d |" % kv for kv in sorted(opt_kinds.items())]
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.manifest(args.out, args)
    print("\n".join(md))


if __name__ == "__main__":
    main()
