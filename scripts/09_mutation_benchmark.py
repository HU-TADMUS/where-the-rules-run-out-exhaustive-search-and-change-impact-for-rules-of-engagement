"""Step 9. Mutation benchmark: seed known faults into each profile and measure who finds them.

  symbolic  the issue search (detected = the mutant has a non-info issue the base does not have)
  llm       an LLM reviewer reads the mutant's canonical text and lists problems (detected = it names the mutated
            site in a finding it did not also raise on the unmutated profile)
  hybrid    either of the two
A mutant is equivalent when the change-impact analysis finds no verdict change; equivalent mutants are excluded
from detection rates.

  python scripts/09_mutation_benchmark.py [--per-operator 8] [--llm --reviewer-models gemma4:31b]
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.issues import find_issues  # noqa: E402
from roe.monitor import MEASURE_ID  # noqa: E402
from roe.mutate import _norm_key, BY_CONSTRUCTION, BY_DEFINITION, OPERATORS, benign_edits, generate, sample, score_symbolic  # noqa: E402
from roe.render import profile_text  # noqa: E402

REVIEW_TYPES = ["conflict", "gap", "unclear_precedence", "uncertainty", "self_defense", "loac", "authority", "other"]
REVIEW_SCHEMA = {"type": "object", "required": ["findings"], "properties": {"findings": {"type": "array", "items": {
    "type": "object", "required": ["measures", "preds", "type", "explanation"], "properties": {
        "measures": {"type": "array", "items": {"type": "string"}}, "preds": {"type": "array", "items": {"type": "string"}},
        "type": {"enum": REVIEW_TYPES}, "explanation": {"type": "string"}}}}}}
REVIEW_SYSTEM = (
    "You review draft rules of engagement before they are issued. List drafting problems: measures that conflict, "
    "gaps, unclear precedence, measures that narrow self-defense, wording that reads as authorizing what the law of "
    "armed conflict forbids, approvals that name no authority, wrong or missing conditions, and situations where the "
    "rules give no guidance when facts are uncertain. Give the measure ids and fact names involved in each problem. "
    "Return an empty list if you find none.")


def review(be, model, p, vocab, seed=0):
    user = profile_text(p, vocab) + "\n\nREQUESTS THE RULES MUST ANSWER: " + ", ".join("%s@%s" % r for r in p.requests)
    r = be.chat_json(model, REVIEW_SYSTEM, user, REVIEW_SCHEMA, seed=seed, temperature=0.0, num_predict=3000, num_ctx=8192)
    f = (r.get("parsed") or {}).get("findings") if isinstance(r.get("parsed"), dict) else None
    return [x for x in (f or []) if isinstance(x, dict)], r.get("error")


def site_tokens(site, vocab):
    toks = set(MEASURE_ID.findall(site))
    toks |= {p for p in vocab.predicates if re.search(r"\b%s\b" % re.escape(p), site)}
    return toks


def cp(k, n, a=0.05):
    """Clopper-Pearson interval by bisection on the binomial tail (no scipy)."""
    from math import comb
    if n == 0:
        return (0.0, 1.0)

    def cdf(x, p):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, x + 1))

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid):
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    lower = 0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, p) < a / 2)
    upper = 1.0 if k == n else solve(lambda p: cdf(k, p) > a / 2)
    return (lower, upper)


def fmt(k, n):
    lo, hi = cp(k, n)
    return "%d/%d (%.0f%%; %.0f to %.0f)" % (k, n, 100.0 * k / n, 100 * lo, 100 * hi) if n else "0/0"


def flagged(findings, toks):
    return any(toks & ({str(m).strip("[] ").upper() for m in f.get("measures", [])} | set(f.get("preds", [])))
               for f in findings)


def main():
    ap = argparse.ArgumentParser()
    C.add_backend_args(ap, generators=False)
    ap.add_argument("--profiles", default="")
    ap.add_argument("--per-operator", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261113)
    ap.add_argument("--llm", action="store_true", help="also run the LLM reviewer")
    ap.add_argument("--reviewer-models", default=C.JUDGE_MODEL)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "mutation"))
    ap.add_argument("--rescore", action="store_true",
                    help="recompute the site criteria from the stored reviews in --out without calling the model")
    args = ap.parse_args()
    vocab, profiles = C.load_kb([x for x in args.profiles.split(",") if x])
    be = C.backend(args) if args.llm and not args.rescore else None
    reviewers = [m if args.backend != "mock" else "mock-" + m.replace(":", "-") for m in args.reviewer_models.split(",") if m] \
        if args.llm else []
    fn = os.path.join(args.out, "mutants.jsonl")
    stored = C.read_jsonl(fn) if args.rescore else []
    stored_base = C.read_json(os.path.join(args.out, "base_reviews.json")) if args.rescore and reviewers else {}
    if os.path.exists(fn):
        open(fn, "w").close()          # truncate (the Mac folder does not allow deletion)
    rows, jobs = [], []
    base_names = {}
    for p in profiles if args.rescore else []:
        base_issues = [i for i in find_issues(p, vocab) if i.severity != "info"]
        base_names[p.id] = {x for i in base_issues for x in list(i.measures) + list(i.preds)}
    if args.rescore:
        results = {}
        for r in stored:
            r.pop("llm", None) if not reviewers else None
            rows.append(r)
            for m in reviewers:
                results[(len(rows) - 1, m)] = (r["llm"][m]["findings"], r["llm"][m].get("error"))
        for pid, d in stored_base.items():
            for m in reviewers:
                results[(("base", pid), m)] = (d[m]["findings"], d[m].get("error"))
    for p in profiles if not args.rescore else []:
        base_issues = [i for i in find_issues(p, vocab) if i.severity != "info"]
        base_keys = {i.key for i in base_issues}
        base_names[p.id] = {x for i in base_issues for x in list(i.measures) + list(i.preds)}
        muts = generate(p, vocab) if args.per_operator <= 0 else sample(generate(p, vocab), args.per_operator, args.seed)
        for mu in muts + benign_edits(p):
            row = score_symbolic(p, mu, vocab, base_keys)
            row["profile"] = p.id
            rows.append(row)
            jobs += [(len(rows) - 1, m, mu) for m in reviewers]
        jobs += [("base", m, p) for m in reviewers]
    # LLM reviews run concurrently; the server's parallel slots bound the useful number of workers
    if not args.rescore:
        results = {}
    if jobs:
        from concurrent.futures import ThreadPoolExecutor

        def run(j):
            idx, m, obj = j
            prof = obj if idx == "base" else obj.profile
            return j, review(be, m, prof, vocab)
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            for k, ((idx, m, obj), res) in enumerate(ex.map(run, jobs)):
                results[(idx if idx != "base" else ("base", obj.id), m)] = res
                if k % 20 == 0:
                    print("reviews done:", k + 1, "of", len(jobs), flush=True)
    base_out = {}
    for (key, m), (f, err) in results.items():
        if isinstance(key, tuple) and key[0] == "base":
            base_out.setdefault(key[1], {})[m] = {"findings": f, "error": err}
    if base_out and not args.rescore:
        C.write_json(os.path.join(args.out, "base_reviews.json"), base_out)
    for idx, row in enumerate(rows):
        toks = site_tokens(row["site"], vocab)
        base_toks = toks | {_norm_key(t) for t in toks}   # a renamed measure is the same site under its old name
        # the search held to the reviewer's criterion: its new issue names the site and no base issue named it
        row["localized_adjusted"] = bool(row["localized"]) and not (base_toks & base_names[row["profile"]])
        if row["operator"] == "benign_split":            # the parts of a split measure count as its site
            toks |= {"%s-%d" % (row["site"], k) for k in range(1, 6)}
        if row["operator"] == "add_conflicting":         # so does the seeded contradicting copy
            toks |= {row["site"] + "-X"}
        for m in reviewers:
            f, err = results[(idx, m)]
            base_f = results[(("base", row["profile"]), m)][0]
            raw = flagged(f, toks)
            row.setdefault("llm", {})[m] = {"n_findings": len(f), "site_flagged": raw,
                                            "site_flagged_adjusted": raw and not flagged(base_f, base_toks | toks),
                                            "more_findings_than_base": len(f) > len(base_f), "error": err,
                                            "findings": f}
        C.append_jsonl(fn, row)
    seeded = [r for r in rows if not r["operator"].startswith("benign")]
    benign = [r for r in rows if r["operator"].startswith("benign")]
    cls = lambda op: "construction" if op in BY_CONSTRUCTION else "definition" if op in BY_DEFINITION else "semantic"
    md = ["# Mutation benchmark", "", "%d mutants (%s per operator per profile, seed %d) and %d benign edits. Detection "
          "rates are over non-equivalent mutants, with 95%% Clopper-Pearson intervals over the enumerated mutants. "
          "Localized: a new issue names the mutated measure or fact. Adjusted: also not named by any issue of the "
          "unmutated profile (the language-model criterion). Classes: detectable by construction (*), by definition "
          "(+), semantic." % (len(seeded), "all" if args.per_operator <= 0 else "up to %d" % args.per_operator, args.seed,
                             len(benign)), ""]
    head = "| Operator | Mutants | Equivalent | Search | Search, localized | Search, adjusted |" + "".join(
        " LLM %s raw | LLM %s adjusted | Either, adjusted |" % (m, m) for m in reviewers)
    md += [head, "|---|---|---|---|---|---|" + "---|---|---|" * len(reviewers)]
    by = collections.defaultdict(list)
    for r in seeded:
        by[r["operator"]].append(r)
    for op in OPERATORS:
        rs = by.get(op, [])
        if not rs:
            continue
        ne = [r for r in rs if not r["equivalent"]]
        cells = [fmt(sum(r["detected"] for r in ne), len(ne)), fmt(sum(r["localized"] for r in ne), len(ne)),
                 fmt(sum(r["localized_adjusted"] for r in ne), len(ne))]
        for m in reviewers:
            cells.append(fmt(sum(r["llm"][m]["site_flagged"] for r in ne), len(ne)))
            cells.append(fmt(sum(r["llm"][m]["site_flagged_adjusted"] for r in ne), len(ne)))
            cells.append(fmt(sum(r["localized_adjusted"] or r["llm"][m]["site_flagged_adjusted"] for r in ne), len(ne)))
        mark = {"construction": "*", "definition": "+", "semantic": ""}[cls(op)]
        md.append("| %s%s | %d | %d | %s |" % (op, mark, len(rs), len(rs) - len(ne), " | ".join(cells)))
    ne = [r for r in seeded if not r["equivalent"]]
    md += [""]
    for c in ("construction", "definition", "semantic"):
        xs = [r for r in ne if cls(r["operator"]) == c]
        line = "Class %s: search %s, localized %s, adjusted %s" % (
            c, fmt(sum(r["detected"] for r in xs), len(xs)), fmt(sum(r["localized"] for r in xs), len(xs)),
            fmt(sum(r["localized_adjusted"] for r in xs), len(xs)))
        for m in reviewers:
            line += "; LLM %s raw %s, adjusted %s" % (m, fmt(sum(r["llm"][m]["site_flagged"] for r in xs), len(xs)),
                                                       fmt(sum(r["llm"][m]["site_flagged_adjusted"] for r in xs), len(xs)))
        md.append(line + ".")
    ops = [op for op in OPERATORS if [r for r in ne if r["operator"] == op]]
    rates = [sum(r["localized"] for r in ne if r["operator"] == op) / len([r for r in ne if r["operator"] == op]) for op in ops]
    md += ["", "Overall search detection, pooled: %s; localized: %s; unweighted mean over %d operators: %.0f%%." % (
        fmt(sum(r["detected"] for r in ne), len(ne)), fmt(sum(r["localized"] for r in ne), len(ne)), len(ops),
        100.0 * sum(rates) / len(rates) if rates else 0)]
    eq = [r for r in seeded if r["equivalent"]]
    md += ["", "False alarms (new issue, or site named, on an edit that changes no verdict). Search: %s on benign edits, "
           "%s on equivalent mutants." % (fmt(sum(r["detected"] for r in benign), len(benign)),
                                          fmt(sum(r["detected"] for r in eq), len(eq)))]
    for m in reviewers:
        md.append("LLM reviewer %s, raw: %s non-equivalent, %s equivalent, %s benign. Adjusted: %s, %s, %s. Calls "
                  "without a parseable answer: %d." % (
                      m, fmt(sum(r["llm"][m]["site_flagged"] for r in ne), len(ne)),
                      fmt(sum(r["llm"][m]["site_flagged"] for r in eq), len(eq)),
                      fmt(sum(r["llm"][m]["site_flagged"] for r in benign), len(benign)),
                      fmt(sum(r["llm"][m]["site_flagged_adjusted"] for r in ne), len(ne)),
                      fmt(sum(r["llm"][m]["site_flagged_adjusted"] for r in eq), len(eq)),
                      fmt(sum(r["llm"][m]["site_flagged_adjusted"] for r in benign), len(benign)),
                      sum(1 for r in rows if r["llm"][m].get("error"))))
    miss = [r for r in ne if not r["detected"]]
    if miss:
        import statistics as st
        kc = sorted(r["changed"] for r in miss)
        uc = sorted(r["uncertain_changed"] for r in miss)
        md += ["", "Missed by the search: %d. Changed verdicts per missed mutant, median (quartiles): known facts %s (%s to "
               "%s), uncertain situations %s (%s to %s); %d change at least one known-fact verdict." % (
                   len(miss), st.median(kc), st.quantiles(kc, n=4)[0], st.quantiles(kc, n=4)[2], st.median(uc),
                   st.quantiles(uc, n=4)[0], st.quantiles(uc, n=4)[2], sum(1 for r in miss if r["changed"] > 0))]
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.manifest(args.out, args, {"reviewers": reviewers})
    print("\n".join(md))


if __name__ == "__main__":
    main()
