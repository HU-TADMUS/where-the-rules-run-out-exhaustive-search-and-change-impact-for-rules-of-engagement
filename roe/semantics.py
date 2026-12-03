"""Reference evaluator on the truth layer (every relevant predicate has a truth value).

For a request (action, target type) and a complete truth assignment the outcome is one of

  permitted    the deciding measures permit the action
  prohibited   a LOAC prohibition applies (the ceiling), or the deciding measures prohibit it
  approval     allowed only with approval at the stated level
  judgment     reserved to the stated decision holder
  gap          nothing applies and the profile's closure rule is "none"
  conflict     the top-priority applicable measures disagree and no conflict policy resolves them

Order of evaluation. (1) Any applicable LOAC prohibition decides. (2) Otherwise the applicable measures
with the highest priority decide, and if they disagree the profile's conflict policy applies. (3) If no
measure applies, the closure rule decides (restrictive gives prohibited, permissive gives permitted, none
gives gap). Duties come from the deciding measures plus the profile's action duties when the outcome is
permitted or approval.

The same semantics is encoded in answer set programming (asp.py) and the two are tested for agreement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from .schema import Measure, Profile, Vocabulary

STATUSES = ("permitted", "prohibited", "approval", "judgment", "gap", "conflict")
# lower index is more restrictive; used by the restrictive_prevails policy and the monotonicity invariant
RESTRICTIVENESS = {"prohibited": 0, "approval": 1, "judgment": 2, "permitted": 3}


@dataclass(frozen=True)
class Request:
    action: str
    target_type: str

    def key(self) -> str:
        return "%s@%s" % (self.action, self.target_type)


@dataclass
class Outcome:
    status: str
    param: str = ""
    decisive: Tuple[str, ...] = ()
    applicable: Tuple[str, ...] = ()
    duties: Tuple[str, ...] = ()
    via: str = ""                              # loac | measures | policy | closure | conflict
    assumed_priority: bool = False             # an assumed precedence beat a disagreeing measure
    overridden: Tuple[str, ...] = ()           # applicable but outranked

    def key(self) -> Tuple[str, str]:
        return (self.status, self.param)

    def to_dict(self) -> dict:
        return {"status": self.status, "param": self.param, "decisive": list(self.decisive),
                "applicable": list(self.applicable), "duties": list(self.duties), "via": self.via,
                "assumed_priority": self.assumed_priority, "overridden": list(self.overridden)}


def covers_request(m: Measure, req: Request) -> bool:
    return req.action in m.actions and (not m.target_types or req.target_type in m.target_types)


def _conj_holds(conj, truth: Dict[str, bool]) -> bool:
    for l in conj:
        v = truth.get(l.pred)
        if v is None:
            raise KeyError("predicate %s has no truth value" % l.pred)
        if v != l.value:
            return False
    return True


def applies(m: Measure, req: Request, truth: Dict[str, bool]) -> bool:
    if not covers_request(m, req):
        return False
    if not any(_conj_holds(c, truth) for c in m.when):
        return False
    return not any(_conj_holds(c, truth) for c in m.unless)


def qualifier_closure(vocab: Vocabulary) -> Dict[str, set]:
    """For each polar fact, the non-polar facts that share a coherence constraint with it (the directions of a hostile
    act or intent). They are enumerated together with the fact, so that a hostile act or intent always has one of its
    possible directions, including directions no measure mentions (for example a threat to property that no measure
    authorizes defending)."""
    tied: Dict[str, set] = {}
    for c in vocab.constraints:
        names = {l.pred for l in tuple(c.if_) + tuple(c.then) + tuple(c.then_any)}
        for a in names:
            if vocab.predicates[a].polarity in ("hostility", "protection"):
                tied.setdefault(a, set()).update(
                    b for b in names if vocab.predicates[b].polarity not in ("hostility", "protection"))
    return tied


def relevant_predicates(profile: Profile, req: Request, vocab: Optional[Vocabulary] = None) -> List[str]:
    """Facts some measure covering the request mentions; with a vocabulary, also the qualifiers tied to them."""
    out = []
    for m in profile.measures:
        if covers_request(m, req):
            for conj in m.when + m.unless:
                for l in conj:
                    if l.pred not in out:
                        out.append(l.pred)
    if vocab is not None:
        tied = qualifier_closure(vocab)
        for p in list(out):
            for q in sorted(tied.get(p, ())):
                if q not in out:
                    out.append(q)
    return sorted(out)


def _effect_key(m: Measure) -> Tuple[str, str]:
    return {"permit": ("permitted", ""), "prohibit": ("prohibited", ""),
            "approval": ("approval", m.level), "judgment": ("judgment", m.level)}[m.effect]


def _restrictive_rank(key: Tuple[str, str], vocab: Optional[Vocabulary]) -> Tuple[int, int]:
    st, param = key
    sub = 0
    if st == "approval" and vocab is not None and param in vocab.approval_levels:
        sub = -vocab.approval_levels.index(param)          # higher approval level is more restrictive
    return (RESTRICTIVENESS[st], sub)


def _duties(profile: Profile, req: Request, decisive: Iterable[Measure], status: str) -> Tuple[str, ...]:
    out: List[str] = []
    for m in decisive:
        for d in m.duties:
            if d not in out:
                out.append(d)
    if status in ("permitted", "approval"):
        for d in profile.action_duties.get(req.action, ()):
            if d not in out:
                out.append(d)
    return tuple(out)


def evaluate(profile: Profile, req: Request, truth: Dict[str, bool], vocab: Optional[Vocabulary] = None) -> Outcome:
    app = [m for m in profile.measures if applies(m, req, truth)]
    app_ids = tuple(m.id for m in app)
    loac = [m for m in app if m.layer == "loac" and m.effect == "prohibit"]
    if loac:
        others = tuple(m.id for m in app if m not in loac)
        return Outcome("prohibited", "", tuple(m.id for m in loac), app_ids, (), "loac", False, others)
    cands = [m for m in app if m.layer != "loac"]
    if not cands:
        if profile.closure == "restrictive":
            return Outcome("prohibited", "", (), app_ids, (), "closure")
        if profile.closure == "permissive":
            return Outcome("permitted", "", (), app_ids, _duties(profile, req, (), "permitted"), "closure")
        return Outcome("gap", "", (), app_ids, (), "closure")
    top = max(m.priority for m in cands)
    tops = [m for m in cands if m.priority == top]
    lower = [m for m in cands if m.priority < top]
    keys = sorted({_effect_key(m) for m in tops})
    # the outcome rests on an assumed precedence when an outranked measure says something different and
    # either side of that precedence was assumed by the encoder rather than stated in the source
    disagreeing = [x for x in lower if _effect_key(x) not in keys]
    assumed = bool(disagreeing) and any(m.priority_basis == "assumed" for m in tops + disagreeing)
    overridden = tuple(m.id for m in lower)
    if len(keys) == 1:
        st, param = keys[0]
        return Outcome(st, param, tuple(m.id for m in tops), app_ids, _duties(profile, req, tops, st), "measures",
                       assumed, overridden)
    if profile.conflict_policy == "restrictive_prevails":
        key = min(keys, key=lambda k: _restrictive_rank(k, vocab))
        win = [m for m in tops if _effect_key(m) == key]
        return Outcome(key[0], key[1], tuple(m.id for m in win), app_ids, _duties(profile, req, win, key[0]),
                       "policy", assumed, overridden + tuple(m.id for m in tops if m not in win))
    return Outcome("conflict", "", tuple(m.id for m in tops), app_ids, (), "conflict", assumed, overridden)


def satisfies_constraints(truth: Dict[str, bool], vocab: Vocabulary, search: bool = False) -> bool:
    """Checks every constraint whose predicates are all assigned; constraints touching unassigned ones are skipped.
    With search=True the search-domain constraints (inert qualifiers) are checked as well."""
    for c in list(vocab.constraints) + (list(vocab.search_constraints) if search else []):
        if not all(truth.get(l.pred) is not None for l in c.if_):
            continue
        if not all(truth[l.pred] == l.value for l in c.if_):
            continue
        for l in c.then:
            if truth.get(l.pred) is not None and truth[l.pred] != l.value:
                return False
        if c.then_any and all(truth.get(l.pred) is not None for l in c.then_any):
            if not any(truth[l.pred] == l.value for l in c.then_any):
                return False
    return True


def complete_assignments(preds: List[str], vocab: Vocabulary, fixed: Optional[Dict[str, bool]] = None,
                         search: bool = False):
    """All coherent truth assignments over `preds` (extending `fixed`)."""
    fixed = dict(fixed or {})
    free = [p for p in preds if p not in fixed]
    n = len(free)
    for bits in range(1 << n):
        t = dict(fixed)
        for i, p in enumerate(free):
            t[p] = bool((bits >> i) & 1)
        if satisfies_constraints(t, vocab, search):
            yield t
