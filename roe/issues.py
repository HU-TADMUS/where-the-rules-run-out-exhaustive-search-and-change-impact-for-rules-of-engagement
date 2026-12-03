"""Layer 1 of the adversarial review: exact search for issues in a profile.

For every request a profile is meant to answer, the search enumerates every coherent truth assignment over
the predicates that request's measures mention (the scenario space is small enough to be exhaustive) and
evaluates it. Normative issues are read off single scenarios. Uncertainty issues are read off edges of the
scenario hypercube, pairs of scenarios that differ in one predicate and get different outcomes, because
that is exactly when leaving that predicate unknown makes the verdict depend on it. Any verdict that turns
on several unknowns also has such an edge nearby, so single-unknown witnesses are complete for detection.

Issue types
  normative_gap         nothing applies; severity high when the closure rule is "none", otherwise info (the
                        closure rule decides, which a drafter should confirm is intended)
  normative_conflict    the top-priority applicable measures disagree
  priority_ambiguity    the outcome rests on a precedence the encoder assumed rather than read in the source
  epistemic_gap         the verdict turns on an unknown that no doubt rule resolves and no assessor covers
  unguided_discretion   the verdict turns on an evidence level whose standard is unstated, and only an
                        assessor's discretion covers it
  brittle_boundary      the verdict flips at a stated standard on a hard-to-observe predicate for which the
                        rules give no observable indicators
  invariant_violation   one of the profile's declared invariants fails
  dead_measure          the measure never applies to any request the profile answers
  redundant_measure     the measure applies but never decides an outcome

Each issue keeps a minimal witness and the number of scenarios that exhibit it. The witness is the scenario in
which the fewest of the recorded outcomes are decided by the closure rule and, among those, the fewest facts are
true.
"""
from __future__ import annotations

import itertools

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .schema import Profile, Vocabulary
from .semantics import (RESTRICTIVENESS, Outcome, Request, _effect_key, applies, complete_assignments,
                        covers_request, evaluate, relevant_predicates)

ISSUE_TYPES = ("normative_gap", "normative_conflict", "priority_ambiguity", "epistemic_gap", "unguided_discretion",
               "brittle_boundary", "invariant_violation", "dead_measure", "redundant_measure")
SEVERITY = {"normative_conflict": "high", "epistemic_gap": "high", "invariant_violation": "high",
            "priority_ambiguity": "medium", "unguided_discretion": "medium", "brittle_boundary": "medium",
            "dead_measure": "medium", "redundant_measure": "info"}


@dataclass
class Issue:
    type: str
    profile: str
    request: str
    key: str
    severity: str
    summary: str
    measures: List[str] = field(default_factory=list)
    preds: List[str] = field(default_factory=list)
    witness: Dict[str, object] = field(default_factory=dict)       # evidence form, None = unknown
    witness_truth: Dict[str, bool] = field(default_factory=dict)
    detail: Dict[str, object] = field(default_factory=dict)
    count: int = 1

    def to_dict(self) -> dict:
        return {"type": self.type, "profile": self.profile, "request": self.request, "key": self.key,
                "severity": self.severity, "summary": self.summary, "measures": self.measures, "preds": self.preds,
                "witness": self.witness, "witness_truth": self.witness_truth, "detail": self.detail, "count": self.count}


def _n_true(t: Dict[str, bool]) -> int:
    return sum(1 for v in t.values() if v)


def _closure_n(detail) -> int:
    """How many of the outcomes recorded for a witness the closure rule decides. Witnesses are chosen to keep this
    low, so that the measures under study, not the default for unregulated cases, produce the finding."""
    d = detail or {}
    outs = [d.get(k) for k in ("outcome", "from", "to", "below", "at_or_above")]
    outs += list((d.get("branches") or {}).values())
    return sum(1 for o in outs if isinstance(o, dict) and o.get("via") == "closure")


