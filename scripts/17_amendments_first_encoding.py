"""Step 17. The amendment engine on the first encoding: for each first-encoding issue, the verified options, and
whether one of them is of the kind that the source check later applied (scripts/16_encoding_corrections.py).

  python scripts/17_amendments_first_encoding.py [--max-options 6]
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.amend import propose  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.schema import list_profiles, load_profile, load_vocabulary  # noqa: E402

FIRST = os.path.join(C.ROOT, "kb_first")

# Option kinds that correspond to a correction step. Steps whose fix restructures a measure or adds a coherence
# constraint (collective self-defense, 11 B, declared hostile, direction facts, the bridge rule) have no counterpart
# among the typed amendments.
MATCH = {
    "closure": lambda o: o["amendment"] == "set_closure" and o["params"].get("closure") == "restrictive",
    "pid_doubt": lambda o: o["amendment"] == "add_doubt_rule" and o["params"].get("pred") == "pid"
    and o["params"].get("resolve_to") is False,
    "precedence": lambda o: o["amendment"] == "confirm_priority",
    "standards": lambda o: o["amendment"] == "set_indicators",
    "layers": lambda o: o["amendment"] == "add_assessor" and o["params"].get("pred") in ("hors_de_combat", "military_objective"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-options", type=int, default=6)
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "amendments_first"))
    args = ap.parse_args()
    corr = json.load(open(os.path.join(C.RESULTS, "corrections", "corrections.json")))
    closed_by = {(r["profile"], r["issue"]): r["closed_by"] for r in corr["issues"]}
    v = load_vocabulary(os.path.join(FIRST, "vocabulary.yaml"))
    rows, kinds = [], collections.Counter()
    for pid in list_profiles(FIRST):
        p = load_profile(pid, v, kb_dir=FIRST)
        for i in find_issues(p, v):
            if i.severity == "info":
                continue
            res = propose(i, p, v, args.max_options)
            clean = [r for r in res if r["closes_issue"] and r["n_new_issues"] == 0]
            subst = [r for r in clean if r["changed_scenarios"] or r["uncertain_changed"]]
            step = closed_by.get((pid, i.key), "?")
            m = MATCH.get(step)
            rows.append({"profile": pid, "issue": i.key, "type": i.type, "severity": i.severity, "closed_by": step,
                         "options": len(res), "clean": len(clean), "clean_changing": len(subst),
                         "clean_changing_tightening": sum(1 for r in subst if r["loosening_moves"] == 0),
                         "matches_correction": bool(m and any(m(r) for r in res)),
                         "matching_option_clean": bool(m and any(m(r) for r in clean)),
                         "correction_has_counterpart": m is not None,
                         "option_kinds": [r["amendment"] for r in res]})
            for r in res:
                kinds[("not clean" if r not in clean else "clean, annotation only" if r not in subst else
                       "clean, changes verdicts, some toward permission" if r["loosening_moves"] else
                       "clean, changes verdicts, none toward permission")] += 1
    n = len(rows)
    tot = {k: sum(r[k] > 0 if isinstance(r[k], int) and not isinstance(r[k], bool) else r[k] for r in rows)
           for k in ("clean", "clean_changing", "clean_changing_tightening", "matches_correction",
                     "matching_option_clean", "correction_has_counterpart")}
    C.write_json(os.path.join(args.out, "amendments_first.json"), {"issues": rows, "totals": tot, "option_kinds": dict(kinds)})
    md = ["# Amendments for the first encoding", "",
          "%d issues above information level; up to %d options each." % (n, args.max_options), "",
          "| Measure | Issues |", "|---|---|",
          "| With a clean option | %d |" % tot["clean"],
          "| With a clean option that changes some verdict | %d |" % tot["clean_changing"],
          "| ... and moves no verdict toward permission | %d |" % tot["clean_changing_tightening"],
          "| Closed by a correction that has a typed counterpart | %d |" % tot["correction_has_counterpart"],
          "| ... and the engine proposed that kind of option | %d |" % tot["matches_correction"],
          "| ... and that option was clean | %d |" % tot["matching_option_clean"], "",
          "| Option kind | Options |", "|---|---|"] + ["| %s | %d |" % kv for kv in sorted(kinds.items())]
    by = collections.defaultdict(collections.Counter)
    for r in rows:
        by[r["closed_by"]]["issues"] += 1
        by[r["closed_by"]]["matched"] += r["matches_correction"]
    md += ["", "| Correction step | Issues it closed | Engine proposed the same kind of fix |", "|---|---|---|"]
    md += ["| %s | %d | %d |" % (k, c["issues"], c["matched"]) for k, c in sorted(by.items())]
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.manifest(args.out, args)
    print("\n".join(md))


if __name__ == "__main__":
    main()
