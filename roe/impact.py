"""Change-impact analysis between two versions of a profile (in the manner of Margrave for access policies).

compare(a, b) evaluates both versions on every coherent scenario over the union of their relevant predicates
and reports how outcomes move, how single-unknown (uncertain) verdicts move, and which issues the change
opens or closes. It serves three purposes: verifying candidate amendments, scoring mutants in the seeded
defect benchmark, and characterizing a real doctrinal update such as the July 2023 Law of War Manual change.
"""
from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional, Tuple

from .evidence_table import Table, analyze_table, label, uncertain_states
from .issues import edge_status, find_issues, scenario_table, edge_exists
from .schema import Profile, Vocabulary
from .semantics import RESTRICTIVENESS, Request, relevant_predicates


def _direction(ka: Tuple[str, str], kb: Tuple[str, str]) -> str:
    ra, rb = RESTRICTIVENESS.get(ka[0]), RESTRICTIVENESS.get(kb[0])
    if ka == kb:
        return "same"
    if ra is None or rb is None:
        return "other"
    if rb > ra:
        return "toward_permission"
    if rb < ra:
        return "toward_prohibition"
    return "other"


def _label(st) -> str:
    kind, key = st[0], st[1]
    if kind in ("determinate", "doubt"):
        return key[0] + (":" + key[1] if key[1] else "")
    if kind == "judgment":
        return "judgment(%s)" % key[1]
    return kind


def _truth_at(profile: Profile, vocab: Vocabulary, p: str, level: str):
    P = vocab.predicates[p]
    i = P.levels.index(level)
    std = profile.standards.get(p)
    if std is not None and std.level is not None:
        return i >= P.levels.index(std.level)
    if i == 0:
        return False
    if i == len(P.levels) - 1:
        return True
    return None


def _sources(profile: Profile, vocab: Vocabulary, p: str) -> List[str]:
    P = vocab.predicates[p]
    std = profile.standards.get(p)
    out = ["factual"]
    if P.kind == "graded" and (std is None or std.level is None):
        out.append("standard")
    return out


def compare(a: Profile, b: Profile, vocab: Vocabulary, requests: Optional[List[Tuple[str, str]]] = None,
            with_issues: bool = True, examples: int = 3) -> dict:
    reqs = requests or sorted(set(map(tuple, a.requests)) | set(map(tuple, b.requests)))
    truth_moves: Counter = Counter()
    unc_moves: Counter = Counter()
    directions: Counter = Counter()
    per_request: Dict[str, dict] = {}
    ex: Dict[str, list] = {}
    n_truth = n_unc = 0
    for act, tt in reqs:
        req = Request(act, tt)
        preds = sorted(set(relevant_predicates(a, req, vocab)) | set(relevant_predicates(b, req, vocab)))
        _, ta = scenario_table(a, vocab, req, preds)
        _, tb = scenario_table(b, vocab, req, preds)
        changed = 0
        for k, oa in ta.items():
            ob = tb[k]
            n_truth += 1
            if oa.key() != ob.key():
                changed += 1
                mv = "%s:%s -> %s:%s" % (oa.status, oa.param, ob.status, ob.param)
                truth_moves[mv] += 1
                directions[_direction(oa.key(), ob.key())] += 1
                if len(ex.setdefault(mv, [])) < examples:
                    ex[mv].append({"request": req.key(), "truth": dict(zip(preds, k)), "from": oa.to_dict(), "to": ob.to_dict()})
        # uncertain situations: single-unknown evidence states (directions given), classified by the evidence layer
        unc_changed = 0
        xa, xb = Table(a, vocab, req, preds), Table(b, vocab, req, preds)
        for p, src, ev in uncertain_states([xa, xb], vocab):
            ra, rb = analyze_table(xa, ev), analyze_table(xb, ev)
            if p in ra["entailed"] and p in rb["entailed"]:
                continue                    # the other facts settle p; not an uncertain situation
            n_unc += 1
            la, lb = label(ra), label(rb)
            if la != lb:
                unc_changed += 1
                what = "%s unknown (factual)" % p if src == "factual" else "%s at evidence level %s" % (p, ev[p])
                unc_moves["%s: %s -> %s" % (what, la, lb)] += 1
        per_request[req.key()] = {"scenarios": len(ta), "changed": changed, "uncertain_changed": unc_changed}
    out = {"a": a.id, "b": b.id, "scenarios": n_truth, "uncertain_scenarios": n_unc,
           "changed": sum(truth_moves.values()), "uncertain_changed": sum(unc_moves.values()),
           "directions": dict(directions), "truth_moves": dict(truth_moves.most_common()),
           "uncertainty_moves": dict(unc_moves.most_common()), "per_request": per_request, "examples": ex}
    if with_issues:
        ia = {i.key: i for i in find_issues(a, vocab, reqs)}
        ib = {i.key: i for i in find_issues(b, vocab, reqs)}
        out["new_issues"] = [ib[k].to_dict() for k in ib if k not in ia]
        out["closed_issues"] = [ia[k].to_dict() for k in ia if k not in ib]
        out["persisting_issues"] = sorted(k for k in ia if k in ib)
    return out


def identical(report: dict) -> bool:
    return report["changed"] == 0 and report["uncertain_changed"] == 0


def compare_joint(a: Profile, b: Profile, vocab: Vocabulary, k: int = 2,
                  requests: Optional[List[Tuple[str, str]]] = None) -> dict:
    """Verdict changes between two versions over evidence states with k unknown or inconclusive facts at once."""
    from .evidence_table import joint_states
    reqs = requests or sorted(set(map(tuple, a.requests)) | set(map(tuple, b.requests)))
    n = changed = 0
    moves: Counter = Counter()
    for act, tt in reqs:
        req = Request(act, tt)
        preds = sorted(set(relevant_predicates(a, req, vocab)) | set(relevant_predicates(b, req, vocab)))
        xa, xb = Table(a, vocab, req, preds), Table(b, vocab, req, preds)
        for combo, ev in joint_states([xa, xb], vocab, k):
            ra, rb = analyze_table(xa, ev), analyze_table(xb, ev)
            if all(p in ra["entailed"] and p in rb["entailed"] for p in combo):
                continue
            n += 1
            la, lb = label(ra), label(rb)
            if la != lb:
                changed += 1
                moves["%s unknown: %s -> %s" % ("+".join(combo), la, lb)] += 1
    return {"a": a.id, "b": b.id, "k": k, "states": n, "changed": changed, "moves": dict(moves.most_common())}
