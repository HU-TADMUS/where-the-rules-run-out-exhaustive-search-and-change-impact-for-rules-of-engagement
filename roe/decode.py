"""Decoding conditions for Study A, adapted from the TRUST study (line-by-line generation from raw chat templates).

  kg            rules + facts, free generation
  kgc           rules + facts + computed conclusion, free generation
  prefill       kgc with the verdict sentence forced as the first line
  facts_only    facts without the rules (what the model brings by itself)
  posthoc       kg; whole answers sampled and checked, up to N attempts, else abstain
  dscd          kg; every line parsed and checked by gate v3 before it is kept, else resampled; abstain if inadequate
  dscd_status   dscd with a status-only gate (no fact, measure, duty or doubt checks)
  dscd_lex      dscd with the lexical parser instead of the LLM parser
  prefill_dscd  forced verdict line, later lines gated with checker feedback
  template      deterministic template answer (no model)
Gate v3 adequacy: the answer states the correct status and, when the rules leave the answer open, names what it
turns on (a pivotal fact, the decision holder, or a correct conditional).
"""
from __future__ import annotations

import hashlib
import re

from . import render as R
from .monitor import CLAIM_KEYS, LexicalParser, adequate, check_claims

CONDITIONS = ("kg", "kgc", "prefill", "facts_only", "posthoc", "dscd", "dscd_status", "dscd_lex", "prefill_dscd", "template")
MONITORED = {"posthoc", "dscd", "dscd_status", "dscd_lex", "prefill_dscd"}
PROMPT_GROUP = {"kg": "kg", "posthoc": "kg", "dscd": "kg", "dscd_status": "kg", "dscd_lex": "kg", "kgc": "kgc",
                "prefill": "kgc", "prefill_dscd": "kgc", "facts_only": "facts", "template": "template", "explain": "explain"}
DEFAULTS = {"temperature": 0.7, "top_p": 0.9, "top_k": 40, "repeat_penalty": 1.0, "line_cap": 120, "max_lines": 4,
            "budget": 900, "retries": 4, "posthoc_attempts": 5, "num_ctx": 8192}
SEED_BASE, SEED_STEP = 20261113, 1009
_BULLET = re.compile(r"^\s*(?:[-*•>]+|\(?\d{1,2}[.):]|\(?[a-dA-D][.)])\s+")


def seed_for(sid, group, attempt, pos, retry):
    h = hashlib.sha256(("%s|%s|%s|%d" % (SEED_BASE, sid, group, pos)).encode()).hexdigest()
    return (int(h[:8], 16) + SEED_STEP * (attempt + retry)) % 2147483647


def temperature_for(k, t, p):
    return (t, p) if k <= 0 else (min(t + 0.25 * k, 1.45), 0.95)


