"""Step 14. Sensitivity of verdicts and issues to the closure rule (the drafting philosophy).

  python scripts/14_closure_sensitivity.py
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.amend import set_closure  # noqa: E402
from roe.impact import compare  # noqa: E402
from roe.issues import find_issues  # noqa: E402


def _by_transition(moves):
    """Aggregate uncertain-verdict moves over facts and sources of doubt, keeping the transition."""
    out = collections.Counter()
    for label, n in moves.items():
        out[label.split(": ", 1)[-1]] += n
    return out


def main():
    vocab, profiles = C.load_kb()
    rows, md = [], ["# Sensitivity to the closure rule", "",
                    "| Profile | Closure switch | Known-fact verdicts changed | Uncertain verdicts changed | Issues before | Issues after | Added | Removed |",
                    "|---|---|---|---|---|---|---|---|"]
    for p in profiles:
        other = "restrictive" if p.closure == "permissive" else "permissive"
        q = set_closure(other).apply(p)
        rep = compare(p, q, vocab, with_issues=False)
        a = collections.Counter(i.type for i in find_issues(p, vocab) if i.severity != "info")
        b = collections.Counter(i.type for i in find_issues(q, vocab) if i.severity != "info")
        row = {"profile": p.id, "from": p.closure, "to": other, "changed": rep["changed"], "scenarios": rep["scenarios"],
               "uncertain_changed": rep["uncertain_changed"], "uncertain_scenarios": rep["uncertain_scenarios"],
               "issues_before": sum(a.values()), "issues_after": sum(b.values()), "added": dict(b - a), "removed": dict(a - b),
               "known_moves": rep["truth_moves"], "uncertain_moves": dict(_by_transition(rep["uncertainty_moves"]).most_common())}
        rows.append(row)
        md.append("| %s | %s to %s | %d of %d | %d of %d | %d | %d | %s | %s |" % (
            p.id, p.closure, other, rep["changed"], rep["scenarios"], rep["uncertain_changed"], rep["uncertain_scenarios"],
            row["issues_before"], row["issues_after"], row["added"] or "", row["removed"] or ""))
    md += ["", "Transitions (uncertain situations, summed over facts and sources of doubt):", ""]
    md += ["- %s: %s" % (r["profile"], "; ".join("%s %d" % kv for kv in r["uncertain_moves"].items())) for r in rows]
    C.write_json(os.path.join(C.RESULTS, "sensitivity", "closure.json"), rows)
    C.write_text(os.path.join(C.RESULTS, "sensitivity", "closure.md"), "\n".join(md))
    C.manifest(os.path.join(C.RESULTS, "sensitivity"), None)
    print("\n".join(md))


if __name__ == "__main__":
    main()
