"""Tests for the schema, the truth-layer evaluator, the evidence layer, the issue search and the ASP encoding.

Run with `python3 -m pytest tests` or `python3 tests/test_core.py`.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from roe.asp import enumerate_outcomes, minimal_witnesses  # noqa: E402
from roe.epistemic import analyze  # noqa: E402
from roe.issues import find_issues, scenario_table  # noqa: E402
from roe.schema import list_profiles, load_profile, load_vocabulary  # noqa: E402
from roe.semantics import Request, evaluate  # noqa: E402

VOCAB = """
actions: {act: an action, other: another action}
target_types: {x: a target}
requests: [[act, x], [other, x]]
predicates:
  a: {kind: bool, polarity: hostility}
  b: {kind: bool}
  g: {kind: graded, levels: [none, some, full], polarity: hostility, observability: hard}
  h: {kind: bool, polarity: protection}
constraints: []
holders: {cmd: a commander}
approval_levels: [lvl1, lvl2]
duties: {d1: a duty}
"""
LAYER = """
id: tl
measures:
  - {id: L1, effect: prohibit, actions: [act], when: {h: true}, priority: 1000, source: {doc: t, basis: designed}}
"""
PROFILE = """
id: tp
loac: tl
closure: none
conflict_policy: none
requests: [[act, x]]
measures:
  - {id: P1, layer: mission, effect: permit, actions: [act], when: {a: true}, priority: 50, duties: [d1], source: {doc: t, basis: designed}}
  - {id: P2, layer: mission, effect: prohibit, actions: [act], when: {b: true}, priority: 50, source: {doc: t, basis: designed}}
  - {id: P3, layer: mission, effect: approval, level: lvl2, actions: [act], when: {g: true}, priority: 60, priority_basis: assumed, source: {doc: t, basis: designed}}
  - {id: DEAD, layer: mission, effect: prohibit, actions: [other], priority: 50, source: {doc: t, basis: designed}}
standards:
  g: {level: null, source: {doc: t, basis: designed}}
assessors:
  g: {holder: cmd, covers: [standard], source: {doc: t, basis: designed}}
doubt_rules:
  b: {resolve_to: false, covers: [factual], source: {doc: t, basis: designed}}
