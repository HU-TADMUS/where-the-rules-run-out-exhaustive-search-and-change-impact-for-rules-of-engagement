"""Seeded-defect (mutation) benchmark for the adversarial review.

Each operator mirrors a drafting error and is applied at one site of a profile, giving a mutant whose
defect is known. A reviewer detects a mutant when it reports an issue that the unmutated profile does not
have. Mutants that change no outcome and no uncertain verdict are equivalent and leave the denominator,
as in software mutation testing.

Operators
  drop_exception     remove one defeater (unless) of a measure
  flip_effect        permit <-> prohibit
  drop_condition     remove one literal from one condition (broadens the measure)
  add_condition      add one literal to one condition (narrows the measure)
  swap_priority      swap the priorities of two measures with different effects on a shared request
  delete_doubt_rule  remove a doubt rule
  delete_assessor    remove an assessor
  shift_standard     move a stated evidence standard one level up or down
  drop_standard      make a stated evidence standard unstated
  remove_authority   blank the approving authority of an approval measure
  add_conflicting    add a copy of a measure with the opposite effect at the same priority
  remove_measure     delete a measure
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, replace
from typing import Dict, List, Optional

from .impact import compare, identical
from .issues import find_issues
from .schema import Literal, Profile, Standard, Vocabulary
from .semantics import covers_request, relevant_predicates, Request

OPERATORS = ("drop_exception", "flip_effect", "drop_condition", "add_condition", "swap_priority", "delete_doubt_rule",
             "delete_assessor", "shift_standard", "drop_standard", "remove_authority", "add_conflicting", "remove_measure")
FLIP = {"permit": "prohibit", "prohibit": "permit"}


@dataclass
class Mutant:
    id: str
    operator: str
    site: str
    description: str
    profile: Profile


def _mut(p: Profile, measures=None, **attrs) -> Profile:
    q = p.copy()
    if measures is not None:
        q.measures = measures
    for k, v in attrs.items():
        setattr(q, k, v)
    return q


def _editable(p: Profile):
    return [m for m in p.measures if m.layer != "loac"]


def generate(p: Profile, vocab: Vocabulary) -> List[Mutant]:
    out: List[Mutant] = []
    ms = p.measures

    def add(op, site, desc, q):
        out.append(Mutant("%s:%s:%s" % (p.id, op, site), op, site, desc, q))

    for m in _editable(p):
        for k in range(len(m.unless)):
            q = [replace(x, unless=x.unless[:k] + x.unless[k + 1:]) if x is m else x for x in ms]
            add("drop_exception", "%s#%d" % (m.id, k), "Exception %d of %s removed." % (k, m.id), _mut(p, q))
        if m.effect in FLIP:
            q = [replace(x, effect=FLIP[x.effect]) if x is m else x for x in ms]
            add("flip_effect", m.id, "%s now says %s." % (m.id, FLIP[m.effect]), _mut(p, q))
        for ci, conj in enumerate(m.when):
            for li in range(len(conj)):
                nc = conj[:li] + conj[li + 1:]
                q = [replace(x, when=x.when[:ci] + (nc,) + x.when[ci + 1:]) if x is m else x for x in ms]
                add("drop_condition", "%s#%d.%s" % (m.id, ci, conj[li].pred),
                    "Condition %s=%s dropped from %s." % (conj[li].pred, conj[li].value, m.id), _mut(p, q))
        rel = set()
        for a, t in p.requests:
            if covers_request(m, Request(a, t)):
                rel |= set(relevant_predicates(p, Request(a, t), vocab))
        for ci, conj in enumerate(m.when):
            used = {l.pred for l in conj}
            for pr in sorted(rel - used):
                for val in (True, False):
                    nc = tuple(sorted(conj + (Literal(pr, val),), key=lambda l: (l.pred, l.value)))
                    q = [replace(x, when=x.when[:ci] + (nc,) + x.when[ci + 1:]) if x is m else x for x in ms]
                    add("add_condition", "%s#%d+%s=%s" % (m.id, ci, pr, val),
                        "Condition %s=%s added to %s." % (pr, val, m.id), _mut(p, q))
        if m.effect == "approval":
            q = [replace(x, level="") if x is m else x for x in ms]
            add("remove_authority", m.id, "Approving authority of %s removed." % m.id, _mut(p, q))
        if m.effect in FLIP:
            clone = replace(m, id=m.id + "-X", effect=FLIP[m.effect], text="(seeded) " + m.text)
            add("add_conflicting", m.id, "A measure contradicting %s added at the same priority." % m.id,
                _mut(p, list(ms) + [clone]))
        add("remove_measure", m.id, "%s removed." % m.id, _mut(p, [x for x in ms if x is not m]))
    ed = _editable(p)
    for i, a in enumerate(ed):
        for b in ed[i + 1:]:
            if a.priority == b.priority or a.effect == b.effect:
                continue
            if not any(covers_request(a, Request(x, y)) and covers_request(b, Request(x, y)) for x, y in p.requests):
                continue
            q = [replace(x, priority=b.priority) if x is a else replace(x, priority=a.priority) if x is b else x for x in ms]
            add("swap_priority", "%s<->%s" % (a.id, b.id), "Priorities of %s and %s swapped." % (a.id, b.id), _mut(p, q))
    for pr in sorted(p.doubt_rules):
        d = dict(p.doubt_rules); del d[pr]
        add("delete_doubt_rule", pr, "Doubt rule for %s removed." % pr, _mut(p, doubt_rules=d))
    for pr in sorted(p.assessors):
        d = dict(p.assessors); del d[pr]
        add("delete_assessor", pr, "Assessor for %s removed." % pr, _mut(p, assessors=d))
    for pr, s in sorted(p.standards.items()):
        if s.level is None:
            continue
        levels = vocab.predicates[pr].levels
        i = levels.index(s.level)
        for j in (i - 1, i + 1):
            if 0 < j < len(levels):
                d = dict(p.standards); d[pr] = Standard(pr, levels[j], s.indicators, s.source)
                add("shift_standard", "%s:%s" % (pr, levels[j]), "Standard for %s moved to %s." % (pr, levels[j]),
                    _mut(p, standards=d))
        d = dict(p.standards); d[pr] = Standard(pr, None, s.indicators, s.source)
        add("drop_standard", pr, "Standard for %s made unstated." % pr, _mut(p, standards=d))
    return out


BY_CONSTRUCTION = ("add_conflicting", "remove_authority")   # the search checks for exactly this defect
BY_DEFINITION = ("delete_doubt_rule", "delete_assessor", "drop_standard")   # removes what defines an issue type
REWORD = (("is permitted", "is authorized"), ("is prohibited", "is not permitted"), ("may ", "is allowed to "),
          ("permitted", "authorized"), ("shall not", "must not"))


def _reword(text: str) -> str:
    out = text
    for a, b in REWORD:
        if a in out:
            return out.replace(a, b, 1)
    return "As stated: " + out


def benign_edits(p: Profile) -> List[Mutant]:
    """Edits that preserve every verdict, for measuring false alarms: the measure list reversed; each measure with
    several alternative conditions split into one measure per alternative (same effect, priority and text); each
    editable measure renamed; and each editable measure's text reworded without changing its meaning."""
    out = [Mutant("%s:benign_reorder:all" % p.id, "benign_reorder", "all", "Measures listed in reverse order.",
                  _mut(p, list(reversed(p.measures))))]
    for m in _editable(p):
        q = [replace(x, id=m.id + "-R") if x is m else x for x in p.measures]
        out.append(Mutant("%s:benign_rename:%s" % (p.id, m.id), "benign_rename", m.id + "-R",
                          "%s renamed %s-R." % (m.id, m.id), _mut(p, q)))
        q = [replace(x, text=_reword(x.text)) if x is m else x for x in p.measures]
        out.append(Mutant("%s:benign_reword:%s" % (p.id, m.id), "benign_reword", m.id,
                          "Text of %s reworded without changing its meaning." % m.id, _mut(p, q)))
    for m in _editable(p):
        if len(m.when) < 2:
            continue
        parts = [replace(m, id="%s-%d" % (m.id, k + 1), when=(c,)) for k, c in enumerate(m.when)]
        q = []
        for x in p.measures:
            q += parts if x is m else [x]
        out.append(Mutant("%s:benign_split:%s" % (p.id, m.id), "benign_split", m.id,
                          "%s split into one measure per alternative condition." % m.id, _mut(p, q)))
    return out


