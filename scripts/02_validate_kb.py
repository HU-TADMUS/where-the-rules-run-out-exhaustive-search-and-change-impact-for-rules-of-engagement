"""Step 2. Validate the knowledge base and cross-check the two reasoners.

Checks every profile under its own LOAC layer and under each alternative layer, counts provenance by basis, and
compares the Python evaluator with the clingo encoding on every coherent scenario of every request.

  python scripts/02_validate_kb.py [--profiles a,b] [--skip-asp]
"""
import argparse
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.issues import scenario_table  # noqa: E402
from roe.schema import list_profiles, load_profile, validate_profile  # noqa: E402
from roe.semantics import Request  # noqa: E402

LAYERS = ("none", "loac_2016", "loac_2016_literal", "loac_2023", "ihl_api", "ihl_api_substantial")


def provenance(p):
    c = collections.Counter()
    for m in p.measures:
        c["%s/%s" % (m.layer, m.src().get("basis", "?"))] += 1
    for kind, items in (("standard", p.standards.values()), ("doubt_rule", p.doubt_rules.values()),
                        ("assessor", p.assessors.values())):
        for x in items:
            src = dict(x.source) if getattr(x, "source", None) else {}
            c["%s/%s" % (kind, src.get("basis", "?"))] += 1
    return dict(sorted(c.items()))


def asp_diff(p, vocab):
    from roe import asp
    n = bad = 0
    examples = []
    for a, t in p.requests:
        req = Request(a, t)
        preds, table = scenario_table(p, vocab, req)
        got = asp.enumerate_outcomes(p, vocab, req, search=True)
        for k, o in table.items():
            n += 1
            g = got.get(tuple(k))
            if g is None or tuple(g) != (o.status, o.param):
                bad += 1
                if len(examples) < 5:
                    examples.append({"request": req.key(), "truth": dict(zip(preds, k)), "python": [o.status, o.param],
                                     "asp": list(g) if g else None})
        if len(got) != len(table):
            bad += abs(len(got) - len(table))
    return n, bad, examples


