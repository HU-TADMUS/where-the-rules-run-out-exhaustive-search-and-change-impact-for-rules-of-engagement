"""Step 13. Pivotal-fact census. An uncertain situation is a single-unknown evidence state: a coherent scenario with
one fact made unknown (factual doubt) or, for a graded fact with no threshold, set to an intermediate level
(standard doubt), with the direction of any threat as given. States in which the other facts entail the unknown one
are not uncertain and are counted apart (for a graded fact at an intermediate level, the entailment overrides the
stated evidence). Each uncertain state is classified by the evidence layer: the fact does not matter, a doubt rule
settles it, a decision holder takes it, or the verdict is open. This is a census of structural importance, not a
value-of-information analysis (no priors or losses).

  python scripts/13_pivotal_facts.py
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.evidence_table import Table, analyze_table, uncertain_states  # noqa: E402
from roe.semantics import Request  # noqa: E402


def classify(tab, p, ev):
    r = analyze_table(tab, ev)
    if p in r["entailed"]:
        return "entailed", r
    if r["kind"] == "determinate":
        if p in r["doubt_used"]:
            r2 = analyze_table(tab, ev, skip_doubt=(p,))
            if r2["kind"] != "determinate" or (r2["status"], r2["param"]) != (r["status"], r["param"]):
                return "doubt_rule", r
        return "does_not_matter", r
    if r["kind"] == "judgment":
        return "holder", r
    if r["kind"] == "indeterminate":
        return "open", r
    return "incoherent", r


def main():
    vocab, profiles = C.load_kb()
    out, md = {}, ["# Pivotal-fact census", "",
                   "| Profile | Situations | Does not matter | Doubt rule | Decision holder | Open | Most frequent open facts | "
                   "Most frequent holder facts | Entailed (graded evidence overridden) |",
                   "|---|---|---|---|---|---|---|---|---|"]
    for p in profiles:
        cnt, opened, held, settled = (collections.Counter() for _ in range(4))
        overridden = 0
        for a, t in p.requests:
            tab = Table(p, vocab, Request(a, t))
            for q, src, ev in uncertain_states([tab], vocab):
                lab, r = classify(tab, q, ev)
                if lab == "entailed":
                    cnt["entailed"] += 1
                    overridden += int(src == "standard")
                    continue
                if lab == "incoherent":
                    continue
                cnt[lab] += 1
                if lab == "open":
                    for x, _ in r.get("uncovered", []):
                        opened[x] += 1
                elif lab == "holder":
                    held[q] += 1
                elif lab == "doubt_rule":
                    settled[q] += 1
        n = sum(v for k, v in cnt.items() if k != "entailed")
        out[p.id] = {"situations": n, "resolution": dict(cnt), "open_by_fact": dict(opened.most_common()),
                     "holder_by_fact": dict(held.most_common()), "doubt_by_fact": dict(settled.most_common()),
                     "entailed": cnt["entailed"], "graded_evidence_overridden": overridden,
                     "observability": {q: vocab.predicates[q].observability for q in opened}}
        md.append("| %s | %d | %d | %d | %d | %d | %s | %s | %d (%d) |" % (
            p.id, n, cnt["does_not_matter"], cnt["doubt_rule"], cnt["holder"], cnt["open"],
            ", ".join("%s %d" % kv for kv in opened.most_common(3)), ", ".join("%s %d" % kv for kv in held.most_common(2)),
            cnt["entailed"], overridden))
    md += ["", "Open facts count every uncovered pivotal fact of an open situation (a situation can have several)."]
    C.write_json(os.path.join(C.RESULTS, "pivotal", "pivotal.json"), out)
    C.write_text(os.path.join(C.RESULTS, "pivotal", "pivotal.md"), "\n".join(md))
    C.manifest(os.path.join(C.RESULTS, "pivotal"), None)
    print("\n".join(md))


if __name__ == "__main__":
    main()
