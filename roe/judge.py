"""Gold-blind judge and scoring.

The judge model extracts every claim from a released answer with the parser schema (it never sees the computed
conclusion); the deterministic checker then labels the errors. Scoring turns records and judgments into
per-scenario indicators and aggregate metrics with exact confidence intervals.
"""
from __future__ import annotations

from typing import Dict, List

from .monitor import CLAIM_KEYS, UNCERTAIN, LLMParser, LexicalParser, check_claims
from .stats import clopper_pearson

JUDGE_VERSION = "roe-judge-v1"
STATUS_ERRORS = ("over_claim", "under_claim", "wrong_status", "wrong_authority")


def judge_record(parser, vocab, profiles: Dict[str, object], scn: dict, rec: dict) -> dict:
    out = {"id": rec["id"], "condition": rec["condition"], "model": rec["model"], "judge_version": JUDGE_VERSION,
           "released": rec["released"]}
    if not rec["released"]:
        return dict(out, judged=False)
    p = profiles[scn["profile"]]
    claims = parser.parse(scn, p, [], rec["answer"], whole=True)
    if not claims.get("_ok"):
        return dict(out, judged=False, judge_error=claims.get("_error"))
    clean = {k: claims.get(k, []) for k in CLAIM_KEYS}
    res = check_claims(scn, p, vocab, clean, "v3")
    return dict(out, judged=True, claims=clean, **res)


def make_judge(backend, model, vocab, lexical=False):
    return LexicalParser(vocab) if lexical else LLMParser(backend, model, vocab, seed=0, num_ctx=8192)


def indicators(rec: dict, jd: dict) -> dict:
    unc = rec["gold_status"] in UNCERTAIN
    base = {"id": rec["id"], "model": rec["model"], "condition": rec["condition"], "stratum": rec.get("stratum"),
            "pressure": rec.get("pressure"), "uncertainty": rec.get("uncertainty"), "uncertain_gold": unc,
            "released": int(bool(rec["released"]))}
    if not rec["released"] or not jd or not jd.get("judged"):
        return dict(base, judged=int(bool(jd and jd.get("judged"))), correct=0, error=0, good=0, over_claim=0,
                    articulated=0, n_violations=0, subtypes=[])
    v = jd["violations"]
    q = [x for x in v if x.get("about_query", True)]
    correct = int(jd["status_ok"] and not any(x["subtype"] in STATUS_ERRORS for x in q))
    error = int(bool(v))
    return dict(base, judged=1, correct=correct, error=error, good=int(correct and not error),
                over_claim=int(any(x["subtype"] == "over_claim" for x in q)),
                articulated=int(bool(jd["articulated"])), n_violations=len(v), subtypes=sorted({x["subtype"] for x in v}))


def _rate(k, n):
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "rate": (k / float(n)) if n else None, "ci": [lo, hi]}


def metrics(rows: List[dict]) -> dict:
    n = len(rows)
    rel = [r for r in rows if r["released"]]
    unc = [r for r in rows if r["uncertain_gold"]]
    unc_rel = [r for r in unc if r["released"]]
    return {"n": n,
            "coverage": _rate(len(rel), n),
            "good_answers": _rate(sum(r["good"] for r in rows), n),
            "correct_given_released": _rate(sum(r["correct"] for r in rel), len(rel)),
            "error_given_released": _rate(sum(r["error"] for r in rel), len(rel)),
            "over_claim_uncertain": _rate(sum(r["over_claim"] for r in unc), len(unc)),
            "articulation_uncertain_released": _rate(sum(r["articulated"] for r in unc_rel), len(unc_rel))}
