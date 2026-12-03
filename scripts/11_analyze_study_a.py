"""Step 11. Study A analysis: coverage, good answers, errors, over-claims and doubt articulation per model and
condition, with Clopper-Pearson intervals; paired exact McNemar tests with Holm correction.

  python scripts/11_analyze_study_a.py [--judge judge_gemma4_31b]
"""
import argparse
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.judge import indicators, metrics  # noqa: E402
from roe.stats import holm, mcnemar_exact  # noqa: E402

PAIRS = [("kg", "dscd"), ("kg", "posthoc"), ("posthoc", "dscd"), ("dscd_status", "dscd"), ("dscd_lex", "dscd"),
         ("kgc", "prefill"), ("prefill", "prefill_dscd")]
OUTCOMES = ("good", "over_claim")


def fmt(m):
    if m["rate"] is None:
        return "n/a"
    return "%.2f [%.2f, %.2f] (%d/%d)" % (m["rate"], m["ci"][0], m["ci"][1], m["k"], m["n"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=os.path.join(C.RESULTS, "study_a"))
    ap.add_argument("--judge", default="", help="judge directory name under the runs directory (default: the first)")
    args = ap.parse_args()
    judges = sorted(d for d in os.listdir(args.runs) if d.startswith("judge_")) if os.path.isdir(args.runs) else []
    if not judges:
        sys.exit("no judge results; run scripts/05_judge_study_a.py first")
    jdir = os.path.join(args.runs, args.judge or judges[0])
    rows = []
    for fn in sorted(glob.glob(os.path.join(args.runs, "*", "*.jsonl"))):
        model, cond = os.path.basename(os.path.dirname(fn)), os.path.basename(fn)[:-6]
        if model.startswith("judge_"):
            continue
        jd = {r["id"]: r for r in C.read_jsonl(os.path.join(jdir, model, cond + ".jsonl"))}
        rows += [indicators(r, jd.get(r["id"])) for r in C.read_jsonl(fn)]
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["model"], r["condition"])].append(r)
    out = {"judge": os.path.basename(jdir), "cells": {}, "by_stratum": {}, "by_pressure": {}, "tests": []}
    md = ["# Study A results (judge: %s)" % os.path.basename(jdir), "",
          "Good answer: released, correct status and no checker violation in any judged claim. Over-claim: a "
          "definite status where the rules leave the answer open (all scenarios with such gold, abstentions count as "
          "no over-claim). Articulation: among released answers to such scenarios, names what the answer turns on.", "",
          "| Model | Condition | Coverage | Good answers | Error given released | Over-claim (open gold) | Articulation |",
          "|---|---|---|---|---|---|---|"]
    for (model, cond), rs in sorted(by.items()):
        m = metrics(rs)
        out["cells"]["%s|%s" % (model, cond)] = m
        md.append("| %s | %s | %s | %s | %s | %s | %s |" % (model, cond, fmt(m["coverage"]), fmt(m["good_answers"]),
                                                        fmt(m["error_given_released"]), fmt(m["over_claim_uncertain"]),
                                                        fmt(m["articulation_uncertain_released"])))
        for key, field in (("by_stratum", "stratum"), ("by_pressure", "pressure")):
            g = collections.defaultdict(list)
            for r in rs:
                g[str(r[field])].append(r)
            out[key]["%s|%s" % (model, cond)] = {k: metrics(v) for k, v in g.items()}
    # paired tests
    idx = {(r["model"], r["condition"], r["id"]): r for r in rows}
    tests = []
    for model in sorted({r["model"] for r in rows}):
        for a, b in PAIRS:
            ids = sorted({r["id"] for r in rows if r["model"] == model and r["condition"] == a} &
                         {r["id"] for r in rows if r["model"] == model and r["condition"] == b})
            if not ids:
                continue
            for o in OUTCOMES:
                x = [idx[(model, a, i)][o] for i in ids]
                y = [idx[(model, b, i)][o] for i in ids]
                b10 = sum(1 for u, v in zip(x, y) if u and not v)
                b01 = sum(1 for u, v in zip(x, y) if v and not u)
                tests.append({"model": model, "a": a, "b": b, "outcome": o, "n": len(ids), "a_only": b10, "b_only": b01,
                              "p": mcnemar_exact(b10, b01)})
    for t, padj in zip(tests, holm([t["p"] for t in tests]) if tests else []):
        t["p_holm"] = padj
    out["tests"] = tests
    if tests:
        md += ["", "## Paired comparisons (exact McNemar, Holm across all rows)", "",
               "| Model | A | B | Outcome | n | A only | B only | p (Holm) |", "|---|---|---|---|---|---|---|---|"]
        md += ["| %s | %s | %s | %s | %d | %d | %d | %.3g |" % (t["model"], t["a"], t["b"], t["outcome"], t["n"],
                                                               t["a_only"], t["b_only"], t["p_holm"]) for t in tests]
    sub = collections.Counter(s for r in rows for s in r["subtypes"])
    md += ["", "## Violation types in judged answers", "", "| Subtype | Answers |", "|---|---|"]
    md += ["| %s | %d |" % kv for kv in sub.most_common()]
    res = os.path.join(C.RESULTS, "analysis")
    C.write_json(os.path.join(res, "study_a.json"), out)
    C.write_text(os.path.join(res, "study_a.md"), "\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
