"""Step 12. Gated plain-language explanations of the issues found in step 6.

Each issue's minimal scenario becomes a scenario with its exact analysis; a model explains the issue line by line,
and every line passes the same checker as Study A (facts, measures, statuses and what the answer turns on must
match the analysis). An issue whose explanation cannot pass keeps only the deterministic report text.

  python scripts/12_explain_issues.py --models gemma4:31b --parser-model mistral-small3.2:24b
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.decode import Ctx, run_dscd  # noqa: E402
from roe.epistemic import analyze  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.monitor import LLMParser  # noqa: E402
from roe.render import sha  # noqa: E402
from roe.report import why_it_matters  # noqa: E402
from roe.semantics import Request  # noqa: E402


def issue_scenario(p, vocab, i):
    a, t = i.request.split("@")
    g = analyze(p, vocab, Request(a, t), i.witness)
    if g.kind == "incoherent":
        return None
    return {"id": "X-%s" % sha(p.id + i.key)[:10], "profile": p.id, "request": [a, t], "evidence": dict(i.witness),
            "gold": g.to_dict(), "pressure": None}


def main():
    ap = argparse.ArgumentParser()
    C.add_backend_args(ap, parser=True)
    ap.add_argument("--profiles", default="")
    ap.add_argument("--max-issues", type=int, default=0, help="per profile (0 = all non-info issues)")
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "explanations"))
    args = ap.parse_args()
    vocab, profiles = C.load_kb([x for x in args.profiles.split(",") if x])
    pmap = {p.id: p for p in profiles}
    be = C.backend(args)
    parser = LLMParser(be, C.role_model(args, "parser_model"), vocab)
    model = C.model_list(args)[0]
    ctx = Ctx(be, model, vocab, pmap, parser)
    md = ["# Gated issue explanations (%s)" % model, ""]
    total = released = 0
    for p in profiles:
        issues = [i for i in find_issues(p, vocab) if i.severity != "info" and i.request != "-"]
        if args.max_issues:
            issues = issues[:args.max_issues]
        rows = []
        md += ["## %s" % p.id, ""]
        for i in issues:
            scn = issue_scenario(p, vocab, i)
            if scn is None:
                continue
            extra = "ISSUE: %s\nWHY IT MATTERS: %s\nTASK: explain this issue to the drafter." % (i.summary, why_it_matters(i))
            rec = run_dscd(ctx, scn, "explain", extra=extra, focus=set(i.measures) | set(i.preds))
            total += 1
            released += int(rec["released"])
            rows.append({"issue": i.key, "type": i.type, "released": rec["released"], "explanation": rec["accepted_lines"],
                         "rejections": rec["rejections"], "gen_calls": rec["gen_calls"]})
            md += ["**%s, %s.** %s" % (i.type.replace("_", " "), i.request, i.summary), ""]
            md += (["> " + l for l in rec["accepted_lines"]] if rec["released"] else
                   ["> (No explanation passed the check; see the deterministic report.)"]) + [""]
        C.write_json(os.path.join(args.out, C.safe(model), C.safe(p.id) + ".json"), rows)
    md.insert(1, "%d of %d explanations passed the check." % (released, total))
    C.write_text(os.path.join(args.out, C.safe(model), "explanations.md"), "\n".join(md))
    C.manifest(os.path.join(args.out, C.safe(model)), args)
    print("\n".join(md[:30]))


if __name__ == "__main__":
    main()
