"""Step 6. Adversarial issue search over every profile (exhaustive over the truth hypercube of each request).

Writes, per profile, the issues with minimal witnesses as JSON and a readable report, plus a cross-profile summary.
With --asp-check the minimal witnesses of conflicts and gaps are re-derived with clingo's optimizer.

  python scripts/06_search_issues.py [--profiles a,b] [--loac loac_2016] [--include-info] [--asp-check]
"""
import argparse
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.issues import find_issues, summarize  # noqa: E402
from roe.report import render_profile_report  # noqa: E402
from roe.semantics import Request  # noqa: E402


def asp_check(p, vocab, issues):
    """Cross-check: for each conflict or gap, clingo's minimal witness has no more true facts than ours."""
    from roe import asp
    out = []
    for i in issues:
        if i.type not in ("normative_conflict", "normative_gap") or i.request == "-":
            continue
        a, t = i.request.split("@")
        status = "conflict" if i.type == "normative_conflict" else i.detail.get("outcome", {}).get("status", "gap")
        w = asp.minimal_witnesses(p, vocab, Request(a, t), status, limit=1)
        ours = sum(1 for v in i.witness_truth.values() if v)
        theirs = sum(1 for v in w[0].values() if v) if w else None
        out.append({"key": i.key, "ours": ours, "asp": theirs, "ok": theirs is not None and theirs <= ours})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="")
    ap.add_argument("--loac", default=None, help="override the LOAC layer of every profile")
    ap.add_argument("--include-info", action="store_true", help="also list info-level issues in the reports")
    ap.add_argument("--asp-check", action="store_true")
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "issues"))
    args = ap.parse_args()
    vocab, profiles = C.load_kb([x for x in args.profiles.split(",") if x], args.loac)
    table = collections.OrderedDict()
    md = ["# Issue search summary", "", "Counts exclude info-level issues unless noted.", "",
          "| Profile | High | Medium | Info | Scenarios affected (non-info) | Seconds |", "|---|---|---|---|---|---|"]
    for p in profiles:
        t0 = time.time()
        issues = find_issues(p, vocab, include_info=True)
        dt = time.time() - t0
        sev = collections.Counter(i.severity for i in issues)
        res = {"profile": p.id, "loac": p.loac, "seconds": round(dt, 3), "severity": dict(sev),
               "summary": summarize([i for i in issues if i.severity != "info"]),
               "summary_all": summarize(issues), "issues": [i.to_dict() for i in issues]}
        if args.asp_check:
            res["asp_check"] = asp_check(p, vocab, issues)
        C.write_json(os.path.join(args.out, C.safe(p.id) + ".json"), res)
        C.write_text(os.path.join(args.out, C.safe(p.id) + ".md"),
                     render_profile_report(p, vocab, issues, include_info=args.include_info))
        table[p.id] = res
        md.append("| %s | %d | %d | %d | %d | %.2f |" % (
            p.id, sev.get("high", 0), sev.get("medium", 0), sev.get("info", 0),
            sum(i.count for i in issues if i.severity != "info"), dt))
    types = sorted({t for r in table.values() for t in r["summary_all"]})
    md += ["", "## Issues by type (non-info)", "", "| Type | " + " | ".join(table) + " |",
           "|---|" + "---|" * len(table)]
    for t in types:
        md.append("| %s | %s |" % (t, " | ".join(str(r["summary"].get(t, {}).get("issues", 0)) for r in table.values())))
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.write_json(os.path.join(args.out, "summary.json"),
                 {k: {kk: v[kk] for kk in ("loac", "seconds", "severity", "summary")} for k, v in table.items()})
    C.manifest(args.out, args)
    print("\n".join(md))


if __name__ == "__main__":
    main()
