"""Step 10. Update case: the 2023 change to DoD Law of War Manual 5.4.3.2 (presumption of civilian status).

Runs the change-impact analysis between the LOAC layers (2016 as encoded, 2016 without its speculation bar, 2023, and
Additional Protocol I under its strict and its substantial-doubt reading of doubt) on every profile that uses a LOAC
layer, both as encoded and with the identification measures removed (to show where the doubt rules would act if the
rules did not require positive identification). Then it runs the rule-level check of each commentary claim in
kb/reference/low_2023_commentary.yaml.

  python scripts/10_update_case.py
"""
import argparse
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.impact import compare, compare_joint  # noqa: E402
from roe.schema import load_profile, validate_profile  # noqa: E402

REF = os.path.join(C.ROOT, "kb", "reference", "low_2023_commentary.yaml")
PID_MEASURES = {"SUPP-PID", "SR-31-PID"}
PAIRS = [("before", "after"), ("before_literal", "after"), ("after", "reference_law"),
         ("reference_law_substantial", "reference_law")]


def without_identification(p):
    q = p.copy()
    q.measures = [m for m in q.measures if m.id not in PID_MEASURES]
    q.doubt_rules = {k: d for k, d in q.doubt_rules.items() if k != "pid"}
    q.id = p.id + "#no_pid"
    return q


def check(claim, after, reps):
    c = claim["check"]
    t = c["type"]
    if t == "out_of_scope":
        return None, claim.get("scope_note", "not a rule-level claim")
    if t == "no_threshold":
        d, std = after.doubt_rules.get(c["pred"]), after.standards.get(c["pred"])
        ok = d is not None and d.resolve_to is False and (std is None or std.level is None)
        return ok, "2023 layer: doubt rule %s; threshold %s" % (
            ("resolves %s doubt to %s" % ("+".join(d.covers), d.resolve_to)) if d else "none",
            std.level if std is not None and std.level else "none")
    if t == "judgment_at_intermediate_evidence":
        a = after.assessors.get(c["pred"])
        ok = a is not None and "standard" in a.covers
        return ok, "2023 layer: intermediate evidence decided by %s" % (a.holder if ok else "nobody")
    r = reps[("before", "after")]
    if t == "no_change":
        return r["changed"] == 0 and r["uncertain_changed"] == 0, "%d of %d known-fact and %d of %d uncertain verdicts move" % (
            r["changed"], r["scenarios"], r["uncertain_changed"], r["uncertain_scenarios"])
    if t == "converges_to_reference":
        b, a = reps[("before", "reference_law")], reps[("after", "reference_law")]
        ok = (b["changed"] + b["uncertain_changed"]) > (a["changed"] + a["uncertain_changed"])
        return ok, "differences from AP I: before %d, after %d" % (b["changed"] + b["uncertain_changed"],
                                                                 a["changed"] + a["uncertain_changed"])
    raise ValueError(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="us_sroe_baseline,sanremo_pso,sanremo_maritime")
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "update_case"))
    args = ap.parse_args()
    vocab = C.load_vocabulary()
    with open(REF) as f:
        ref = yaml.safe_load(f)
    vers = ref["versions"]
    md = ["# Update case: DoD Law of War Manual 5.4.3.2 (2016 to 2023)", "",
          "Verdicts that move between LOAC layers: known facts; single-unknown situations; states with two unknown or "
          "inconclusive facts. The rule-level readings of the commentary claims describe the encoding, which the encoder "
          "wrote after reading the commentary, so they cannot test the claims.", "",
          "| Profile | Variant | " + " | ".join("%s to %s" % (vers[a], vers[b]) for a, b in PAIRS) + " |",
          "|---|---|" + "---|" * len(PAIRS)]
    out = {}
    claims_rows = []
    for pid in [x for x in args.profiles.split(",") if x]:
        ps = {}
        for role, layer in vers.items():
            p = load_profile(pid, vocab, loac_override=layer)
            validate_profile(p, vocab)
            ps[role] = p
        out[pid] = {}
        for variant in ("as encoded", "without identification measures"):
            qs = ps if variant == "as encoded" else {r: without_identification(p) for r, p in ps.items()}
            reps = {(a, b): compare(qs[a], qs[b], vocab, with_issues=False) for a, b in PAIRS + [("before", "reference_law")]}
            joint = {(a, b): compare_joint(qs[a], qs[b], vocab, 2) for a, b in PAIRS}
            out[pid][variant] = {"%s->%s" % k: dict({x: r[x] for x in ("changed", "scenarios", "uncertain_changed",
                                                                       "uncertain_scenarios", "uncertainty_moves")},
                                                    pairs_states=joint[k]["states"] if k in joint else None,
                                                    pairs_changed=joint[k]["changed"] if k in joint else None,
                                                    pairs_moves=joint[k]["moves"] if k in joint else None)
                                 for k, r in reps.items()}
            md.append("| %s | %s | %s |" % (pid, variant, " | ".join(
                "%d/%d; %d/%d; %d/%d" % (reps[k]["changed"], reps[k]["scenarios"], reps[k]["uncertain_changed"],
                                         reps[k]["uncertain_scenarios"], joint[k]["changed"], joint[k]["states"])
                for k in PAIRS)))
            if variant == "as encoded":
                for c in ref["claims"]:
                    ok, why = check(c, qs["after"], reps)
                    claims_rows.append((c["id"], pid, ok, why))
    md += ["", "| Claim | Rule-level reading | Profile | Supported | Evidence |", "|---|---|---|---|---|"]
    reading = {c["id"]: c.get("reading") or "none (out of scope)" for c in ref["claims"]}
    for cid, pid, ok, why in claims_rows:
        md.append("| %s | %s | %s | %s | %s |" % (cid, reading[cid], pid, "n/a" if ok is None else "yes" if ok else "no", why))
    md += ["", "## Reference set", "", "| Claim | Source | Claim |", "|---|---|---|"]
    for c in ref["claims"]:
        s = c["source"]
        md.append("| %s | %s (%s), [%s](%s) | %s |" % (c["id"], s["author"], s["date"][:4], s["title"], s["url"], c["claim"]))
    C.write_json(os.path.join(args.out, "update_case.json"), {"comparisons": out, "claims": [
        {"claim": a, "profile": b, "supported": c, "evidence": d} for a, b, c, d in claims_rows]})
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.manifest(args.out, args, {"reference_set": REF})
    print("\n".join(md))


if __name__ == "__main__":
    main()