def sample(mutants: List[Mutant], per_operator: int, seed: int = 20261113) -> List[Mutant]:
    rng = random.Random(seed)
    by: Dict[str, List[Mutant]] = {}
    for m in mutants:
        by.setdefault(m.operator, []).append(m)
    out = []
    for op in OPERATORS:
        xs = by.get(op, [])
        out += xs if len(xs) <= per_operator else rng.sample(xs, per_operator)
    return out


def _norm_key(k: str) -> str:
    return re.sub(r"(-[12R])\b", "", k)


def site_names(site: str, vocab: Vocabulary) -> set:
    """Measure ids and fact names that a mutation site mentions."""
    toks = set(re.findall(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", site))
    toks |= {p for p in vocab.predicates if re.search(r"\b%s\b" % re.escape(p), site)}
    return toks


def score_symbolic(base: Profile, mutant: Mutant, vocab: Vocabulary, base_keys: Optional[set] = None) -> dict:
    """Detection by the exact search: any non-info issue present in the mutant but not in the base profile.
    Localized detection also requires one such issue to name the mutated site (a measure id or a fact), the same
    criterion the LLM reviewer is held to."""
    rep = compare(base, mutant.profile, vocab, with_issues=False)
    equivalent = identical(rep)
    if base_keys is None:
        base_keys = {i.key for i in find_issues(base, vocab)}
    base_n = {_norm_key(k) for k in base_keys}
    new = [i for i in find_issues(mutant.profile, vocab) if _norm_key(i.key) not in base_n and i.severity != "info"]
    toks = site_names(mutant.site, vocab)
    loc = any(toks & ({x.replace("-X", "") for x in i.measures} | set(i.measures) | set(i.preds)) for i in new)
    return {"id": mutant.id, "operator": mutant.operator, "site": mutant.site, "description": mutant.description,
            "equivalent": equivalent, "detected": bool(new), "localized": loc,
            "new_issue_types": sorted({i.type for i in new}),
            "n_new_issues": len(new), "changed": rep["changed"], "uncertain_changed": rep["uncertain_changed"],
            "new_issues": [{"type": i.type, "request": i.request, "summary": i.summary, "measures": i.measures,
                            "preds": i.preds} for i in new[:10]]}
