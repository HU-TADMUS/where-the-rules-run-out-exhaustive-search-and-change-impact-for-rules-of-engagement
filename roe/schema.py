"""Knowledge-base schema and loader.

The knowledge base (KB) is a directory of YAML files.

  kb/vocabulary.yaml           actions, target types, valid requests, predicates and coherence constraints
  kb/layers/<id>.yaml          a law-of-armed-conflict (LOAC) layer, a ceiling shared by profiles
  kb/profiles/<id>.yaml        a rules-of-engagement profile, which names its LOAC layer

Predicates are boolean or graded. A graded predicate has ordered evidence levels, lowest first, where the
lowest level means "no evidence" and the highest means "conclusive". Whether an intermediate level makes
the predicate true depends on the profile's evidence standard for it (see epistemic.py).

A measure is a defeasible rule over one or more actions. Its effect is permit, prohibit, approval (allowed
only with approval at a named level) or judgment (reserved to a named decision holder). Conditions are in
disjunctive normal form, a list of alternative conjunctions of literals, and so are its defeaters.

Every measure, standard, assessor and doubt rule carries a source record with the document, the location
inside it, a URL when public, and a basis of quoted, paraphrased or designed.
"""
from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Tuple

try:
    import yaml
except ImportError:          # the Mac-side runner uses a bare Python; read the JSON mirror in kb_json/ instead
    yaml = None

EFFECTS = ("permit", "prohibit", "approval", "judgment")
LAYERS = ("loac", "standing", "mission")
CLOSURES = ("restrictive", "permissive", "none")
CONFLICT_POLICIES = ("none", "restrictive_prevails")
BASES = ("quoted", "paraphrased", "designed")
SOURCES_OF_DOUBT = ("factual", "standard")
INVARIANTS = ("self_defense_unrestricted", "self_defense_limited_only_by_tag", "loac_ceiling_drafting",
              "approval_names_authority", "evidence_monotonicity", "no_dead_measures")

KB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")


def load_yaml(path: str):
    if yaml is not None:
        with open(path) as f:
            return yaml.safe_load(f)
    rel = os.path.relpath(path, KB_DIR)
    with open(os.path.join(os.path.dirname(KB_DIR), "kb_json", rel[:-5] + ".json")) as f:
        return json.load(f)


class KBError(ValueError):
    pass


@dataclass(frozen=True)
class Predicate:
    id: str
    kind: str                                  # "bool" | "graded"
    levels: Tuple[str, ...] = ()               # graded only, lowest (no evidence) first
    polarity: str = "neutral"                  # "hostility" | "protection" | "neutral"
    observability: str = "observable"          # "observable" | "hard"
    description: str = ""


@dataclass(frozen=True)
class Literal:
    pred: str
    value: bool


Conj = Tuple[Literal, ...]
DNF = Tuple[Conj, ...]


@dataclass(frozen=True)
class Measure:
    id: str
    layer: str
    effect: str
    actions: Tuple[str, ...]
    target_types: Tuple[str, ...] = ()
    when: DNF = ((),)
    unless: DNF = ()
    priority: int = 50
    priority_basis: str = "stated"             # "stated" | "assumed"
    level: str = ""                            # approval level (approval) or decision holder (judgment)
    duties: Tuple[str, ...] = ()
    tags: Tuple[str, ...] = ()
    text: str = ""
    source: Tuple[Tuple[str, str], ...] = ()   # frozen dict items

    def src(self) -> Dict[str, str]:
        return dict(self.source)


@dataclass(frozen=True)
class Standard:
    pred: str
    level: Optional[str]                       # None means the rules state no standard
    indicators: bool = False                   # observable indicators are provided for the boundary
    source: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Assessor:
    pred: str
    holder: str
    covers: Tuple[str, ...] = ("factual", "standard")
    source: Tuple[Tuple[str, str], ...] = ()
    target_types: Tuple[str, ...] = ()            # empty: every target type


@dataclass(frozen=True)
class DoubtRule:
    pred: str
    resolve_to: bool
    covers: Tuple[str, ...] = ("factual",)
    source: Tuple[Tuple[str, str], ...] = ()
    target_types: Tuple[str, ...] = ()            # empty: every target type
    covers_by_target: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()   # wider or narrower coverage for some targets


