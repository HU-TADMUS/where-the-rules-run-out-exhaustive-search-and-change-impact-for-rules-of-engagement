"""Step 15. What each finding rests on: designed elements (measures, standards, doubt rules or decision holders the
encoder added), an assumed priority, or the reading of the closure rule (the issue disappears when the closure rule
is switched).

  python scripts/15_provenance.py
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.amend import set_closure  # noqa: E402
from roe.issues import find_issues  # noqa: E402


def main():
    vocab, profiles = C.load_kb()
    rows, tot = [], collections.Counter()
    for p in profiles:
        by = {m.id: m for m in p.measures}
        other = set_closure("restrictive" if p.closure == "permissive" else "permissive").apply(p)
        keys_other = {i.key for i in find_issues(other, vocab) if i.severity != "info"}
        for i in find_issues(p, vocab):
            if i.severity == "info":
                continue
            bases = {by[m].src().get("basis") for m in i.measures if m in by}
            for q in i.preds:
                for coll in (p.standards, p.assessors, p.doubt_rules):
                    x = coll.get(q)
                    if x is not None and x.source:
                        bases.add(dict(x.source).get("basis"))
            designed = "designed" in bases
            assumed = i.type == "priority_ambiguity" or any(
                by[m].priority_basis == "assumed" for m in i.measures if m in by and i.type == "invariant_violation")
            closure = i.key not in keys_other
            rows.append({"profile": p.id, "issue": i.key, "type": i.type, "designed": designed, "assumed_priority": assumed,
                         "closure_dependent": closure})
            tot["all"] += 1
            tot["designed"] += designed
            tot["assumed_priority"] += assumed
            tot["closure_dependent"] += closure
            tot["none_of_these"] += not (designed or assumed or closure)
    C.write_json(os.path.join(C.RESULTS, "provenance", "provenance.json"), {"totals": dict(tot), "issues": rows})
    md = ["# What the findings rest on", "", "| Issues | Involve a designed element | Rest on an assumed priority | "
          "Depend on the closure reading | None of these |", "|---|---|---|---|---|",
          "| %d | %d | %d | %d | %d |" % (tot["all"], tot["designed"], tot["assumed_priority"], tot["closure_dependent"],
                                       tot["none_of_these"])]
    by_type = collections.defaultdict(collections.Counter)
    for r in rows:
        by_type[r["type"]]["all"] += 1
        by_type[r["type"]]["none"] += not (r["designed"] or r["assumed_priority"] or r["closure_dependent"])
    md += ["", "| Type | Issues | Resting on sources alone |", "|---|---|---|"]
    md += ["| %s | %d | %d |" % (t, c["all"], c["none"]) for t, c in sorted(by_type.items())]
    C.write_text(os.path.join(C.RESULTS, "provenance", "provenance.md"), "\n".join(md))
    C.manifest(os.path.join(C.RESULTS, "provenance"), None)
    print("\n".join(md))


if __name__ == "__main__":
    main()
