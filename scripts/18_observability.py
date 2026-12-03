"""Step 18. Robustness of severity to the observability labels. An epistemic gap is high-severity when the unknown fact
is marked hard to observe and information-level otherwise, and the labels have no source. For each fact that the
profiles use and that is marked observable (direction facts excepted), this step relabels it hard to observe and
counts the high-severity issues that appear.

  python scripts/18_observability.py
"""
import collections
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.issues import find_issues, tied_qualifiers  # noqa: E402
from roe.semantics import relevant_predicates, Request  # noqa: E402


def main():
    vocab, profiles = C.load_kb()
    directions = set().union(*tied_qualifiers(vocab).values()) | {"individual_threatened"}
    used = set()
    for p in profiles:
        for a, t in p.requests:
            used |= set(relevant_predicates(p, Request(a, t), vocab))
    base = {p.id: {i.key for i in find_issues(p, vocab) if i.severity == "high"} for p in profiles}
    rows = []
    for q in sorted(used):
        P = vocab.predicates[q]
        if P.observability == "hard" or q in directions:
            continue
        v2 = replace(vocab, predicates=dict(vocab.predicates, **{q: replace(P, observability="hard")}))
        new = collections.Counter()
        for p in profiles:
            for i in find_issues(p, v2):
                if i.severity == "high" and i.key not in base[p.id]:
                    new[p.id] += 1
        rows.append({"fact": q, "new_high": sum(new.values()), "by_profile": dict(new)})
    C.write_json(os.path.join(C.RESULTS, "observability", "observability.json"), rows)
    md = ["# Severity under relabelled observability", "",
          "| Fact relabelled hard to observe | New high-severity issues | By profile |", "|---|---|---|"]
    md += ["| %s | %d | %s |" % (r["fact"], r["new_high"], ", ".join("%s %d" % kv for kv in sorted(r["by_profile"].items())))
           for r in rows]
    C.write_text(os.path.join(C.RESULTS, "observability", "observability.md"), "\n".join(md))
    C.manifest(os.path.join(C.RESULTS, "observability"), None)
    print("\n".join(md))


if __name__ == "__main__":
    main()
