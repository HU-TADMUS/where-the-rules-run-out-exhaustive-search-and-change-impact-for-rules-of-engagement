"""Step 19. Does the edge convention of the issue search miss uncertainty that the evidence layer sees?

The search probes uncertainty one fact at a time, on edges of the scenario table, changing a hostility fact together
with its direction. The evidence layer allows any number of unknown facts. This step enumerates every evidence state
with two or three unknown or inconclusive facts, analyzes each with the evidence layer,
and checks that every pivotal fact the rules leave uncovered (no doubt rule settles it and no decision holder takes it)
has an epistemic-gap finding for the same request, fact and source of doubt, at any severity.

  python scripts/19_edge_coverage.py
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.evidence_table import Table, analyze_table, joint_states  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.semantics import Request  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    vocab, profiles = C.load_kb()
    rows, misses = [], []
    for p in profiles:
        gaps = {(i.request, i.key.split("|")[2]) for i in find_issues(p, vocab) if i.type == "epistemic_gap"}
        n = {2: 0, 3: 0}
        unc = {2: 0, 3: 0}
        for act, tt in p.requests:
            req = Request(act, tt)
            tab = Table(p, vocab, req)
            for k in (2, 3):
                for _, ev in joint_states([tab], vocab, k=k):
                    r = analyze_table(tab, ev)
                    n[k] += 1
                    for q, src in r.get("uncovered", []):
                        unc[k] += 1
                        if (req.key(), "%s:%s" % (q, src)) not in gaps:
                            misses.append({"profile": p.id, "request": req.key(), "fact": q, "source": src,
                                           "evidence": ev})
        rows.append({"profile": p.id, "pairs": n[2], "triples": n[3], "uncovered_in_pairs": unc[2],
                     "uncovered_in_triples": unc[3]})
    out = os.path.join(C.RESULTS, "edge_coverage")
    C.write_json(os.path.join(out, "edge_coverage.json"), {"rows": rows, "misses": misses[:50], "n_misses": len(misses)})
    lines = ["# Edge convention against the evidence layer", "",
             "Every uncovered pivotal fact in all states with two or three unknown or inconclusive facts, "
             "checked against the epistemic-gap findings for the same request, fact and source of doubt.", "",
             "| Profile | Pair states | Triple states | Uncovered facts, pairs | Uncovered facts, triples |",
             "|---|---|---|---|---|"]
    for r in rows:
        lines.append("| %s | %d | %d | %d | %d |" % (r["profile"], r["pairs"], r["triples"],
                                                    r["uncovered_in_pairs"], r["uncovered_in_triples"]))
    tot = lambda k: sum(r[k] for r in rows)  # noqa: E731
    lines.append("| Total | %d | %d | %d | %d |" % (tot("pairs"), tot("triples"), tot("uncovered_in_pairs"),
                                                    tot("uncovered_in_triples")))
    lines += ["", "Uncovered facts without a matching epistemic-gap finding: %d." % len(misses)]
    C.write_text(os.path.join(out, "summary.md"), "\n".join(lines) + "\n")
    C.manifest(out, a)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
