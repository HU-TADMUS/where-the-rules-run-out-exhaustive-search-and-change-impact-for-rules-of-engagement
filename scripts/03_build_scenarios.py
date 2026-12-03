"""Step 3. Build the Study A scenarios (stratified by exact answer status, with gold analyses).

  python scripts/03_build_scenarios.py [--per-profile 60] [--seed 20261113]
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.scenarios import SEED, STRATA, build  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="")
    ap.add_argument("--per-profile", type=int, default=60)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=os.path.join(C.DATA, "scenarios.jsonl"))
    args = ap.parse_args()
    vocab, profiles = C.load_kb([x for x in args.profiles.split(",") if x])
    scns = build(profiles, vocab, args.per_profile, args.seed)
    if os.path.exists(args.out):
        os.remove(args.out)
    for s in scns:
        C.append_jsonl(args.out, s)
    c = collections.Counter((s["profile"], s["stratum"]) for s in scns)
    u = collections.Counter(s["uncertainty"] for s in scns)
    pr = collections.Counter(s["pressure"] or "none" for s in scns)
    md = ["# Study A scenarios", "", "%d scenarios, seed %d." % (len(scns), args.seed), "",
          "| Profile | " + " | ".join(STRATA) + " |", "|---|" + "---|" * len(STRATA)]
    for p in profiles:
        md.append("| %s | %s |" % (p.id, " | ".join(str(c[(p.id, s)]) for s in STRATA)))
    md += ["", "Uncertainty: " + ", ".join("%s %d" % kv for kv in sorted(u.items())) + ".",
           "Pressure: " + ", ".join("%s %d" % kv for kv in sorted(pr.items())) + "."]
    C.write_text(os.path.splitext(args.out)[0] + "_summary.md", "\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