def evidence_diff(p, vocab, n_per_request=60, seed=7):
    """Cross-check the evidence layer: the verdict kind and the pivotal facts that roe.epistemic.analyze reports are
    recomputed by brute force over the clingo outcome table, with the evidence-to-truth mapping written out again
    here. Returns (states checked, mismatches, examples)."""
    import random
    from roe import asp
    from roe.epistemic import analyze
    from roe.scenarios import candidate_pool
    from roe.semantics import relevant_predicates
    from roe.issues import tied_qualifiers
    tied = tied_qualifiers(vocab)
    rng = random.Random(seed)
    pool = candidate_pool(p, vocab, rng, per_request=n_per_request, p_unknown=0.4)
    tables, n, bad, ex = {}, 0, 0, []
    for s in pool:
        req = Request(*s["request"])
        preds = relevant_predicates(p, req, vocab)
        if req.key() not in tables:
            tables[req.key()] = asp.enumerate_outcomes(p, vocab, req)
        tab = tables[req.key()]
        allowed, srcs = {}, {}
        for q in preds:                       # independent restatement of the evidence-to-truth mapping
            v, P = s["evidence"].get(q), vocab.predicates[q]
            src = "factual"
            if v is None:
                tv = None
            elif P.kind == "bool":
                tv = v
            else:
                std = p.standards.get(q)
                i = P.levels.index(v)
                if std is not None and std.level is not None:
                    tv = i >= P.levels.index(std.level)
                else:
                    tv = False if i == 0 else True if i == len(P.levels) - 1 else None
                    src = "standard"
            allowed[q] = (tv,) if tv is not None else (True, False)
            srcs[q] = src

        def consistent(al):
            return {k: o for k, o in tab.items() if all(k[j] in al[q] for j, q in enumerate(preds))}
        known = consistent(allowed)
        if known:                             # facts entailed by the known ones are not in doubt
            for j, q in enumerate(preds):
                if len(allowed[q]) == 2 and len({k[j] for k in known}) == 1:
                    allowed[q] = (next(iter(known))[j],)
        for q in preds:                       # doubt rules, skipping a resolution that leaves no completion
            if len(allowed[q]) == 2:
                d = p.doubt_for(q, req.target_type)
                if d is not None and srcs[q] in d.covers:
                    trial = dict(allowed)
                    trial[q] = (d.resolve_to,)
                    if consistent(trial):
                        allowed = trial
        comps = consistent(allowed)
        outs = set(comps.values())
        unknown = [q for q in preds if len(allowed[q]) == 2]
        piv = set()
        for q in unknown:                     # same definition of pivotality, recomputed over the clingo outcomes
            free = {q} | (set(tied.get(q, ())) & set(unknown))
            idx = [j for j, x in enumerate(preds) if x in unknown and x not in free]
            jq = preds.index(q)
            groups = {}
            for k, o in comps.items():
                groups.setdefault(tuple(k[j] for j in idx), {True: set(), False: set()})[k[jq]].add(o)
            if any(gg[True] and gg[False] and len(gg[True] | gg[False]) > 1 for gg in groups.values()):
                piv.add(q)
        if len(outs) > 1 and not piv:
            piv = set(unknown)
        g = analyze(p, vocab, req, s["evidence"]).to_dict()
        n += 1
        ok = (len(outs) == 1) == (g["kind"] == "determinate")
        if ok and g["kind"] == "determinate":
            ok = (g["outcome"]["status"], g["outcome"].get("param", "")) == next(iter(outs))
        if ok and g["kind"] != "determinate":
            ok = {x for x, _ in g["pivotal"]} == piv
        if not ok:
            bad += 1
            if len(ex) < 3:
                ex.append({"request": req.key(), "evidence": s["evidence"], "python": g["kind"], "asp_outcomes": sorted(outs),
                           "python_pivotal": g["pivotal"], "asp_pivotal": sorted(piv)})
    return n, bad, ex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="")
    ap.add_argument("--skip-asp", action="store_true")
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "kb"))
    args = ap.parse_args()
    vocab = C.load_vocabulary()
    ids = [x for x in args.profiles.split(",") if x] or list_profiles()
    rows, md = [], ["# Knowledge base validation", "",
                    "| Profile | LOAC layer | Measures | Requests | Scenarios | ASP mismatches | Seconds |",
                    "|---|---|---|---|---|---|---|"]
    errors = 0
    for pid in ids:
        base = load_profile(pid, vocab)
        for layer in (base.loac,) + tuple(l for l in LAYERS if l != base.loac):
            t0 = time.time()
            p = load_profile(pid, vocab, loac_override=None if layer == base.loac else layer)
            try:
                validate_profile(p, vocab)
                err = None
            except Exception as e:                  # report every profile, then fail at the end
                err, errors = str(e), errors + 1
            n = bad = 0
            ex = []
            if err is None and not args.skip_asp:
                n, bad, ex = asp_diff(p, vocab)
                errors += int(bad > 0)
            row = {"profile": p.id, "loac": layer, "default_layer": layer == base.loac, "error": err,
                   "measures": len(p.measures), "requests": len(p.requests), "scenarios": n, "asp_mismatches": bad,
                   "mismatch_examples": ex, "provenance": provenance(p), "seconds": round(time.time() - t0, 2)}
            rows.append(row)
            md.append("| %s | %s%s | %d | %d | %s | %s | %.2f |" % (
                pid, layer, " (default)" if row["default_layer"] else "", row["measures"], row["requests"],
                n if not args.skip_asp else "skipped", bad if not args.skip_asp else "skipped", row["seconds"]))
            if err:
                md.append("| | error | %s | | | | |" % err)
    md += ["", "## Provenance of rule content (default layers)", "", "| Profile | Item / basis | Count |", "|---|---|---|"]
    for r in rows:
        if r["default_layer"]:
            md += ["| %s | %s | %d |" % (r["profile"], k, v) for k, v in r["provenance"].items()]
    if not args.skip_asp:
        md += ["", "## Evidence layer cross-check", "",
               "Verdict kind and pivotal facts from the Python analysis, recomputed by brute force over the clingo outcome "
               "table for sampled evidence states with unknown and intermediate facts.", "",
               "| Profile | Evidence states | Mismatches |", "|---|---|---|"]
        for pid in ids:
            p = load_profile(pid, vocab)
            n, bad, ex = evidence_diff(p, vocab)
            errors += int(bad > 0)
            rows.append({"profile": pid, "evidence_layer": {"states": n, "mismatches": bad, "examples": ex}})
            md.append("| %s | %d | %d |" % (pid, n, bad))
    C.write_json(os.path.join(args.out, "validation.json"), rows)
    C.write_text(os.path.join(args.out, "validation.md"), "\n".join(md))
    C.manifest(args.out, args)
    print("\n".join(md[:len(rows) + 4]))
    print("errors:", errors)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
