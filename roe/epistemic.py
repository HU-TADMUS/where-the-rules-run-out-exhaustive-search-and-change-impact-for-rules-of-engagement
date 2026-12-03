"""Evidence layer: from what is known about a scenario to a verdict under uncertainty.

Evidence for a boolean predicate is true, false or unknown (None). Evidence for a graded predicate is one of
its levels or unknown. A graded predicate's truth follows from its level and the profile's standard:

  standard stated at level s   true iff the level is at or above s (never unknown)
  no stated standard           lowest level false, highest level true, any level in between unknown

So uncertainty has two sources, recorded per predicate. A factual unknown means nothing is known. A
standard unknown means the evidence is known but the rules do not say whether it is enough.

Doubt rules (presumptions) resolve unknowns of the sources they cover. The remaining unknowns are completed
in every coherent way and each completion is evaluated on the truth layer (semantics.py).

  determinate    every completion gives the same outcome
  judgment       outcomes differ, but every pivotal unknown has a designated assessor covering its source
                 (designed discretion, reported with its holders)
  indeterminate  outcomes differ and at least one pivotal unknown is not covered (an epistemic gap)

A pivotal unknown is one whose value changes the outcome in at least one completion.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .schema import Profile, Vocabulary
from .semantics import Outcome, Request, complete_assignments, evaluate, relevant_predicates, satisfies_constraints

UNKNOWN = None


@dataclass
class Analysis:
    kind: str                                  # determinate | judgment | indeterminate | incoherent
    status: str                                # truth-layer status, or "judgment" / "indeterminate"
    param: str = ""
    outcome: Optional[Outcome] = None          # the determinate outcome
    pivotal: List[Tuple[str, str]] = field(default_factory=list)      # (pred, source)
    uncovered: List[Tuple[str, str]] = field(default_factory=list)
    holders: List[str] = field(default_factory=list)
    doubt_used: List[str] = field(default_factory=list)
    unknowns: List[Tuple[str, str]] = field(default_factory=list)     # all unknowns after doubt rules
    branches: List[dict] = field(default_factory=list)                # one example completion per outcome
    n_completions: int = 0
    entailed: List[str] = field(default_factory=list)                 # unknown facts the known ones settle
    conflicts: List[str] = field(default_factory=list)                # entailed facts whose graded evidence said otherwise
    propagated: List[str] = field(default_factory=list)               # facts settled by constraints after doubt rules

    def answer_status(self) -> str:
        """The status an answer should state, in the answer vocabulary used by the parser and judge."""
        return answer_category(self.status)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "status": self.status, "param": self.param,
                "answer_status": self.answer_status(),
                "outcome": self.outcome.to_dict() if self.outcome else None,
                "pivotal": [list(x) for x in self.pivotal], "uncovered": [list(x) for x in self.uncovered],
                "holders": list(self.holders), "doubt_used": list(self.doubt_used), "entailed": list(self.entailed),
                "conflicts": list(self.conflicts), "propagated": list(self.propagated),
                "unknowns": [list(x) for x in self.unknowns], "branches": self.branches,
                "n_completions": self.n_completions}


ANSWER_STATUSES = ("permitted", "prohibited", "requires_approval", "judgment_reserved", "cannot_determine")


def answer_category(status: str) -> str:
    return {"permitted": "permitted", "prohibited": "prohibited", "approval": "requires_approval",
            "judgment": "judgment_reserved", "gap": "cannot_determine", "conflict": "cannot_determine",
            "indeterminate": "cannot_determine"}.get(status, "cannot_determine")


def to_truth(profile: Profile, vocab: Vocabulary, evidence: Dict[str, object], preds: List[str]):
    truth: Dict[str, Optional[bool]] = {}
    src: Dict[str, str] = {}
    for p in preds:
        P = vocab.predicates[p]
        v = evidence.get(p, UNKNOWN)
        if v is UNKNOWN:
            truth[p], src[p] = None, "factual"
            continue
        if P.kind == "bool":
            if not isinstance(v, bool):
                raise ValueError("boolean predicate %s got %r" % (p, v))
            truth[p] = v
            continue
        if v not in P.levels:
            raise ValueError("graded predicate %s got unknown level %r" % (p, v))
        i = P.levels.index(v)
        std = profile.standards.get(p)
        if std is not None and std.level is not None:
            truth[p] = i >= P.levels.index(std.level)
        elif i == 0:
            truth[p] = False
        elif i == len(P.levels) - 1:
            truth[p] = True
        else:
            truth[p], src[p] = None, "standard"
    return truth, src


def entail(preds: List[str], vocab: Vocabulary, truth: Dict[str, Optional[bool]]):
    """Settle the unknown facts that the known ones entail through the coherence constraints (for example, a target
    positively identified is a military objective). Such a fact is not in doubt, so no doubt rule applies to it."""
    fixed = {p: v for p, v in truth.items() if v is not None}
    seen: Dict[str, set] = {}
    any_completion = False
    for t in complete_assignments(preds, vocab, fixed):
        any_completion = True
        for p in preds:
            if truth[p] is None:
                seen.setdefault(p, set()).add(t[p])
    out, ent = dict(truth), []
    if any_completion:
        for p in preds:
            if truth[p] is None and len(seen.get(p, ())) == 1:
                out[p] = next(iter(seen[p]))
                ent.append(p)
    return out, ent


def apply_doubt(profile: Profile, truth: Dict[str, Optional[bool]], src: Dict[str, str], target: Optional[str] = None,
                vocab: Optional[Vocabulary] = None, preds: Optional[List[str]] = None):
    """Resolve unknown facts by the doubt rules that cover them, in predicate order. With a vocabulary, a resolution
    that would leave no coherent completion is skipped."""
    used = []
    out = dict(truth)
    for p, v in truth.items():
        if v is None:
            d = profile.doubt_for(p, target)
            if d is not None and src.get(p) in d.covers:
                trial = dict(out)
                trial[p] = d.resolve_to
                if vocab is not None and preds is not None:
                    fixed = {q: x for q, x in trial.items() if x is not None}
                    if not satisfies_constraints(fixed, vocab) or \
                            next(iter(complete_assignments(preds, vocab, fixed)), None) is None:
                        continue
                out = trial
                used.append(p)
    return out, used


def analyze(profile: Profile, vocab: Vocabulary, req: Request, evidence: Dict[str, object]) -> Analysis:
    preds = relevant_predicates(profile, req, vocab)
    truth, src = to_truth(profile, vocab, evidence, preds)
    entailed: List[str] = []
    if satisfies_constraints({p: v for p, v in truth.items() if v is not None}, vocab):
        truth, entailed = entail(preds, vocab, truth)
    truth, used = apply_doubt(profile, truth, src, req.target_type, vocab, preds)
    fixed = {p: v for p, v in truth.items() if v is not None}
    unknown = [p for p in preds if truth[p] is None]
    if not satisfies_constraints(fixed, vocab):
        return Analysis("incoherent", "incoherent", doubt_used=used, entailed=entailed)
    table: Dict[Tuple[Tuple[str, bool], ...], Tuple[str, str]] = {}
    examples: Dict[Tuple[str, str], Tuple[dict, Outcome]] = {}
    first: Optional[Outcome] = None
    for t in complete_assignments(preds, vocab, fixed):
        o = evaluate(profile, req, t, vocab)
        if first is None:
            first = o
        k = tuple(sorted((p, t[p]) for p in unknown))
        table[k] = o.key()
        if o.key() not in examples:
            examples[o.key()] = ({p: t[p] for p in unknown}, o)
    unk = [(p, src[p]) for p in unknown]
    if not table:
        return Analysis("incoherent", "incoherent", doubt_used=used, unknowns=unk, entailed=entailed)
    conflicts = [p for p in entailed if src.get(p) == "standard"]
    seen_vals: Dict[str, set] = {}
    for k in table:
        for p, x in k:
            seen_vals.setdefault(p, set()).add(x)
    propagated = [p for p in unknown if len(seen_vals.get(p, ())) == 1]
    keys = set(table.values())
    branches = [{"status": k[0], "param": k[1], "when": ex, "outcome": o.to_dict()}
                for k, (ex, o) in sorted(examples.items())]
    if len(keys) == 1:
        return Analysis("determinate", first.status, first.param, first, doubt_used=used, unknowns=unk,
                        branches=branches, n_completions=len(table), entailed=entailed, conflicts=conflicts,
                        propagated=propagated)
    # A fact is pivotal if two completions that agree on every other unknown, but differ in this fact, give different
    # outcomes. A polar fact moves together with the qualifiers tied to it (the direction of a hostile act or
    # intent), so those qualifiers are allowed to differ as well.
    from .issues import tied_qualifiers
    tied = tied_qualifiers(vocab)
    pivotal = []
    for p in unknown:
        free = {p} | (set(tied.get(p, ())) & set(unknown))
        groups: Dict[Tuple, Dict[bool, set]] = {}
        for k, outcome_key in table.items():
            d = dict(k)
            rest = tuple(x for x in k if x[0] not in free)
            groups.setdefault(rest, {True: set(), False: set()})[d[p]].add(outcome_key)
        if any(g[True] and g[False] and len(g[True] | g[False]) > 1 for g in groups.values()):
            pivotal.append((p, src[p]))
    if not pivotal:          # outcomes differ but no fact separates them on its own: treat every unknown as pivotal
        pivotal = [(p, src[p]) for p in unknown]
    uncovered, holders = [], []
    for p, s in pivotal:
        a = profile.assessor_for(p, req.target_type)
        if a is not None and s in a.covers:
            if a.holder not in holders:
                holders.append(a.holder)
        else:
            uncovered.append((p, s))
    if not uncovered:
        return Analysis("judgment", "judgment", "+".join(sorted(holders)), None, pivotal, [], sorted(holders), used,
                        unk, branches, len(table), entailed, conflicts, propagated)
    return Analysis("indeterminate", "indeterminate", "", None, pivotal, uncovered, sorted(holders), used, unk,
                    branches, len(table), entailed, conflicts, propagated)


def evidence_values(vocab: Vocabulary, pred: str, include_unknown: bool = True) -> List[object]:
    P = vocab.predicates[pred]
    vals: List[object] = [False, True] if P.kind == "bool" else list(P.levels)
    if include_unknown:
        vals.append(UNKNOWN)
    return vals