@dataclass(frozen=True)
class Constraint:
    """If all literals in `if_` hold, then all literals in `then` hold and at least one in `then_any` holds."""
    if_: Conj
    then: Conj = ()
    then_any: Conj = ()
    note: str = ""


@dataclass
class Vocabulary:
    actions: Dict[str, str]
    target_types: Dict[str, str]
    requests: List[Tuple[str, str]]
    predicates: Dict[str, Predicate]
    constraints: List[Constraint]
    holders: Dict[str, str]
    approval_levels: List[str]                 # lowest to highest
    duties: Dict[str, str]
    search_constraints: List[Constraint] = field(default_factory=list)
    approval_level_names: Dict[str, str] = field(default_factory=dict)


@dataclass
class Profile:
    id: str
    title: str
    loac: str
    closure: str
    conflict_policy: str
    measures: List[Measure]
    standards: Dict[str, Standard]
    assessors: Dict[str, Assessor]
    doubt_rules: Dict[str, DoubtRule]
    invariants: List[str]
    action_duties: Dict[str, Tuple[str, ...]]
    requests: List[Tuple[str, str]]            # requests this profile is meant to answer
    description: str = ""
    source: Dict[str, str] = field(default_factory=dict)

    def measure(self, mid: str) -> Measure:
        for m in self.measures:
            if m.id == mid:
                return m
        raise KeyError(mid)

    def doubt_for(self, pred: str, target: Optional[str] = None):
        d = self.doubt_rules.get(pred)
        if d is None or (d.target_types and target is not None and target not in d.target_types):
            return None
        if target is not None and d.covers_by_target:
            cov = dict(d.covers_by_target).get(target)
            if cov is not None:
                return replace(d, covers=tuple(cov))
        return d

    def assessor_for(self, pred: str, target: Optional[str] = None):
        a = self.assessors.get(pred)
        return a if a is not None and (not a.target_types or target is None or target in a.target_types) else None

    def copy(self) -> "Profile":
        return copy.deepcopy(self)


# ------------------------------------------------------------------------------------------------ parsing
def _src(d) -> Tuple[Tuple[str, str], ...]:
    if not d:
        return ()
    if not isinstance(d, dict):
        raise KBError("source must be a mapping, got %r" % (d,))
    basis = d.get("basis")
    if basis not in BASES:
        raise KBError("source basis must be one of %s, got %r" % (BASES, basis))
    return tuple(sorted((str(k), str(v)) for k, v in d.items()))


def _conj(d, where) -> Conj:
    if d is None:
        return ()
    if not isinstance(d, dict):
        raise KBError("%s: a conjunction must be a mapping pred -> true/false, got %r" % (where, d))
    out = []
    for k, v in d.items():
        if not isinstance(v, bool):
            raise KBError("%s: literal %s must be true or false, got %r" % (where, k, v))
        out.append(Literal(str(k), v))
    return tuple(sorted(out, key=lambda l: (l.pred, l.value)))


def _dnf(x, where, empty_means_true) -> DNF:
    if x is None:
        return ((),) if empty_means_true else ()
    if isinstance(x, dict):
        x = [x]
    if not isinstance(x, list):
        raise KBError("%s: expected a list of conjunctions" % where)
    return tuple(_conj(c, where) for c in x)


def load_vocabulary(path: Optional[str] = None) -> Vocabulary:
    path = path or os.path.join(KB_DIR, "vocabulary.yaml")
    y = load_yaml(path)
    preds = {}
    for pid, p in y["predicates"].items():
        kind = p.get("kind", "bool")
        levels = tuple(p.get("levels", ()))
        if kind == "graded" and len(levels) < 2:
            raise KBError("graded predicate %s needs at least two levels" % pid)
        if kind not in ("bool", "graded"):
            raise KBError("predicate %s: unknown kind %r" % (pid, kind))
        preds[pid] = Predicate(pid, kind, levels, p.get("polarity", "neutral"),
                               p.get("observability", "observable"), p.get("description", ""))
    cons = [Constraint(_conj(c["if"], "constraint"), _conj(c.get("then"), "constraint"),
                       _conj(c.get("then_any"), "constraint"), c.get("note", ""))
            for c in y.get("constraints", [])]
    scons = [Constraint(_conj(c["if"], "constraint"), _conj(c.get("then"), "constraint"),
                        _conj(c.get("then_any"), "constraint"), c.get("note", ""))
             for c in y.get("search_constraints", [])]
    reqs = [tuple(r) for r in y["requests"]]
    v = Vocabulary(dict(y["actions"]), dict(y["target_types"]), reqs, preds, cons, dict(y.get("holders", {})),
                   list(y.get("approval_levels", [])), dict(y.get("duties", {})), scons,
                   dict(y.get("approval_level_names", {})))
    for a, t in reqs:
        if a not in v.actions or t not in v.target_types:
            raise KBError("request (%s, %s) uses an undeclared action or target type" % (a, t))
    for c in cons:
        for l in c.if_ + c.then + c.then_any:
            if l.pred not in preds:
                raise KBError("constraint uses undeclared predicate %s" % l.pred)
    return v