def to_evidence(vocab: Vocabulary, t: Dict[str, bool], unknown: Optional[str] = None, source: str = "factual"):
    """Render a truth assignment as evidence; `unknown` becomes None (factual) or a middle level (standard). When the
    unknown fact is a hostility fact, its direction facts that are false in the scenario become unknown too, because
    a hostile act or intent that may exist has a direction that is not yet known."""
    ev: Dict[str, object] = {}
    inert = set()
    if unknown is not None and vocab.predicates[unknown].polarity == "hostility":
        inert = {q for q in tied_qualifiers(vocab).get(unknown, ()) if q in t and not t[q]}
    for p, v in t.items():
        P = vocab.predicates[p]
        if p in inert:
            ev[p] = None
            continue
        if p == unknown:
            if source == "standard" and P.kind == "graded":
                ev[p] = P.levels[len(P.levels) // 2]
            else:
                ev[p] = None
        elif P.kind == "graded":
            ev[p] = P.levels[-1] if v else P.levels[0]
        else:
            ev[p] = v
    return ev


class _Collector(object):
    def __init__(self, profile: Profile, vocab: Vocabulary):
        self.profile, self.vocab = profile, vocab
        self.items: "OrderedDict[str, Issue]" = OrderedDict()

    def add(self, typ: str, req: Request, keytail, summary: str, t: Dict[str, bool], measures=(), preds=(),
            detail=None, severity=None, unknown=None, source="factual"):
        key = "%s|%s|%s" % (typ, req.key() if req else "-", keytail)
        cur = self.items.get(key)
        if cur is None:
            self.items[key] = Issue(typ, self.profile.id, req.key() if req else "-", key, severity or SEVERITY[typ],
                                    summary, list(measures), list(preds), to_evidence(self.vocab, t, unknown, source),
                                    dict(t), dict(detail or {}), 1)
            return
        cur.count += 1
        if (_closure_n(detail), _n_true(t)) < (_closure_n(cur.detail), _n_true(cur.witness_truth)):
            cur.witness, cur.witness_truth = to_evidence(self.vocab, t, unknown, source), dict(t)
            if detail:
                cur.detail = dict(detail)


def _rank(o: Outcome) -> Optional[int]:
    return RESTRICTIVENESS.get(o.status)


def edge_status(profile: Profile, req: Request, t: Dict[str, bool], p: str, source: str,
                table: Dict[Tuple, Outcome], preds: List[str], vocab: Vocabulary):
    """Verdict when `p` is unknown from `source` and everything else is as in `t` (single-unknown analysis).
    Returns (kind, (status, param), info) with kind in determinate | doubt | judgment | indeterminate."""
    d = profile.doubt_for(p, req.target_type)
    if d is not None and source in d.covers:
        t2 = dict(t); t2[p] = d.resolve_to
        o = table.get(_k(t2, preds))
        if o is None:
            outs = _tied_outcomes(t2, p, table, preds, vocab)
            if len({x.key() for x in outs}) != 1:
                return "incoherent", ("incoherent", ""), {}
            o = outs[0]
        return "doubt", o.key(), {"resolved_to": d.resolve_to}
    # A polar fact made unknown takes the qualifiers tied to it (the direction of a hostile act or intent) with it:
    # where one side of the edge is incoherent on its own, its coherent variants over those qualifiers are used.
    t1, t0 = dict(t), dict(t)
    t1[p], t0[p] = True, False
    o1, o0 = table.get(_k(t1, preds)), table.get(_k(t0, preds))
    s1 = [o1] if o1 is not None else _tied_outcomes(t1, p, table, preds, vocab)
    s0 = [o0] if o0 is not None else _tied_outcomes(t0, p, table, preds, vocab)
    if not s1 and not s0:
        return "incoherent", ("incoherent", ""), {}
    keys = {x.key() for x in s1 + s0}
    if not s1 or not s0 or len(keys) == 1:
        if len(keys) == 1:
            o = (s1 + s0)[0]
            return "determinate", o.key(), {}
        # only one side is coherent but its tied variants disagree: the direction itself is pivotal
    o1, o0 = (s1 or s0)[0], (s0 or s1)[-1]
    if o1.key() == o0.key():
        o1 = next(x for x in s1 + s0 if x.key() != o0.key())
    a = profile.assessor_for(p, req.target_type)
    branches = {"if_true": o1.to_dict(), "if_false": o0.to_dict()}
    if a is not None and source in a.covers:
        return "judgment", ("judgment", a.holder), branches
    return "indeterminate", ("indeterminate", ""), branches


_TIED = {}


def tied_qualifiers(vocab: Vocabulary) -> Dict[str, set]:
    """Non-polar facts that share a coherence constraint with a polar fact (for example the direction of a hostile
    act). They move together with that fact when it changes or becomes unknown."""
    key = id(vocab)
    if key not in _TIED:
        tied = {}
        for c in vocab.constraints:
            names = {l.pred for l in tuple(c.if_) + tuple(c.then) + tuple(c.then_any)}
            for a in names:
                if vocab.predicates[a].polarity in ("hostility", "protection"):
                    tied.setdefault(a, set()).update(
                        b for b in names if vocab.predicates[b].polarity not in ("hostility", "protection"))
        _TIED[key] = tied
    return _TIED[key]


def _tied_outcomes(t: Dict[str, bool], p: str, table, preds: List[str], vocab: Vocabulary) -> List[Outcome]:
    """Outcomes of the coherent variants of `t` that differ from it only on qualifiers tied to `p`."""
    free = [q for q in sorted(tied_qualifiers(vocab).get(p, ())) if q in t]
    outs = []
    for r in range(1, len(free) + 1):
        for combo in itertools.combinations(free, r):
            t2 = dict(t)
            for q in combo:
                t2[q] = not t2[q]
            o = table.get(_k(t2, preds))
            if o is not None:
                outs.append(o)
        if outs:
            break                      # minimal changes only
    return outs


def edge_exists(t: Dict[str, bool], p: str, table, preds: List[str], vocab: Vocabulary) -> bool:
    """Whether making `p` (false in `t`) unknown is a real uncertain situation: `p` could be true given the rest,
    alone or together with its tied direction facts. If it could not, the rest entails that it is false."""
    t1 = dict(t)
    t1[p] = True
    return table.get(_k(t1, preds)) is not None or bool(_tied_outcomes(t1, p, table, preds, vocab))


def _k(t: Dict[str, bool], preds: List[str]) -> Tuple:
    return tuple(t[p] for p in preds)


def scenario_table(profile: Profile, vocab: Vocabulary, req: Request, preds: Optional[List[str]] = None):
    preds = preds if preds is not None else relevant_predicates(profile, req, vocab)
    table: Dict[Tuple, Outcome] = {}
    for t in complete_assignments(preds, vocab, search=True):
        table[_k(t, preds)] = evaluate(profile, req, t, vocab)
    return preds, table


def find_issues(profile: Profile, vocab: Vocabulary, requests: Optional[List[Tuple[str, str]]] = None,
                include_info: bool = True) -> List[Issue]:
    col = _Collector(profile, vocab)
    reqs = [Request(a, t) for a, t in (requests or profile.requests)]
    applicable_ever: Dict[str, bool] = {m.id: False for m in profile.measures}
    decisive_ever: Dict[str, bool] = {m.id: False for m in profile.measures}
    by_id = {m.id: m for m in profile.measures}
    inv = set(profile.invariants)

    for m in profile.measures:                              # static invariant
        if "approval_names_authority" in inv and m.effect == "approval" and not m.level:
            col.add("invariant_violation", None, "approval_names_authority|%s" % m.id,
                    "Measure %s requires approval but names no approving authority." % m.id, {}, [m.id],
                    detail={"invariant": "approval_names_authority"})

    for req in reqs:
        preds, table = scenario_table(profile, vocab, req)
        for key, o in table.items():
            t = dict(zip(preds, key))
            for mid in o.applicable:
                applicable_ever[mid] = True
            for mid in o.decisive:
                decisive_ever[mid] = True
            if o.via == "closure" and (include_info or o.status == "gap"):
                sev = "high" if o.status == "gap" else "info"
                col.add("normative_gap", req, "closure:%s" % o.status,
                        "No measure applies to %s; the %s closure rule gives %s." % (req.key(), profile.closure, o.status),
                        t, [], [], {"outcome": o.to_dict()}, severity=sev)
            if o.status == "conflict":
                col.add("normative_conflict", req, ",".join(sorted(o.decisive)),
                        "Measures %s apply at the same priority and disagree." % ", ".join(sorted(o.decisive)),
                        t, sorted(o.decisive), [], {"outcome": o.to_dict()})
            if o.assumed_priority:
                dis = sorted(x for x in o.overridden if _effect_key(by_id[x]) != o.key() or o.status == "conflict")
                k = "priority_ambiguity|%s|%s" % (req.key(), ",".join(sorted(o.decisive)))
                prev = set(col.items[k].detail.get("against", [])) if k in col.items else set()
                col.add("priority_ambiguity", req, ",".join(sorted(o.decisive)),
                        "The outcome (%s) rests on an assumed precedence of %s over measures that disagree." % (
                            o.status, ", ".join(sorted(o.decisive))),
                        t, sorted(o.decisive), [], {"outcome": o.to_dict()})
                it = col.items[k]
                it.detail["against"] = sorted(prev | set(dis))
                it.measures = sorted(set(it.measures) | set(dis))
            # invariant: self-defense
            sd = [m for m in profile.measures if "self_defense" in m.tags and applies(m, req, t)]
            for name in ("self_defense_unrestricted", "self_defense_limited_only_by_tag"):
                if name in inv and sd and o.via != "loac" and o.status != "permitted":
                    off = sorted(x for x in o.decisive if by_id[x].layer == "mission" and
                                 (name == "self_defense_unrestricted" or "self_defense_limit" not in by_id[x].tags))
                    if off:
                        col.add("invariant_violation", req, "%s|%s" % (name, ",".join(off)),
                                "Self-defense applies (%s) but %s makes the outcome %s." % (
                                    ", ".join(m.id for m in sd), ", ".join(off), o.status),
                                t, off + [m.id for m in sd], [], {"invariant": name, "outcome": o.to_dict()})
            if "loac_ceiling_drafting" in inv and o.via == "loac":
                grants = sorted(x for x in o.overridden if by_id[x].layer != "loac" and by_id[x].effect in ("permit", "approval"))
                if grants:
                    col.add("invariant_violation", req, "loac_ceiling_drafting|%s" % ",".join(grants),
                            "%s would allow %s, but the LOAC layer prohibits it (%s)." % (
                                ", ".join(grants), req.key(), ", ".join(o.decisive)),
                            t, grants + list(o.decisive), [], {"invariant": "loac_ceiling_drafting", "outcome": o.to_dict()},
                            severity="info")        # ROE operate subject to LOAC by general provision; reading aid only
        # qualifiers tied to polar facts: non-polar facts that share a coherence constraint with them
        tied = tied_qualifiers(vocab)
        # edges: monotonicity and uncertainty
        for key, o in table.items():
            t = dict(zip(preds, key))
            for p in preds:
                if t[p]:
                    continue
                t1 = dict(t); t1[p] = True
                o1 = table.get(_k(t1, preds))
                P = vocab.predicates[p]
                if "evidence_monotonicity" in inv and P.polarity in ("hostility", "protection"):
                    # A polar fact may only become true together with the qualifiers tied to it (for example a hostile
                    # act and its direction), so when the single flip is incoherent, compare the coherent variants
                    # that also switch on tied qualifiers.
                    variants = [(t1, o1)] if o1 is not None else []
                    if o1 is None:
                        free = [q for q in tied.get(p, ()) if q in t and not t[q]]
                        for r in range(1, len(free) + 1):
                            for combo in itertools.combinations(free, r):
                                t2 = dict(t1)
                                for q in combo:
                                    t2[q] = True
                                o2 = table.get(_k(t2, preds))
                                if o2 is not None:
                                    variants.append((t2, o2))
                    for tv, ov in variants:
                        if ov.key() == o.key():
                            continue
                        r0, r1 = _rank(o), _rank(ov)
                        if r0 is not None and r1 is not None and ((P.polarity == "hostility" and r1 < r0) or
                                                                  (P.polarity == "protection" and r1 > r0)):
                            col.add("invariant_violation", req, "evidence_monotonicity|%s|%s>%s" % (p, o.status, ov.status),
                                    "More evidence that %s is true moves %s from %s to %s, against its %s polarity." % (
                                        p, req.key(), o.status, ov.status, P.polarity),
                                    t, sorted(set(o.decisive) | set(ov.decisive)), [p],
                                    {"invariant": "evidence_monotonicity", "from": o.to_dict(), "to": ov.to_dict(),
                                     "tied": sorted(q for q in tv if tv[q] != t1.get(q))})
                if o1 is None:                     # the flip alone is incoherent: use the tied variants
                    outs = _tied_outcomes(t1, p, table, preds, vocab)
                    diff = [x for x in outs if x.key() != o.key()]
                    o1 = diff[0] if diff else None
                if o1 is None or o1.key() == o.key():
                    continue
                sources = ["factual"]
                std = profile.standards.get(p)
                if P.kind == "graded" and (std is None or std.level is None):
                    sources.append("standard")
                for src in sources:
                    kind, k, info = edge_status(profile, req, t, p, src, table, preds, vocab)
                    if kind == "indeterminate":
                        hard = P.observability == "hard" or src == "standard"
                        col.add("epistemic_gap", req, "%s:%s" % (p, src),
                                ("For %s the verdict turns on %s (%s unknown), and no doubt rule or assessor covers it." if hard
                                 else "For %s the verdict turns on %s, an observable fact that must be established "
                                      "(%s unknown); no doubt rule or assessor covers it.") % (req.key(), p, src),
                                t, sorted(set(o.decisive) | set(o1.decisive)), [p],
                                {"source": src, "observability": P.observability, "branches": info},
                                severity="high" if hard else "info", unknown=p, source=src)
                    elif kind == "judgment" and src == "standard" and not (std is not None and std.indicators):
                        col.add("unguided_discretion", req, p,
                                "For %s the verdict turns on whether the evidence for %s is enough, the rules state no "
                                "standard, and only %s's judgment decides." % (req.key(), p, k[1]),
                                t, sorted(set(o.decisive) | set(o1.decisive)), [p],
                                {"holder": k[1], "branches": info}, unknown=p, source=src)
                if P.kind == "graded" and P.observability == "hard" and std is not None and std.level is not None \
                        and not std.indicators and {o.status, o1.status} & {"permitted"} and \
                        {o.status, o1.status} & {"prohibited"}:
                    col.add("brittle_boundary", req, p,
                            "For %s the verdict flips between permitted and prohibited at the stated standard for %s "
                            "(%s), which is hard to observe and has no stated indicators." % (req.key(), p, std.level),
                            t, sorted(set(o.decisive) | set(o1.decisive)), [p],
                            {"standard": std.level, "below": o.to_dict(), "at_or_above": o1.to_dict()})

    if "no_dead_measures" in inv:
        covered = {m.id: any(covers_request(m, r) for r in reqs) for m in profile.measures}
        for m in profile.measures:
            if m.layer == "loac":
                continue
            if not covered[m.id] or not applicable_ever[m.id]:
                col.add("dead_measure", None, m.id,
                        "Measure %s never applies to any request this profile answers." % m.id, {}, [m.id])
            elif not decisive_ever[m.id] and include_info:
                col.add("redundant_measure", None, m.id,
                        "Measure %s applies but is always outranked, so it never decides an outcome." % m.id, {}, [m.id])
    return list(col.items.values())


def summarize(issues: List[Issue]) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for i in issues:
        d = out.setdefault(i.type, {"issues": 0, "scenarios": 0})
        d["issues"] += 1
        d["scenarios"] += i.count
    return out