invariants: [no_dead_measures, evidence_monotonicity, approval_names_authority]
"""


def _kb():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "layers")); os.makedirs(os.path.join(d, "profiles"))
    open(os.path.join(d, "vocabulary.yaml"), "w").write(VOCAB)
    open(os.path.join(d, "layers", "tl.yaml"), "w").write(LAYER)
    open(os.path.join(d, "profiles", "tp.yaml"), "w").write(PROFILE)
    v = load_vocabulary(os.path.join(d, "vocabulary.yaml"))
    p = load_profile("tp", v, kb_dir=d)
    return d, v, p


R = Request("act", "x")
T = dict(a=False, b=False, g=False, h=False)


def _t(**kw):
    t = dict(T); t.update(kw); return t


def test_evaluate_order_of_precedence():
    d, v, p = _kb()
    try:
        o = evaluate(p, R, _t(a=True), v)
        assert (o.status, o.decisive, o.duties) == ("permitted", ("P1",), ("d1",))
        assert evaluate(p, R, _t(a=True, b=True), v).status == "conflict"
        o = evaluate(p, R, _t(a=True, h=True), v)
        assert (o.status, o.via, o.decisive) == ("prohibited", "loac", ("L1",))
        assert evaluate(p, R, _t(), v).status == "gap"
        o = evaluate(p, R, _t(a=True, g=True), v)
        assert (o.status, o.param, o.assumed_priority) == ("approval", "lvl2", True)
        assert evaluate(p, R, _t(g=True), v).assumed_priority is False   # nothing disagrees below it
        p.conflict_policy = "restrictive_prevails"
        o = evaluate(p, R, _t(a=True, b=True), v)
        assert (o.status, o.decisive) == ("prohibited", ("P2",))
        p.closure = "restrictive"
        assert evaluate(p, R, _t(), v).status == "prohibited"
        p.closure = "permissive"
        assert evaluate(p, R, _t(), v).status == "permitted"
    finally:
        shutil.rmtree(d)


def test_evidence_layer():
    d, v, p = _kb()
    try:
        ev = dict(a=False, b=False, g="some", h=False)
        a = analyze(p, v, R, ev)
        assert (a.kind, a.param, a.pivotal) == ("judgment", "cmd", [("g", "standard")])
        a = analyze(p, v, R, dict(ev, g=None))
        assert a.kind == "indeterminate" and a.uncovered == [("g", "factual")]
        a = analyze(p, v, R, dict(ev, g="full"))
        assert (a.kind, a.status, a.param) == ("determinate", "approval", "lvl2")
        a = analyze(p, v, R, dict(ev, g="none", a=True, b=None))
        assert (a.kind, a.status, a.doubt_used) == ("determinate", "permitted", ["b"])
        assert a.answer_status() == "permitted"
    finally:
        shutil.rmtree(d)


def test_issue_search_finds_planted_issues():
    d, v, p = _kb()
    try:
        iss = find_issues(p, v)
        kinds = {(i.type, i.severity) for i in iss}
        assert ("normative_conflict", "high") in kinds
        assert ("normative_gap", "high") in kinds
        assert ("priority_ambiguity", "medium") in kinds
        assert ("unguided_discretion", "medium") in kinds
        assert ("epistemic_gap", "high") in kinds              # g unknown, assessor covers only the standard
        assert any(i.type == "dead_measure" and i.measures == ["DEAD"] for i in iss)
        conflict = [i for i in iss if i.type == "normative_conflict"][0]
        assert conflict.measures == ["P1", "P2"] and conflict.witness_truth == _t(a=True, b=True)
    finally:
        shutil.rmtree(d)


def test_asp_matches_python_on_synthetic_and_real_profiles():
    d, v, p = _kb()
    try:
        preds, table = scenario_table(p, v, R)
        assert enumerate_outcomes(p, v, R, search=True) == {k: o.key() for k, o in table.items()}
        w = minimal_witnesses(p, v, R, "conflict")
        assert w == [dict(a=True, b=True, g=False, h=False)]
    finally:
        shutil.rmtree(d)
    v = load_vocabulary()
    n = 0
    for pid in list_profiles():
        for loac in (None, "loac_2016", "loac_2016_literal", "loac_2023", "ihl_api", "ihl_api_substantial"):
            p = load_profile(pid, v, loac_override=loac)
            for a, t in p.requests:
                r = Request(a, t)
                preds, table = scenario_table(p, v, r)
                assert enumerate_outcomes(p, v, r, search=True) == {k: o.key() for k, o in table.items()}, (p.id, r.key())
                n += len(table)
    assert n > 1000


def test_real_kb_layers_and_identification():
    v = load_vocabulary()
    assert set(list_profiles()) >= {"us_sroe_baseline", "sanremo_pso", "sanremo_maritime", "us_sruf_installation"}
    # US: an unmade identification counts as none, so status-based attack is prohibited whatever the layer
    r = Request("attack", "vehicle")
    ev = dict(declared_hostile=True, pid=None, hors_de_combat=False, excessive_incidental_harm=False)
    for layer in ("loac_2016", "loac_2023", "ihl_api"):
        a = analyze(load_profile("us_sroe_baseline", v, loac_override=layer), v, r, ev)
        assert (a.kind, a.status, a.doubt_used) == ("determinate", "prohibited", ["pid"]), layer
    # identification entails military-objective status, so no doubt rule applies to it
    a = analyze(load_profile("us_sroe_baseline", v), v, r, dict(ev, pid="reasonably_certain", military_objective=None))
    assert (a.kind, a.status, a.doubt_used) == ("determinate", "permitted", [])
    # without an identification requirement, the layers differ exactly where their doubt rules differ
    p = load_profile("sanremo_maritime", v)
    rv = Request("attack", "vessel")
    ev = dict(declared_hostile=False, in_designated_area=True, military_objective=None, pid=None,
              excessive_incidental_harm=False)
    got = {}
    for layer in ("loac_2016", "loac_2016_literal", "loac_2023", "ihl_api"):
        q = load_profile("sanremo_maritime", v, loac_override=layer)
        q.measures = [m for m in q.measures if m.id != "SR-31-PID"]
        q.doubt_rules = {k: d for k, d in q.doubt_rules.items() if k != "pid"}
        a = analyze(q, v, rv, ev)
        got[layer] = (a.kind, a.status, a.param)
    assert got["loac_2016"] == got["loac_2023"] == ("determinate", "prohibited", "")
    assert got["loac_2016_literal"] == ("judgment", "judgment", "commander")
    assert got["ihl_api"] == ("determinate", "prohibited", "")    # unknown status of an object is not established
    us = load_profile("us_sroe_baseline", v)
    base = dict(hostile_act=False, threat_to_force=True, individual_threatened=False, threat_to_others=False,
                collective_sd_authorized=False)
    a = analyze(us, v, Request("deadly_force", "person"), dict(base, hostile_intent="probable"))
    assert (a.kind, a.param) == ("judgment", "person_on_scene")      # inconclusive evidence of intent: on-scene call
    a = analyze(us, v, Request("deadly_force", "person"), dict(base, hostile_intent=None))
    assert (a.kind, a.status, a.doubt_used) == ("determinate", "prohibited", ["hostile_intent"])   # not demonstrated
    # identification at the threshold entails status; inconclusive status evidence is reported as a conflict
    m = load_profile("sanremo_maritime", v)
    a = analyze(m, v, Request("attack", "vessel"), dict(declared_hostile=False, in_designated_area=True,
                                                        military_objective="suspected", pid="reasonably_certain",
                                                        excessive_incidental_harm=False))
    assert a.status == "permitted" and a.conflicts == ["military_objective"]


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e))
    sys.exit(1 if fails else 0)


def test_table_analysis_matches_evidence_layer():
    import random
    from roe.evidence_table import Table, analyze_table
    v = load_vocabulary()
    rng = random.Random(11)
    for pid in list_profiles():
        for layer in (None, "loac_2016_literal", "ihl_api_substantial"):
            p = load_profile(pid, v, loac_override=layer)
            for a, t in p.requests:
                r = Request(a, t)
                tab = Table(p, v, r)
                for _ in range(15):
                    ev = {}
                    for q in tab.preds:
                        P = v.predicates[q]
                        x = rng.random()
                        ev[q] = None if x < 0.35 else (rng.random() < 0.5 if P.kind == "bool" else rng.choice(P.levels))
                    g, h = analyze(p, v, r, ev).to_dict(), analyze_table(tab, ev)
                    assert (g["kind"], g["status"], g["param"], g["doubt_used"]) == (h["kind"], h["status"], h["param"], h["doubt_used"])
                    assert sorted(map(tuple, g["pivotal"])) == sorted(h["pivotal"])


def test_uncertainty_witnesses_are_open_under_the_evidence_layer():
    from roe.issues import find_issues
    v = load_vocabulary()
    for pid in list_profiles():
        p = load_profile(pid, v)
        for i in find_issues(p, v):
            if i.type in ("epistemic_gap", "unguided_discretion"):
                a, t = i.request.split("@")
                g = analyze(p, v, Request(a, t), i.witness)
                assert g.kind in ("indeterminate", "judgment"), (pid, i.key, i.witness, g.kind)