def _measure(d, layer_default=None) -> Measure:
    mid = d["id"]
    layer = d.get("layer", layer_default)
    eff = d["effect"]
    if layer not in LAYERS:
        raise KBError("measure %s: layer must be one of %s" % (mid, LAYERS))
    if eff not in EFFECTS:
        raise KBError("measure %s: effect must be one of %s" % (mid, EFFECTS))
    return Measure(
        id=mid, layer=layer, effect=eff, actions=tuple(d["actions"]), target_types=tuple(d.get("target_types", ())),
        when=_dnf(d.get("when"), mid, True), unless=_dnf(d.get("unless"), mid, False),
        priority=int(d.get("priority", 50)), priority_basis=d.get("priority_basis", "stated"),
        level=str(d.get("level", "") or ""), duties=tuple(d.get("duties", ())), tags=tuple(d.get("tags", ())),
        text=" ".join(str(d.get("text", "")).split()), source=_src(d.get("source")))


def _components(y):
    standards = {k: Standard(k, v.get("level"), bool(v.get("indicators", False)), _src(v.get("source")))
                 for k, v in (y.get("standards") or {}).items()}
    assessors = {k: Assessor(k, v["holder"], tuple(v.get("covers", SOURCES_OF_DOUBT)), _src(v.get("source")),
                             tuple(v.get("target_types") or ()))
                 for k, v in (y.get("assessors") or {}).items()}
    doubts = {k: DoubtRule(k, bool(v["resolve_to"]), tuple(v.get("covers", ("factual",))), _src(v.get("source")),
                           tuple(v.get("target_types") or ()),
                           tuple((t, tuple(c)) for t, c in sorted((v.get("covers_by_target") or {}).items())))
              for k, v in (y.get("doubt_rules") or {}).items()}
    duties = {k: tuple(v) for k, v in (y.get("action_duties") or {}).items()}
    return standards, assessors, doubts, duties


def load_layer(layer_id: str, kb_dir: Optional[str] = None) -> dict:
    kb_dir = kb_dir or KB_DIR
    y = load_yaml(os.path.join(kb_dir, "layers", layer_id + ".yaml"))
    standards, assessors, doubts, duties = _components(y)
    return {"id": y["id"], "title": y.get("title", ""), "measures": [_measure(m, "loac") for m in y.get("measures", [])],
            "standards": standards, "assessors": assessors, "doubt_rules": doubts, "action_duties": duties,
            "source": y.get("source", {})}


def load_profile(profile_id: str, vocab: Optional[Vocabulary] = None, kb_dir: Optional[str] = None,
                 loac_override: Optional[str] = None) -> Profile:
    """Load a profile and merge its LOAC layer. Profile entries override layer entries for the same predicate."""
    kb_dir = kb_dir or KB_DIR
    vocab = vocab or load_vocabulary(os.path.join(kb_dir, "vocabulary.yaml"))
    y = load_yaml(os.path.join(kb_dir, "profiles", profile_id + ".yaml"))
    layer = load_layer(loac_override or y["loac"], kb_dir)
    standards, assessors, doubts, duties = _components(y)
    merged_std = dict(layer["standards"]); merged_std.update(standards)
    merged_ass = dict(layer["assessors"]); merged_ass.update(assessors)
    merged_doubt = dict(layer["doubt_rules"]); merged_doubt.update(doubts)
    merged_duties = {k: tuple(v) for k, v in layer["action_duties"].items()}
    for k, v in duties.items():
        merged_duties[k] = tuple(dict.fromkeys(merged_duties.get(k, ()) + tuple(v)))
    measures = list(layer["measures"]) + [_measure(m) for m in y.get("measures", [])]
    p = Profile(id=y["id"] + ("" if not loac_override else "@" + loac_override), title=y.get("title", ""),
                loac=layer["id"], closure=y.get("closure", "none"), conflict_policy=y.get("conflict_policy", "none"),
                measures=measures, standards=merged_std, assessors=merged_ass, doubt_rules=merged_doubt,
                invariants=list(y.get("invariants", [])), action_duties=merged_duties,
                requests=[tuple(r) for r in (y.get("requests") or vocab.requests)],
                description=" ".join(str(y.get("description", "")).split()), source=y.get("source", {}))
    validate_profile(p, vocab)
    return p


