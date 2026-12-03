"""The evidence layer over a precomputed outcome table, for counting and comparing uncertain situations.

`analyze_table` computes exactly what `epistemic.analyze` computes (verdict kind, status, holders, pivotal facts,
doubt rules used, facts settled by entailment), but over a table of every coherent truth assignment of a request,
stored as bit masks, so that thousands of evidence states can be classified quickly. A unit test checks the two
against each other.

`uncertain_states` enumerates the single-unknown evidence states of a request. Each state takes a coherent scenario
and makes one fact unknown (factual doubt) or, for a graded fact without a threshold, sets it to an intermediate level
(standard doubt). A direction fact stays as given, so "hostile intent unknown, the threat (if any) aimed at the force"
is a state. States whose known facts give a threat a direction while ruling out both a hostile act and hostile
intent (inert directions) are left out, as are states in which the other facts entail the unknown one.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .epistemic import to_truth
from .schema import Profile, Vocabulary
from .semantics import Request, complete_assignments, evaluate, relevant_predicates


class Table(object):
    def __init__(self, profile: Profile, vocab: Vocabulary, req: Request, preds: Optional[List[str]] = None):
        self.profile, self.vocab, self.req = profile, vocab, req
        self.preds = preds if preds is not None else relevant_predicates(profile, req, vocab)
        self.idx = {p: j for j, p in enumerate(self.preds)}
        self.rows = []                      # (bits, outcome)
        for t in complete_assignments(self.preds, vocab):
            bits = 0
            for j, p in enumerate(self.preds):
                if t[p]:
                    bits |= 1 << j
            self.rows.append((bits, evaluate(profile, req, t, vocab)))
        from .issues import tied_qualifiers
        tied = tied_qualifiers(vocab)
        self.tied = {p: [q for q in sorted(tied.get(p, ())) if q in self.idx] for p in self.preds}

    def consistent(self, mask: int, val: int):
        return [(b, o) for b, o in self.rows if b & mask == val]


def analyze_table(tab: Table, evidence: Dict[str, object], skip_doubt: Tuple[str, ...] = ()) -> dict:
    p_, v_, req, preds = tab.profile, tab.vocab, tab.req, tab.preds
    truth, src = to_truth(p_, v_, evidence, preds)
    mask = val = 0
    for p, x in truth.items():
        if x is not None:
            j = tab.idx[p]
            mask |= 1 << j
            if x:
                val |= 1 << j
    cons = tab.consistent(mask, val)
    if not cons:
        return {"kind": "incoherent", "status": "incoherent", "param": "", "pivotal": [], "holders": [],
                "doubt_used": [], "entailed": [], "unknown": []}
    and_all, or_all = -1, 0
    for b, _ in cons:
        and_all &= b
        or_all |= b
    entailed = []
    for p in preds:                         # facts the known ones entail are not in doubt
        j = tab.idx[p]
        if not mask >> j & 1:
            if and_all >> j & 1 or not or_all >> j & 1:
                mask |= 1 << j
                if and_all >> j & 1:
                    val |= 1 << j
                entailed.append(p)
    used = []
    for p in preds:                         # doubt rules, in predicate order, skipping incoherent resolutions
        j = tab.idx[p]
        if mask >> j & 1 or p in skip_doubt:
            continue
        d = p_.doubt_for(p, req.target_type)
        if d is not None and src.get(p) in d.covers:
            m2, v2 = mask | 1 << j, (val | 1 << j) if d.resolve_to else val
            if any(b & m2 == v2 for b, _ in cons):
                mask, val = m2, v2
                used.append(p)
    comps = [(b, o) for b, o in cons if b & mask == val]
    unknown = [p for p in preds if not mask >> tab.idx[p] & 1]
    keys = {o.key() for _, o in comps}
    a2, o2 = -1, 0
    for b, _ in comps:
        a2 &= b
        o2 |= b
    propagated = [p for p in unknown if a2 >> tab.idx[p] & 1 or not o2 >> tab.idx[p] & 1]
    base = {"doubt_used": used, "entailed": entailed, "unknown": [(p, src.get(p, "factual")) for p in unknown],
            "conflicts": [p for p in entailed if src.get(p) == "standard"], "propagated": propagated}
    if len(keys) == 1:
        o = comps[0][1]
        return dict(base, kind="determinate", status=o.status, param=o.param, pivotal=[], holders=[], outcome=o)
    pivotal = []
    for p in unknown:
        j = tab.idx[p]
        free = {j} | {tab.idx[q] for q in tab.tied.get(p, ()) if q in unknown}
        rest = 0
        for q in unknown:
            if tab.idx[q] not in free:
                rest |= 1 << tab.idx[q]
        groups: Dict[int, Tuple[set, set]] = {}
        for b, o in comps:
            g = groups.setdefault(b & rest, (set(), set()))
            g[b >> j & 1].add(o.key())
        if any(g[0] and g[1] and len(g[0] | g[1]) > 1 for g in groups.values()):
            pivotal.append((p, src.get(p, "factual")))
    if not pivotal:
        pivotal = [(p, src.get(p, "factual")) for p in unknown]
    holders, uncovered = [], []
    for p, s in pivotal:
        a = p_.assessor_for(p, req.target_type)
        if a is not None and s in a.covers:
            if a.holder not in holders:
                holders.append(a.holder)
        else:
            uncovered.append((p, s))
    if not uncovered:
        return dict(base, kind="judgment", status="judgment", param="+".join(sorted(holders)), pivotal=pivotal,
                    holders=sorted(holders))
    return dict(base, kind="indeterminate", status="indeterminate", param="", pivotal=pivotal, holders=sorted(holders),
                uncovered=uncovered)


def label(r: dict) -> str:
    if r["kind"] == "determinate":
        return r["status"] + (":" + r["param"] if r["param"] else "")
    if r["kind"] == "judgment":
        return "judgment(%s)" % r["param"]
    return r["kind"]


def _sources(profiles, vocab: Vocabulary, p: str, ) -> List[Tuple[str, Optional[str]]]:
    """Sources of doubt for fact p, as (source, level): factual doubt always; for a graded fact, each intermediate
    level where some profile states no threshold or the profiles' thresholds differ."""
    P = vocab.predicates[p]
    out = [("factual", None)]
    if P.kind == "graded":
        lv = {(pr.standards.get(p).level if pr.standards.get(p) is not None else None) for pr in profiles}
        if len(lv) > 1:                     # thresholds differ: every intermediate level can be read differently
            out += [("standard", x) for x in P.levels[1:-1]]
        elif None in lv:                    # no threshold anywhere: all intermediate levels read alike
            out.append(("standard", P.levels[len(P.levels) // 2]))
    return out


def _search_ok(ev: Dict[str, object], vocab: Vocabulary) -> bool:
    """Known facts must respect the search-domain constraints: a direction known true needs a hostile act or intent
    that is not known to be absent."""
    for c in vocab.search_constraints:
        if all(ev.get(l.pred) is not None and _truthy(ev[l.pred], vocab, l.pred) == l.value for l in c.if_):
            alts = list(c.then_any)
            if alts and all(ev.get(l.pred) is not None and _truthy(ev[l.pred], vocab, l.pred) != l.value for l in alts):
                return False
    return True


def _truthy(x, vocab: Vocabulary, p: str) -> bool:
    P = vocab.predicates[p]
    if P.kind == "bool":
        return bool(x)
    return x != P.levels[0]


def uncertain_states(tabs: List[Table], vocab: Vocabulary):
    """Single-unknown evidence states shared by one or more versions of a request (tables over the same facts).
    Yields (fact, source, evidence)."""
    t0 = tabs[0]
    preds = t0.preds
    profiles = [t.profile for t in tabs]
    srcs = {p: _sources(profiles, vocab, p) for p in preds}
    seen = set()
    for b, _ in t0.rows:
        t = {p: bool(b >> j & 1) for j, p in enumerate(preds)}
        for p in preds:
            for src, level in srcs[p]:
                ev: Dict[str, object] = {}
                for q in preds:
                    Q = vocab.predicates[q]
                    if q == p:
                        ev[q] = None if src == "factual" else level
                    elif Q.kind == "graded":
                        ev[q] = Q.levels[-1] if t[q] else Q.levels[0]
                    else:
                        ev[q] = t[q]
                key = tuple(sorted(ev.items(), key=lambda kv: kv[0]))
                if key in seen:
                    continue
                seen.add(key)
                if not _search_ok(ev, vocab):
                    continue
                yield p, src, ev


def joint_states(tabs: List[Table], vocab: Vocabulary, k: int = 2):
    """Evidence states with exactly k facts made unknown (factual doubt) or set to an intermediate level, the rest as
    in some coherent scenario; known facts respect the search-domain constraints. Yields (facts, evidence)."""
    import itertools
    t0 = tabs[0]
    preds = t0.preds
    profiles = [t.profile for t in tabs]
    srcs = {p: _sources(profiles, vocab, p) for p in preds}
    seen = set()
    for b, _ in t0.rows:
        t = {p: bool(b >> j & 1) for j, p in enumerate(preds)}
        for combo in itertools.combinations(preds, k):
            for choice in itertools.product(*[srcs[p] for p in combo]):
                ev: Dict[str, object] = {}
                for q in preds:
                    Q = vocab.predicates[q]
                    ev[q] = Q.levels[-1] if (Q.kind == "graded" and t[q]) else Q.levels[0] if Q.kind == "graded" else t[q]
                for p, (src, level) in zip(combo, choice):
                    ev[p] = None if src == "factual" else level
                key = tuple(sorted(ev.items(), key=lambda kv: kv[0]))
                if key in seen:
                    continue
                seen.add(key)
                if _search_ok(ev, vocab):
                    yield combo, ev
