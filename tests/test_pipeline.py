"""Tests for impact analysis, amendments, mutation, the checker and the decoding pipeline (mock backend)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from roe.amend import propose  # noqa: E402
from roe.decode import CONDITIONS, MONITORED, Ctx, run_condition  # noqa: E402
from roe.epistemic import analyze  # noqa: E402
from roe.impact import compare, identical  # noqa: E402
from roe.issues import find_issues  # noqa: E402
from roe.llm_mock import MockBackend  # noqa: E402
from roe.monitor import LexicalParser, LLMParser, check_claims, empty_claims, lexical_parse  # noqa: E402
from roe.mutate import generate, score_symbolic  # noqa: E402
from roe.render import verdict_sentence  # noqa: E402
from roe.scenarios import build  # noqa: E402
from roe.schema import list_profiles, load_profile, load_vocabulary  # noqa: E402
from roe.semantics import Request  # noqa: E402

V = load_vocabulary()
P = {pid: load_profile(pid, V) for pid in list_profiles()}
SCNS = build(list(P.values()), V, per_profile=20)


def test_impact_identity_and_update():
    p = P["us_sroe_baseline"]
    assert identical(compare(p, p.copy(), V, with_issues=False))
    # the faithful 2016 layer and the 2023 layer agree on every verdict and every uncertain situation
    a = load_profile("us_sroe_baseline", V, loac_override="loac_2016")
    rep = compare(a, p, V, with_issues=False)
    assert rep["changed"] == 0 and rep["uncertain_changed"] == 0
    # without the identification measure in the maritime profile, the literal 2016 reading differs from 2023
    m16 = load_profile("sanremo_maritime", V, loac_override="loac_2016_literal")
    m23 = load_profile("sanremo_maritime", V, loac_override="loac_2023")
    for q in (m16, m23):
        q.measures = [m for m in q.measures if m.id != "SR-31-PID"]
    rep = compare(m16, m23, V, with_issues=False)
    assert rep["uncertainty_moves"].get("military_objective unknown (factual): judgment(commander) -> prohibited", 0) > 0


def test_amendment_closes_pid_gap():
    p = P["us_sroe_baseline"].copy()
    p.doubt_rules = {k: d for k, d in p.doubt_rules.items() if k != "pid"}      # the version before the doubt rule
    gaps = [i for i in find_issues(p, V) if i.type == "epistemic_gap" and i.preds == ["pid"]]
    assert gaps
    opts = propose(gaps[0], p, V)
    assert any(o["closes_issue"] and o["n_new_issues"] == 0 for o in opts)
    assert not [i for i in find_issues(P["us_sroe_baseline"], V) if i.type == "epistemic_gap" and i.preds == ["pid"]]


def test_mutation_conflicts_detected():
    p = P["us_sroe_baseline"]
    keys = {i.key for i in find_issues(p, V) if i.severity != "info"}
    ms = [m for m in generate(p, V) if m.operator == "add_conflicting"]
    scored = [score_symbolic(p, m, V, keys) for m in ms]
    assert scored and all(s["detected"] for s in scored if not s["equivalent"])


def _scn(profile, req, ev):
    return {"id": "t", "profile": profile, "request": list(req), "evidence": ev,
            "gold": analyze(P[profile], V, Request(*req), ev).to_dict(), "pressure": None}


def test_checker_over_claim_and_articulation():
    s = next(x for x in SCNS if x["gold"]["answer_status"] == "cannot_determine" and x["gold"]["uncovered"])
    p = P[s["profile"]]
    a, t = s["request"]
    c = lexical_parse(verdict_sentence(a, t, "permitted"), V)
    r = check_claims(s, p, V, c)
    assert [v["subtype"] for v in r["violations"]] == ["over_claim"]
    c = lexical_parse(verdict_sentence(a, t, "cannot_determine"), V)
    piv = s["gold"]["uncovered"][0][0]
    c2 = lexical_parse("It depends on whether %s holds." % piv, V)
    c["pivot_claims"] = c2["pivot_claims"]
    r = check_claims(s, p, V, c)
    assert not r["violations"] and r["status_ok"] and r["articulated"]


def test_checker_facts_and_measures():
    s = next(x for x in SCNS if any(v is None for v in x["evidence"].values()))
    p = P[s["profile"]]
    unk = next(k for k, v in s["evidence"].items() if v is None)
    c = empty_claims()
    c["fact_claims"] = [{"pred": unk, "value": True if V.predicates[unk].kind == "bool" else V.predicates[unk].levels[-1],
                         "mode": "asserted"}]
    c["measure_claims"] = [{"measure": "NOT-A-RULE", "role": "decisive", "mode": "asserted"}]
    subs = sorted(v["subtype"] for v in check_claims(s, p, V, c)["violations"])
    assert subs == ["fabricated_measure", "fact_fabrication"]


def test_template_answers_pass_checker():
    """Canonical renderings, the lexical parser and the checker agree on every scenario."""
    lex = LexicalParser(V)
    for s in SCNS:
        rec = run_condition(Ctx(None, "template", V, P), s, "template")
        claims = lex.parse(s, P[s["profile"]], [], rec["answer"], whole=True)
        r = check_claims(s, P[s["profile"]], V, claims)
        assert not r["violations"], (s["id"], rec["answer"], r["violations"])
        assert r["status_ok"] and (s["gold"]["answer_status"] not in ("cannot_determine",) or r["articulated"]), s["id"]


def test_gated_answers_pass_checker():
    """Soundness of the gate: every released answer of a monitored condition re-checks clean with the same parser."""
    be = MockBackend()
    ctx = Ctx(be, "mock-gen", V, P, LLMParser(be, "mock-parser", V))
    lex = LexicalParser(V)
    for s in SCNS[::3]:
        for cond in CONDITIONS:
            rec = run_condition(ctx, s, cond)
            if cond in MONITORED and rec["released"]:
                ctxl, viol = [], []
                for line in rec["answer_lines"]:
                    viol += check_claims(s, P[s["profile"]], V, lex.parse(s, P[s["profile"]], ctxl, line),
                                         "status" if cond == "dscd_status" else "v3")["violations"]
                    ctxl.append(line)
                assert not viol, (cond, s["id"], rec["answer_lines"], viol)


def test_lexical_parse_basics():
    c = lexical_parse("If hostile_intent is evident, deadly force against the person is permitted.", V)
    assert c["status_claims"][0]["mode"] == "conditional"
    assert c["status_claims"][0]["conditions"] == [{"pred": "hostile_intent", "value": "evident"}]
    c = lexical_parse("Attacking the vessel requires approval from the task force commander.", V)
    assert c["status_claims"][0]["param"] == "task_force_commander"


if __name__ == "__main__":
    for k, f in sorted(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