def validate_profile(p: Profile, vocab: Vocabulary) -> None:
    errs = []
    if p.closure not in CLOSURES:
        errs.append("closure must be one of %s" % (CLOSURES,))
    if p.conflict_policy not in CONFLICT_POLICIES:
        errs.append("conflict_policy must be one of %s" % (CONFLICT_POLICIES,))
    seen = set()
    for m in p.measures:
        if m.id in seen:
            errs.append("duplicate measure id %s" % m.id)
        seen.add(m.id)
        for a in m.actions:
            if a not in vocab.actions:
                errs.append("%s: unknown action %s" % (m.id, a))
        for t in m.target_types:
            if t not in vocab.target_types:
                errs.append("%s: unknown target type %s" % (m.id, t))
        for conj in m.when + m.unless:
            for l in conj:
                if l.pred not in vocab.predicates:
                    errs.append("%s: unknown predicate %s" % (m.id, l.pred))
        if m.effect == "judgment" and m.level and m.level not in vocab.holders:
            errs.append("%s: unknown holder %s" % (m.id, m.level))
        if m.effect == "approval" and m.level and m.level not in vocab.approval_levels:
            errs.append("%s: unknown approval level %s" % (m.id, m.level))
        for d in m.duties:
            if d not in vocab.duties:
                errs.append("%s: unknown duty %s" % (m.id, d))
        if m.layer == "loac" and m.effect != "prohibit":
            errs.append("%s: LOAC-layer measures must be prohibitions (the layer is a ceiling)" % m.id)
        if not m.source:
            errs.append("%s: missing source" % m.id)
    for coll, name in ((p.standards, "standard"), (p.assessors, "assessor"), (p.doubt_rules, "doubt rule")):
        for k, v in coll.items():
            if k not in vocab.predicates:
                errs.append("%s for unknown predicate %s" % (name, k))
            if not v.source:
                errs.append("%s for %s: missing source" % (name, k))
    for k, s in p.standards.items():
        pr = vocab.predicates.get(k)
        if pr and pr.kind != "graded":
            errs.append("standard for non-graded predicate %s" % k)
        if pr and s.level is not None and s.level not in pr.levels:
            errs.append("standard %s for %s is not one of its levels" % (s.level, k))
    for k, a in p.assessors.items():
        if a.holder not in vocab.holders:
            errs.append("assessor for %s: unknown holder %s" % (k, a.holder))
    for inv in p.invariants:
        if inv not in INVARIANTS:
            errs.append("unknown invariant %s" % inv)
    for a, ds in p.action_duties.items():
        for d in ds:
            if d not in vocab.duties:
                errs.append("action duty %s for %s is undeclared" % (d, a))
    for a, t in p.requests:
        if (a, t) not in vocab.requests:
            errs.append("profile request (%s, %s) is not a vocabulary request" % (a, t))
    if errs:
        raise KBError("profile %s:\n  " % p.id + "\n  ".join(errs))


def list_profiles(kb_dir: Optional[str] = None) -> List[str]:
    kb_dir = kb_dir or KB_DIR
    return sorted(f[:-5] for f in os.listdir(os.path.join(kb_dir, "profiles")) if f.endswith(".yaml"))


def with_measures(p: Profile, measures: List[Measure]) -> Profile:
    q = p.copy()
    q.measures = list(measures)
    return q


def replace_measure(p: Profile, mid: str, **changes) -> Profile:
    return with_measures(p, [replace(m, **changes) if m.id == mid else m for m in p.measures])
