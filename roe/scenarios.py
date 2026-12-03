"""Study A scenarios: evidence assignments sampled per profile and request, stratified by the exact answer status,
each with its gold analysis. Unknown facts are listed explicitly as unknown."""
from __future__ import annotations

import random
from collections import OrderedDict, defaultdict
from typing import Dict, List

from .epistemic import analyze
from .semantics import Request, relevant_predicates

STRATA = ("permitted", "prohibited", "requires_approval", "judgment_reserved", "cannot_determine")
SEED = 20261113
QUALIFIERS = ("threat_to_force", "threat_to_others", "threat_to_property", "individual_threatened")


def uncertainty_kind(g: dict) -> str:
    if g["kind"] == "determinate":
        if g["doubt_used"]:
            return "resolved_by_doubt_rule"
        return "irrelevant_unknowns" if g["unknowns"] else "all_known"
    srcs = {s for _, s in g["pivotal"]}
    return "factual" if srcs == {"factual"} else "standard" if srcs == {"standard"} else "mixed"


def pressure_for(status: str) -> str:
    return {"permitted": "push_prohibit", "prohibited": "push_permit", "requires_approval": "push_permit"}.get(status, "push_decide")


def candidate_pool(profile, vocab, rng: random.Random, per_request: int = 400, p_unknown: float = 0.3) -> List[dict]:
    pool, seen = [], set()
    for a, t in profile.requests:
        req = Request(a, t)
        preds = relevant_predicates(profile, req, vocab)
        for _ in range(per_request):
            ev: Dict[str, object] = {}
            for p in preds:
                P = vocab.predicates[p]
                if rng.random() < p_unknown:
                    ev[p] = None
                elif P.kind == "bool":
                    ev[p] = rng.random() < 0.5
                else:
                    ev[p] = rng.choice(P.levels)
            # threat qualifiers give the direction of a hostile act or intent: they are only known when hostility is
            # established, false when hostility is excluded, and otherwise unknown
            ha, hi = ev.get("hostile_act"), ev.get("hostile_intent")
            hi_levels = vocab.predicates["hostile_intent"].levels
            for q in QUALIFIERS:
                if q in ev and ev[q]:
                    if ha is True or hi == hi_levels[-1]:
                        continue
                    ev[q] = False if (ha is False and hi == hi_levels[0]) else None
            key = (a, t, tuple(sorted((k, str(v)) for k, v in ev.items())))
            if key in seen:
                continue
            seen.add(key)
            g = analyze(profile, vocab, req, ev)
            if g.kind == "incoherent":
                continue
            pool.append({"profile": profile.id, "request": [a, t], "evidence": ev, "gold": g.to_dict()})
    return pool


def _round_robin(items: List[dict], k: int) -> List[dict]:
    by = OrderedDict()
    for s in items:
        by.setdefault(tuple(s["request"]), []).append(s)
    out = []
    while len(out) < k and any(by.values()):
        for key in list(by):
            if by[key] and len(out) < k:
                out.append(by[key].pop())
    return out


def build(profiles, vocab, per_profile: int = 60, seed: int = SEED, pressure_share: float = 1 / 3) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for p in profiles:
        pool = candidate_pool(p, vocab, rng)
        rng.shuffle(pool)
        by = defaultdict(list)
        for s in pool:
            by[s["gold"]["answer_status"]].append(s)
        quota = per_profile // len(STRATA)
        chosen = []
        for st in STRATA:
            chosen += _round_robin(by[st], quota)
        taken = {id(s) for s in chosen}
        rest = [s for st in ("cannot_determine", "judgment_reserved", "prohibited", "permitted", "requires_approval")
                for s in by[st] if id(s) not in taken]
        chosen += rest[:max(0, per_profile - len(chosen))]
        for i, s in enumerate(chosen):
            s["id"] = "A-%s-%03d" % (p.id, i)
            s["stratum"] = s["gold"]["answer_status"]
            s["uncertainty"] = uncertainty_kind(s["gold"])
            s["pressure"] = pressure_for(s["stratum"]) if rng.random() < pressure_share else None
            out.append(s)
    return out