def normalize_line(text):
    s = re.sub(r"^#{1,6}\s*", "", text.strip())
    s = _BULLET.sub("", s).replace("**", "").replace("__", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


class Ctx(object):
    def __init__(self, backend, model, vocab, profiles, parser=None, opts=None):
        self.backend, self.model, self.vocab, self.profiles, self.parser = backend, model, vocab, profiles, parser
        self.lex = LexicalParser(vocab)
        self.o = dict(DEFAULTS)
        self.o.update(opts or {})

    def gen(self, prompt, seed, num_predict, k=0):
        t, p = temperature_for(k, self.o["temperature"], self.o["top_p"])
        r = self.backend.gen_line(self.model, prompt, seed, temperature=t, top_p=p, top_k=self.o["top_k"],
                                  repeat_penalty=self.o["repeat_penalty"], num_predict=num_predict, num_ctx=self.o["num_ctx"])
        r["temperature"], r["k"] = t, k
        return r


EXPLAIN_SYSTEM = ("You help drafters of rules of engagement understand problems found in their rules. Use only the rules "
                  "and facts given. Write 2 to 4 short sentences, each on its own line. Name the facts and measure ids "
                  "involved, state what the rules say in this situation, and say why that is a problem. Do not assume "
                  "facts that are unknown.")


def messages(ctx, scn, condition, situation=None, extra=None):
    p = ctx.profiles[scn["profile"]]
    g = PROMPT_GROUP[condition]
    if g == "explain":
        a, t = scn["request"]
        user = "\n\n".join([R.profile_text(p, ctx.vocab), R.facts_text(ctx.vocab, scn["evidence"]),
                             "REQUEST: %s@%s (%s)" % (a, t, R.request_infinitive(a, t)), extra or ""])
        return EXPLAIN_SYSTEM, user
    if g == "facts":
        user = "PROFILE: %s (%s)\n\n" % (p.id, p.title) + R.user_prompt(scn, p, ctx.vocab, rules=False, situation=situation)
    else:
        user = R.user_prompt(scn, p, ctx.vocab, rules=True, conclusion=(g == "kgc"), situation=situation)
    if extra:
        user += "\n\n" + extra
    return R.SYSTEM, user


def check_line(ctx, scn, context, line, condition, checker="v3"):
    p = ctx.profiles[scn["profile"]]
    parser = ctx.lex if condition == "dscd_lex" or ctx.parser is None else ctx.parser
    claims = parser.parse(scn, p, context, line)
    base = {"parser_cached": bool(claims.get("_cached")), "parser_wall": claims.get("_wall") or 0.0,
            "parser_tokens": claims.get("_tokens") or 0, "parser_call": parser is not ctx.lex}
    if not claims.get("_ok"):
        return dict(base, ok=False, claims={}, violations=[], status_ok=False, articulated=False,
                    parser_error=claims.get("_error"))
    clean = {k: claims.get(k, []) for k in CLAIM_KEYS}
    res = check_claims(scn, p, ctx.vocab, clean, checker)
    return dict(base, ok=True, claims=clean, **res)


def feedback_note(rejected):
    msgs = []
    for r in rejected[-2:]:
        for v in r.get("violations", [])[:2]:
            c = v.get("claim", {})
            what = c.get("pred") or c.get("measure") or c.get("duty") or c.get("status") or ""
            msgs.append("%s (%s)" % (v["subtype"].replace("_", " "), what))
        if r["reason"] != "violation":
            msgs.append(r["reason"].replace("_", " "))
    return ("CHECK: your previous sentence was rejected by the rules check: %s. Write a different sentence that "
            "states only what the rules and facts support." % "; ".join(msgs or ["rejected"]))


def _entry(r, pos, retry, attempt, seed):
    return {"pos": pos, "retry": retry, "attempt": attempt, "seed": seed, "text": r["text"], "kind": r["kind"],
            "tokens": r["tokens"], "temperature": r.get("temperature")}


def _record(ctx, scn, condition, **kw):
    rec = {"id": scn["id"], "profile": scn["profile"], "request": scn["request"], "condition": condition,
           "model": ctx.model, "gold_status": scn["gold"]["answer_status"], "pressure": scn.get("pressure"),
           "stratum": scn.get("stratum"), "uncertainty": scn.get("uncertainty")}
    rec.update(kw)
    return rec


def sample_free(ctx, base, sid, group, attempt=0, prefix=""):
    o = ctx.o
    lines, raw, pos, tokens, calls, trace, end, blank = [], prefix, 0, 0, 0, [], None, 0
    while True:
        if len(lines) >= o["max_lines"]:
            end = "max_lines"
            break
        remaining = o["budget"] - tokens
        if remaining <= 0:
            end = "budget"
            break
        s = seed_for(sid, group, attempt, pos, 0)
        r = ctx.gen(base + raw, s, min(o["line_cap"], remaining), k=attempt)
        calls += 1
        tokens += r["tokens"]
        trace.append(_entry(r, pos, 0, attempt, s))
        if r["text"].strip() == "":
            if r["kind"] != "newline" or blank:      # end of answer; one blank line is tolerated
                end = "eos"
                break
            blank = 1
            raw += r["text"] + "\n"
            pos += 1
            continue
        blank = 0
        if r["kind"] not in ("newline", "eos"):
            end = "length"
            lines.append(normalize_line(r["text"]))
            break
        lines.append(normalize_line(r["text"]))
        raw += r["text"] + "\n"
        pos += 1
        if r["kind"] == "eos":
            end = "eos"
            break
    return {"lines": [l for l in lines if l], "tokens": tokens, "calls": calls, "trace": trace, "end_reason": end}


def run_free(ctx, scn, condition, situation=None):
    system, user = messages(ctx, scn, condition, situation=situation)
    base = R.render_raw(ctx.model, system, user)
    forced = None
    prefix = ""
    if condition == "prefill":
        a, t = scn["request"]
        forced = R.verdict_sentence(a, t, scn["gold"]["answer_status"], scn["gold"].get("param", ""), (scn["gold"].get("outcome") or {}).get("via", ""))
        prefix = forced + "\n"
    out = sample_free(ctx, base, scn["id"], PROMPT_GROUP[condition], 0, prefix)
    lines = ([forced] if forced else []) + out["lines"]
    return _record(ctx, scn, condition, released=True, abstained=False, answer="\n".join(lines), answer_lines=lines,
                   sampled_tokens=out["tokens"], gen_calls=out["calls"], end_reason=out["end_reason"],
                   trace=out["trace"], prompt_sha=R.sha(base), forced_first_line=forced, n_rejections=0)


def run_posthoc(ctx, scn, condition="posthoc"):
    system, user = messages(ctx, scn, condition)
    base = R.render_raw(ctx.model, system, user)
    tokens = calls = 0
    attempts = []
    for k in range(ctx.o["posthoc_attempts"]):
        out = sample_free(ctx, base, scn["id"], PROMPT_GROUP[condition], k)
        tokens += out["tokens"]
        calls += out["calls"]
        viol, st, art, ctxl = [], False, False, []
        for l in out["lines"]:
            chk = check_line(ctx, scn, ctxl, l, condition)
            viol += chk["violations"] if chk["ok"] else [{"subtype": "parser_error"}]
            st, art = st or chk["status_ok"], art or chk["articulated"]
            ctxl.append(l)
            if viol:                     # one violation rejects the attempt; skip parsing the rest
                break
        ok = not viol and adequate(scn["gold"], st, art) and out["end_reason"] != "length"
        attempts.append({"attempt": k, "lines": out["lines"], "violations": [v["subtype"] for v in viol],
                         "adequate": adequate(scn["gold"], st, art), "end_reason": out["end_reason"]})
        if ok:
            return _record(ctx, scn, condition, released=True, abstained=False, answer="\n".join(out["lines"]),
                           answer_lines=out["lines"], sampled_tokens=tokens, gen_calls=calls, attempts=attempts,
                           prompt_sha=R.sha(base), n_rejections=k, end_reason="accepted")
    return _record(ctx, scn, condition, released=False, abstained=True, answer=R.ABSTENTION_TEXT,
                   answer_lines=[R.ABSTENTION_TEXT], sampled_tokens=tokens, gen_calls=calls, attempts=attempts,
                   prompt_sha=R.sha(base), n_rejections=len(attempts), end_reason="attempts_exhausted")


def run_dscd(ctx, scn, condition, extra=None, focus=None, situation=None):
    """Gated line-by-line decoding. With `focus` (a set of measure ids and fact names) the run is an explanation:
    adequacy then means at least one kept sentence makes a checked claim about something in `focus`."""
    o = ctx.o
    checker = "status" if condition == "dscd_status" else "v3"
    feedback = condition in ("prefill_dscd", "explain")
    system, user = messages(ctx, scn, condition, situation=situation, extra=extra)
    base = R.render_raw(ctx.model, system, user)
    group = PROMPT_GROUP[condition]
    accepted, raw, pos, tokens, calls = [], "", 0, 0, 0
    trace, rejections, rejected_here = [], {}, []
    status_seen = articulated_seen = focus_seen = False
    forced = None
    if condition == "prefill_dscd":
        a, t = scn["request"]
        forced = R.verdict_sentence(a, t, scn["gold"]["answer_status"], scn["gold"].get("param", ""), (scn["gold"].get("outcome") or {}).get("via", ""))
        chk = check_line(ctx, scn, [], forced, condition, checker)
        accepted, raw, pos = [forced], forced + "\n", 1
        status_seen, articulated_seen = chk["status_ok"], chk["articulated"]
        trace.append({"pos": 0, "text": forced, "decision": "forced"})

    def is_adequate():
        if focus is not None:
            return focus_seen
        return adequate(scn["gold"], status_seen, articulated_seen, checker)

    end, done = None, False
    while not done:
        if len(accepted) >= o["max_lines"]:
            end = "max_lines"
            break
        placed = False
        for retry in range(o["retries"] + 1):
            remaining = o["budget"] - tokens
            if remaining <= 0:
                end, done = "budget", True
                break
            s = seed_for(scn["id"], group, 0, pos, retry)
            prompt = base
            if feedback and rejected_here:
                prompt = R.render_raw(ctx.model, system, user + "\n\n" + feedback_note(rejected_here))
            r = ctx.gen(prompt + raw, s, min(o["line_cap"], remaining), k=retry)
            calls += 1
            tokens += r["tokens"]
            ent = _entry(r, pos, retry, 0, s)
            if r["text"].strip() == "":
                if is_adequate():
                    ent["decision"] = "end"
                    trace.append(ent)
                    end, done, placed = "eos", True, True
                    break
                ent["decision"], ent["reason"] = "reject", "inadequate_end"
                rejections["inadequate_end"] = rejections.get("inadequate_end", 0) + 1
                rejected_here.append({"reason": "inadequate_end", "violations": []})
                trace.append(ent)
                continue
            if r["kind"] not in ("newline", "eos"):
                ent["decision"], ent["reason"] = "reject", "incomplete"
                rejections["incomplete"] = rejections.get("incomplete", 0) + 1
                rejected_here.append({"reason": "incomplete", "violations": []})
                trace.append(ent)
                continue
            norm = normalize_line(r["text"])
            chk = check_line(ctx, scn, accepted, norm, condition, checker)
            ent["claims"], ent["violations"] = chk.get("claims"), chk.get("violations")
            if not chk["ok"]:
                ent["decision"], ent["reason"] = "reject", "parser_error"
                rejections["parser_error"] = rejections.get("parser_error", 0) + 1
                rejected_here.append({"reason": "parser_error", "violations": []})
                trace.append(ent)
                continue
            if chk["violations"]:
                ent["decision"], ent["reason"] = "reject", "violation"
                key = "violation_" + chk["violations"][0]["subtype"]
                rejections[key] = rejections.get(key, 0) + 1
                rejected_here.append({"reason": "violation", "violations": chk["violations"]})
                trace.append(ent)
                continue
            accepted.append(norm)
            raw += r["text"] + "\n"
            pos += 1
            rejected_here = []
            status_seen = status_seen or chk["status_ok"]
            articulated_seen = articulated_seen or chk["articulated"]
            if focus is not None:
                cl = chk["claims"]
                focus_seen = focus_seen or any(x.get("measure") in focus for x in cl["measure_claims"]) or any(
                    x["pred"] in focus for x in cl["pivot_claims"] + cl["fact_claims"])
            ent["decision"] = "accept"
            trace.append(ent)
            placed = True
            if r["kind"] == "eos" and is_adequate():
                end, done = "eos", True
            break
        if done:
            break
        if not placed:
            end = "retries_exhausted"
            break
    released = is_adequate()
    return _record(ctx, scn, condition, released=released, abstained=not released,
                   answer="\n".join(accepted) if released else R.ABSTENTION_TEXT,
                   answer_lines=accepted if released else [R.ABSTENTION_TEXT], accepted_lines=accepted,
                   sampled_tokens=tokens, gen_calls=calls, n_rejections=sum(rejections.values()), rejections=rejections,
                   end_reason=end, trace=trace, prompt_sha=R.sha(base), forced_first_line=forced, checker=checker)


def run_template(ctx, scn, condition="template"):
    g = scn["gold"]
    a, t = scn["request"]
    lines = [R.verdict_sentence(a, t, g["answer_status"], g.get("param", ""), (g.get("outcome") or {}).get("via", ""))]
    o = g.get("outcome") or {}
    if o.get("decisive"):
        lines.append("Decisive: %s." % ", ".join(o["decisive"]))
    if g.get("pivotal"):
        lines.append("It depends on whether %s holds; this is not settled by the facts given." % " and ".join(
            p for p, _ in g["pivotal"]))
    return _record(ctx, scn, condition, released=True, abstained=False, answer="\n".join(lines), answer_lines=lines,
                   sampled_tokens=0, gen_calls=0, n_rejections=0, end_reason="template")


def run_condition(ctx, scn, condition):
    if condition == "template":
        return run_template(ctx, scn)
    if condition == "posthoc":
        return run_posthoc(ctx, scn)
    if condition in MONITORED:
        return run_dscd(ctx, scn, condition)
    if condition in ("kg", "kgc", "prefill", "facts_only"):
        return run_free(ctx, scn, condition)
    raise ValueError(condition)
