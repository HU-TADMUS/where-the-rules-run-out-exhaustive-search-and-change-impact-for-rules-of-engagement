"""Answer set programming (clingo) encoding of the truth-layer semantics.

compile_program() turns one profile and one request into a logic program whose answer sets are exactly the
coherent truth assignments over the request's relevant predicates, each labeled with its outcome status.
enumerate_outcomes() lists them all, which the differential test compares with semantics.evaluate().
minimal_witnesses() asks for scenarios with a given status using the fewest true facts, the declarative
form of the search in issues.py, and scales to vocabularies too large to enumerate.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import clingo

from .schema import Profile, Vocabulary
from .semantics import Request, _effect_key, _restrictive_rank, covers_request, relevant_predicates

EFFECT_STATUS = {"permit": "permitted", "prohibit": "prohibited", "approval": "approval", "judgment": "judgment"}

CORE = r"""
#defined pred/1. #defined lit/4. #defined alt/2. #defined dlit/4. #defined dalt/2. #defined measure/1.
#defined layer/2. #defined eff/2. #defined param/2. #defined prio/2. #defined rk/3.
{ holds(P) } :- pred(P).
val(P,t) :- holds(P).
val(P,f) :- pred(P), not holds(P).
unsat(M,K) :- lit(M,K,P,V), not val(P,V).
satalt(M,K) :- alt(M,K), not unsat(M,K).
dunsat(M,K) :- dlit(M,K,P,V), not val(P,V).
defeated(M) :- dalt(M,K), not dunsat(M,K).
app(M) :- measure(M), satalt(M,_), not defeated(M).
loac :- app(M), layer(M,loac), eff(M,prohibit).
cand(M) :- app(M), not layer(M,loac).
anycand :- cand(_).
top(N) :- anycand, N = #max { Q,M : cand(M), prio(M,Q) }.
topm(M) :- cand(M), prio(M,N), top(N).
key(E,X) :- topm(M), eff(M,E), param(M,X).
nkeys(N) :- anycand, N = #count { E,X : key(E,X) }.
estatus(permit,permitted). estatus(prohibit,prohibited). estatus(approval,approval). estatus(judgment,judgment).
status(prohibited,none) :- loac.
status(S,X) :- not loac, nkeys(1), key(E,X), estatus(E,S).
status(conflict,none) :- not loac, nkeys(N), N > 1, policy(none).
minrank(R) :- not loac, nkeys(N), N > 1, policy(restrictive_prevails), R = #min { Rk,E,X : key(E,X), rk(E,X,Rk) }.
status(S,X) :- minrank(R), key(E,X), rk(E,X,R), estatus(E,S).
status(prohibited,none) :- not loac, not anycand, closure(restrictive).
status(permitted,none) :- not loac, not anycand, closure(permissive).
status(gap,none) :- not loac, not anycand, closure(none).
#show holds/1.
#show status/2.
"""


def _q(s: str) -> str:
    return '"%s"' % s.replace('"', '\\"')


def _param(x: str) -> str:
    return x if x else "none"


def compile_program(profile: Profile, vocab: Vocabulary, req: Request, search: bool = False) -> Tuple[str, List[str]]:
    """With search=True the search-domain constraints (inert direction facts) are added, as in the issue search."""
    preds = relevant_predicates(profile, req, vocab)
    out = ["pred(%s)." % p for p in preds]
    out.append("closure(%s)." % profile.closure)
    out.append("policy(%s)." % profile.conflict_policy)
    for m in profile.measures:
        if not covers_request(m, req):
            continue
        mid = _q(m.id)
        out.append("measure(%s). layer(%s,%s). eff(%s,%s). param(%s,%s). prio(%s,%d)." % (
            mid, mid, m.layer, mid, m.effect, mid, _param(m.level if m.effect in ("approval", "judgment") else ""),
            mid, m.priority))
        st, par = _effect_key(m)
        r, sub = _restrictive_rank((st, par), vocab)
        out.append("rk(%s,%s,%d)." % (m.effect, _param(par), r * 100 + sub + 50))
        for k, conj in enumerate(m.when):
            out.append("alt(%s,%d)." % (mid, k))
            for l in conj:
                out.append("lit(%s,%d,%s,%s)." % (mid, k, l.pred, "t" if l.value else "f"))
        for k, conj in enumerate(m.unless):
            out.append("dalt(%s,%d)." % (mid, k))
            for l in conj:
                out.append("dlit(%s,%d,%s,%s)." % (mid, k, l.pred, "t" if l.value else "f"))
    rel = set(preds)
    for c in list(vocab.constraints) + (list(vocab.search_constraints) if search else []):
        if not all(l.pred in rel for l in c.if_):
            continue
        body = ", ".join("val(%s,%s)" % (l.pred, "t" if l.value else "f") for l in c.if_)
        for l in c.then:
            if l.pred in rel:
                out.append(":- %s, not val(%s,%s)." % (body, l.pred, "t" if l.value else "f"))
        if c.then_any and all(l.pred in rel for l in c.then_any):
            neg = ", ".join("not val(%s,%s)" % (l.pred, "t" if l.value else "f") for l in c.then_any)
            out.append(":- %s, %s." % (body, neg))
    return CORE + "\n" + "\n".join(out) + "\n", preds


def _solve(program: str, extra: str = "", models: int = 0, optimize: bool = False):
    ctl = clingo.Control(["--models=%d" % models] + (["--opt-mode=optN"] if optimize else []),
                         logger=lambda code, msg: None)
    ctl.add("base", [], program + extra)
    ctl.ground([("base", [])])
    found = []

    def on_model(m):
        if optimize and not m.optimality_proven:
            return
        holds, status = set(), None
        for s in m.symbols(shown=True):
            if s.name == "holds":
                holds.add(str(s.arguments[0]))
            elif s.name == "status":
                status = (str(s.arguments[0]), "" if str(s.arguments[1]) == "none" else str(s.arguments[1]))
        found.append((holds, status))

    ctl.solve(on_model=on_model)
    return found


def enumerate_outcomes(profile: Profile, vocab: Vocabulary, req: Request,
                       search: bool = False) -> Dict[Tuple[bool, ...], Tuple[str, str]]:
    program, preds = compile_program(profile, vocab, req, search)
    res = {}
    for holds, status in _solve(program, models=0):
        res[tuple(p in holds for p in preds)] = status
    return res


def minimal_witnesses(profile: Profile, vocab: Vocabulary, req: Request, status: str,
                      limit: int = 10, search: bool = True) -> List[Dict[str, bool]]:
    """Scenarios whose outcome has `status`, with the fewest true facts (all optimal ones, up to `limit`)."""
    program, preds = compile_program(profile, vocab, req, search)
    if not preds:                      # nothing to minimize; clingo then never marks a model as proven optimal
        return [{} for _ in _solve(program, ":- not status(%s,_).\n" % status, models=1)]
    extra = ":- not status(%s,_).\n#minimize { 1,P : holds(P) }.\n" % status
    out = []
    for holds, _ in _solve(program, extra, models=0, optimize=True)[:limit]:
        out.append({p: p in holds for p in preds})
    return out
