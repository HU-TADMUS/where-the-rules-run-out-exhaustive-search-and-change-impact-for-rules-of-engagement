"""Typed candidate amendments for each issue, verified by rerunning the search and change-impact analysis.

An amendment is a small, typed edit to a profile. For each issue the engine proposes two or three options,
applies each to a copy of the profile, and checks whether the targeted issue closes, which new issues open,
whether the invariants still hold, and how many scenario verdicts move toward permission or toward
prohibition. Amendments are options with verified consequences for a legal reviewer to weigh; nothing here
chooses among them or changes the knowledge base on disk.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Dict, List, Optional

from .impact import compare
from .issues import Issue, find_issues
from .schema import Assessor, DoubtRule, Literal, Profile, Standard, Vocabulary

DESIGNED = (("basis", "designed"), ("doc", "amendment"))


@dataclass
class Amendment:
    kind: str
    description: str
    params: Dict[str, object]
    fn: Callable[[Profile], Profile] = field(repr=False, default=None)

    def apply(self, p: Profile) -> Profile:
        return self.fn(p.copy())


def _set_measure(p: Profile, mid: str, **changes) -> Profile:
    p.measures = [replace(m, **changes) if m.id == mid else m for m in p.measures]
    return p


def add_doubt_rule(pred: str, resolve_to: bool, covers) -> Amendment:
    def f(p):
        cur = p.doubt_rules.get(pred)
        if cur is not None and cur.resolve_to == resolve_to:     # extend an existing presumption, never drop part of it
            cov = tuple(sorted(set(cur.covers) | set(covers)))
            p.doubt_rules[pred] = replace(cur, covers=cov, target_types=(),
                                          covers_by_target=tuple((t, tuple(sorted(set(c) | set(covers))))
                                                                 for t, c in cur.covers_by_target))
        else:
            p.doubt_rules[pred] = DoubtRule(pred, resolve_to, tuple(covers), DESIGNED)
        return p
    return Amendment("add_doubt_rule", "Add a doubt rule: when %s is unknown (%s), treat it as %s." % (
        pred, "/".join(covers), str(resolve_to).lower()), {"pred": pred, "resolve_to": resolve_to, "covers": list(covers)}, f)


def add_assessor(pred: str, holder: str, covers) -> Amendment:
    def f(p):
        p.assessors[pred] = Assessor(pred, holder, tuple(covers), DESIGNED)
        return p
    return Amendment("add_assessor", "Designate %s to decide %s under doubt (%s)." % (holder, pred, "/".join(covers)),
                     {"pred": pred, "holder": holder, "covers": list(covers)}, f)


def set_standard(pred: str, level: Optional[str], indicators: Optional[bool] = None) -> Amendment:
    def f(p):
        cur = p.standards.get(pred)
        ind = cur.indicators if (cur is not None and indicators is None) else bool(indicators)
        p.standards[pred] = Standard(pred, level, ind, DESIGNED)
        return p
    if level is not None and indicators:
        return Amendment("set_standard_with_indicators", "State the evidence standard for %s as '%s', with observable "
                         "indicators." % (pred, level), {"pred": pred, "level": level, "indicators": True}, f)
    if level is None or indicators:
        return Amendment("set_indicators", "State observable indicators for %s (guidance; no change in outcomes)." % pred,
                         {"pred": pred}, f)
    return Amendment("set_standard", "State the evidence standard for %s as '%s'." % (pred, level),
                     {"pred": pred, "level": level}, f)


def set_indicators_only(pred: str) -> Amendment:
    def f(p):
        cur = p.standards.get(pred)
        p.standards[pred] = Standard(pred, cur.level if cur is not None else None, True, DESIGNED)
        return p
    return Amendment("set_indicators", "State a qualitative standard or observable indicators for %s (guidance, no "
                     "threshold; no change in outcomes)." % pred, {"pred": pred}, f)


def set_priority(mid: str, priority: int) -> Amendment:
    return Amendment("set_priority", "State that %s takes precedence at priority %d." % (mid, priority),
                     {"measure": mid, "priority": priority},
                     lambda p: _set_measure(p, mid, priority=priority, priority_basis="stated"))


def confirm_priority(mids: List[str]) -> Amendment:
    def f(p):
        for m in mids:
            _set_measure(p, m, priority_basis="stated")
        return p
    return Amendment("confirm_priority", "Confirm in the text that %s takes precedence as encoded." % ", ".join(mids),
                     {"measures": mids}, f)


def add_exception(mid: str, conjs: List[Dict[str, bool]]) -> Amendment:
    def f(p):
        m = p.measure(mid)
        extra = tuple(tuple(sorted((Literal(k, v) for k, v in c.items()), key=lambda l: (l.pred, l.value))) for c in conjs)
        return _set_measure(p, mid, unless=m.unless + extra)
    return Amendment("add_exception", "Add an exception to %s: %s." % (mid, " or ".join(
        " and ".join("%s=%s" % (k, str(v).lower()) for k, v in c.items()) for c in conjs)),
        {"measure": mid, "unless": conjs}, f)


def subject_to_loac(mid: str, loac_measures) -> Amendment:
    """Make a measure expressly subject to the LOAC layer: one exception per situation in which a LOAC
    prohibition covering the same request applies (its condition and the negation of its own exceptions)."""
    import itertools
    conjs = []
    for lm in loac_measures:
        neg = [[(l.pred, not l.value) for l in c] for c in lm.unless if c]
        for c in lm.when:
            for choice in (itertools.product(*neg) if neg else [()]):
                d = {l.pred: l.value for l in c}
                ok = True
                for k, v in choice:
                    if d.get(k, v) != v:
                        ok = False
                    d[k] = v
                if ok and d and d not in conjs:
                    conjs.append(d)
    base = add_exception(mid, conjs)
    return Amendment("subject_to_loac", "Make %s expressly subject to %s." % (mid, ", ".join(m.id for m in loac_measures)),
                     {"measure": mid, "unless": conjs}, base.fn)


def narrow_measure(mid: str, pred: str, value: bool) -> Amendment:
    def f(p):
        m = p.measure(mid)
        when = tuple(tuple(sorted(set(c) | {Literal(pred, value)}, key=lambda l: (l.pred, l.value))) for c in m.when)
        return _set_measure(p, mid, when=when)
    return Amendment("narrow_measure", "Narrow %s to cases where %s is %s." % (mid, pred, str(value).lower()),
                     {"measure": mid, "pred": pred, "value": value}, f)


def remove_measure(mid: str) -> Amendment:
    def f(p):
        p.measures = [m for m in p.measures if m.id != mid]
        return p
    return Amendment("remove_measure", "Remove %s." % mid, {"measure": mid}, f)


def set_closure(closure: str) -> Amendment:
    def f(p):
        p.closure = closure
        return p
    return Amendment("set_closure", "State that silence means %s (closure rule '%s')." % (
        {"restrictive": "no authority", "permissive": "authority subject to law"}.get(closure, closure), closure),
        {"closure": closure}, f)


def set_level(mid: str, level: str) -> Amendment:
    return Amendment("name_authority", "Name %s as the approving authority for %s." % (level, mid),
                     {"measure": mid, "level": level}, lambda p: _set_measure(p, mid, level=level))


def candidates(issue: Issue, profile: Profile, vocab: Vocabulary) -> List[Amendment]:
    t, out = issue.type, []
    by_id = {m.id: m for m in profile.measures}
    if t in ("epistemic_gap", "unguided_discretion"):
        p = issue.preds[0]
        P = vocab.predicates[p]
        src = issue.detail.get("source", "standard" if t == "unguided_discretion" else "factual")
        if P.polarity == "hostility":
            out.append(add_doubt_rule(p, False, [src]))
        elif P.polarity == "protection":
            out.append(add_doubt_rule(p, True, [src]))
        else:
            out += [add_doubt_rule(p, False, [src]), add_doubt_rule(p, True, [src])]
        if t == "unguided_discretion":             # a qualitative standard is a standard (no threshold needed)
            out.insert(0, set_indicators_only(p))
        if t == "epistemic_gap":
            holder = next(iter(sorted({a.holder for a in profile.assessors.values()})), "on_scene_commander")
            out.append(add_assessor(p, holder, [src]))
        if P.kind == "graded" and src == "standard":
            out += [set_standard(p, lvl) for lvl in P.levels[1:-1]]
            out += [set_standard(p, lvl, indicators=True) for lvl in P.levels[1:-1]]
    elif t == "normative_conflict":
        top = max(by_id[m].priority for m in issue.measures)
        out += [set_priority(m, top + 1) for m in issue.measures]
        out.append(Amendment("set_conflict_policy", "Resolve same-priority conflicts in favor of the more restrictive measure.",
                             {"conflict_policy": "restrictive_prevails"},
                             lambda p: (setattr(p, "conflict_policy", "restrictive_prevails"), p)[1]))
    elif t == "priority_ambiguity":
        dec = [m for m in issue.measures if m not in issue.detail.get("against", [])]
        against = issue.detail.get("against", [])
        out.append(confirm_priority(sorted(set(issue.measures))))
        if against and dec:
            hi = max(by_id[m].priority for m in against)
            out += [set_priority(m, hi - 1) for m in dec if m in by_id]
    elif t == "normative_gap":
        out += [set_closure(c) for c in ("restrictive", "permissive") if c != profile.closure]
    elif t == "invariant_violation":
        inv = issue.detail.get("invariant")
        if inv in ("self_defense_unrestricted", "self_defense_limited_only_by_tag"):
            sd = [m for m in profile.measures if "self_defense" in m.tags]
            conjs = []
            for m in sd:
                for c in m.when:
                    d = {l.pred: l.value for l in c}
                    if d not in conjs:
                        conjs.append(d)
            for mid in issue.measures:
                if mid in by_id and by_id[mid].layer == "mission":
                    out.append(add_exception(mid, conjs))
                    out.append(set_priority(mid, min(m.priority for m in sd) - 1))
        elif inv == "loac_ceiling_drafting":
            loac = [by_id[m] for m in issue.measures if m in by_id and by_id[m].layer == "loac"]
            grants = [m for m in issue.measures if m in by_id and by_id[m].layer != "loac"]
            a, t = issue.request.split("@")
            for g in grants:
                gm = by_id[g]
                gt = set(gm.target_types or vocab.target_types)
                # an exception applies to every action and target of the measure, so only LOAC prohibitions that
                # cover all of them can be copied; otherwise the fix needs the measure split by action
                every = [m for m in profile.measures if m.layer == "loac" and m.effect == "prohibit"
                         and set(gm.actions) <= set(m.actions) and gt <= set(m.target_types or vocab.target_types)]
                if every:
                    out.append(subject_to_loac(g, every))
            for lm in loac:
                for conj in lm.when:
                    if len(conj) == 1:
                        l = conj[0]
                        out += [narrow_measure(g, l.pred, not l.value) for g in grants]
        elif inv == "approval_names_authority":
            out += [set_level(issue.measures[0], lvl) for lvl in vocab.approval_levels]
        elif inv == "evidence_monotonicity":
            p = issue.preds[0]
            to_dec = issue.detail.get("to", {}).get("decisive", [])
            val = vocab.predicates[p].polarity == "hostility"
            out += [add_exception(m, [{p: val}]) for m in to_dec if m in by_id and by_id[m].layer != "loac"]
    elif t in ("dead_measure", "redundant_measure"):
        out.append(remove_measure(issue.measures[0]))
    elif t == "brittle_boundary":
        out.append(set_indicators_only(issue.preds[0]))
    return out


_RANK = (("prohibited", 0), ("approval", 1), ("judgment", 2), ("indeterminate", 2), ("permitted", 3))


def _label_rank(label: str):
    for k, r in _RANK:
        if label.startswith(k):
            return r
    return None


def loosening_moves(rep: dict) -> int:
    """Verdicts, known-fact or uncertain, that an amendment moves toward permission. Such options need legal
    review before they count as fixes; the engine does not judge admissibility."""
    n = rep["directions"].get("toward_permission", 0)
    for mv, c in rep.get("uncertainty_moves", {}).items():
        a, _, b = mv.rpartition(": ")[2].partition(" -> ")
        ra, rb = _label_rank(a), _label_rank(b)
        if ra is not None and rb is not None and rb > ra:
            n += c
    return n


def verify(issue: Issue, amendment: Amendment, profile: Profile, vocab: Vocabulary) -> dict:
    amended = amendment.apply(profile)
    rep = compare(profile, amended, vocab)
    new = [i for i in rep["new_issues"] if i["severity"] != "info"]
    closes = issue.key not in {i.key for i in find_issues(amended, vocab)}
    return {"amendment": amendment.kind, "description": amendment.description, "params": amendment.params,
            "closes_issue": closes, "new_issues": [{"type": i["type"], "request": i["request"], "summary": i["summary"]} for i in new],
            "n_new_issues": len(new), "n_closed_issues": len(rep["closed_issues"]),
            "changed_scenarios": rep["changed"], "uncertain_changed": rep["uncertain_changed"],
            "directions": rep["directions"], "truth_moves": rep["truth_moves"],
            "loosening_moves": loosening_moves(rep)}


def propose(issue: Issue, profile: Profile, vocab: Vocabulary, max_options: int = 4) -> List[dict]:
    return [verify(issue, a, profile, vocab) for a in candidates(issue, profile, vocab)[:max_options]]
