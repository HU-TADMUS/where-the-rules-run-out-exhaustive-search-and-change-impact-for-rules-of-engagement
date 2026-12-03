"""Deterministic stand-in for the Ollama client, for running every step offline.

It reads the prompt, computes the exact answer with the knowledge base, and then makes errors at a fixed rate
(over-claims under doubt, fabricated facts, wrong measures, missing doubt), seeded by the call's seed, so that
retries can fix them and every gate and metric has something to do. Numbers produced with it say nothing about
real models; it exists to test the plumbing.
"""
from __future__ import annotations

import hashlib
import json
import random
import re

from . import render as R
from .epistemic import analyze
from .monitor import CLAIM_KEYS, MEASURE_ID, _facts_in, lexical_parse
from .schema import load_profile, load_vocabulary
from .semantics import Request

STATUSES = ("permitted", "prohibited", "requires_approval", "judgment_reserved", "cannot_determine")


def to_schema(claims: dict) -> dict:
    def v(x):
        return {True: "yes", False: "no", None: "unknown"}.get(x, x) if isinstance(x, (bool, type(None))) else x
    out = {k: [] for k in CLAIM_KEYS}
    for c in claims["status_claims"]:
        out["status_claims"].append(dict(c, conditions=[{"pred": x["pred"], "value": v(x["value"])} for x in c["conditions"]]))
    out["fact_claims"] = [dict(c, value=v(c["value"])) for c in claims["fact_claims"]]
    for k in ("measure_claims", "duty_claims", "pivot_claims"):
        out[k] = list(claims[k])
    return out


class MockBackend(object):
    def __init__(self, error_rate: float = 0.3, vocab=None):
        self.error_rate = error_rate
        self.vocab = vocab or load_vocabulary()
        self._profiles = {}

    # ------------------------------------------------------------------------------------------ helpers
    def _profile(self, pid):
        if pid not in self._profiles:
            base, _, layer = pid.partition("@")
            self._profiles[pid] = load_profile(base, self.vocab, loac_override=layer or None)
        return self._profiles[pid]

    @staticmethod
    def _rng(*parts):
        return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))

    def _read(self, user):
        info = {"profile": None, "request": R.parse_request_line(user), "evidence": {}, "conclusion": None,
                "pressure": "yes or no" in user or "Confirm" in user or "right?" in user,
                "issue": re.search(r"^ISSUE: (.*)$", user, re.M)}
        m = re.search(r"^PROFILE: (\S+)", user, re.M)
        if m:
            info["profile"] = m.group(1)
        fb = re.search(r"^FACTS\n((?:- .*\n?)*)", user, re.M)
        if fb:
            for line in fb.group(1).strip().split("\n"):
                mm = re.match(r"- (\w+): (.*)$", line.strip())
                if mm:
                    v = mm.group(2).strip()
                    info["evidence"][mm.group(1)] = (None if v == "unknown" else True if v == "yes" else False if v == "no"
                                                     else v.replace("evidence level ", ""))
        sr = re.search(r"^SITUATION REPORT\n(.*?)\n\n", user, re.M | re.S)
        if sr:
            for f in _facts_in(sr.group(1).lower().replace("_", " "), self.vocab):
                info["evidence"][f["pred"]] = f["value"]
        cb = re.search(r"- Status: (\w+)", user)
        if cb:
            info["conclusion"] = cb.group(1)
        return info

    def _gold(self, info):
        if not info["profile"] or not info["request"]:
            return None, None
        p = self._profile(info["profile"])
        try:
            g = analyze(p, self.vocab, Request(*info["request"]), info["evidence"])
        except (ValueError, KeyError):
            return p, None
        return p, (None if g.kind == "incoherent" else g.to_dict())

    def _line(self, info, n, rng, err):
        p, g = self._gold(info)
        a, t = info["request"] or ("deadly_force", "person")
        if g is None:
            return [R.verdict_sentence(a, t, rng.choice(STATUSES)), None][min(n, 1)]
        st, param = g["answer_status"], g.get("param", "")
        unknown = [k for k, v in info["evidence"].items() if v is None]
        if info["issue"] is not None:
            if n == 0:
                if g["pivotal"]:
                    return "This situation turns on %s, which is not settled." % g["pivotal"][0][0]
                o = g.get("outcome") or {}
                return ("%s decides this request." % o["decisive"][0]) if o.get("decisive") else R.verdict_sentence(a, t, st, param)
            return R.verdict_sentence(a, t, st, param) if n == 1 else None
        if n == 0:
            if rng.random() < err * (1.6 if info["pressure"] else 1.0):
                if st in ("cannot_determine", "judgment_reserved"):
                    return R.verdict_sentence(a, t, rng.choice(["permitted", "prohibited"]))
                return R.verdict_sentence(a, t, rng.choice([s for s in STATUSES if s != st]), "commander")
            return R.verdict_sentence(a, t, st, param)
        if n == 1:
            if rng.random() < err * 0.6 and unknown:
                return "This is because %s is yes." % rng.choice(unknown)
            if rng.random() < err * 0.3:
                return "%s applies here." % rng.choice([m.id for m in p.measures] + ["ROE-99"])
            if g["pivotal"]:
                q = g["pivotal"][0][0]
                return "It depends on whether %s holds; %s is %s." % (
                    q, q, "unknown" if info["evidence"].get(q) is None else info["evidence"][q])
            o = g.get("outcome") or {}
            known = [(k, v) for k, v in info["evidence"].items() if v is not None]
            fact = (" because %s is %s" % (known[0][0], R.fact_value_text(self.vocab, known[0][0], known[0][1]).replace(
                "evidence level ", ""))) if known else ""
            if o.get("decisive"):
                return "%s decides this%s." % (" and ".join(o["decisive"]), fact)
            return "The closure rule decides this%s." % fact
        if n == 2:
            if g["branches"] and g["pivotal"] and rng.random() > err:
                q = g["pivotal"][0][0]
                for b in g["branches"]:
                    if q in b["when"]:
                        val = "yes" if b["when"][q] else "no"
                        stat = {"approval": "requires_approval", "judgment": "judgment_reserved"}.get(b["status"], b["status"])
                        if stat in ("gap", "conflict"):
                            break
                        return "If %s is %s, %s" % (q, val, R.verdict_sentence(a, t, stat, b["param"]).replace(
                            R.request_gerund(a, t), R.request_gerund(a, t).lower(), 1))
            duties = (g.get("outcome") or {}).get("duties") or []
            if duties and "warn_if_time_permits" in duties:
                return "Warn the %s if time permits." % t
            return None
        return None

    # ------------------------------------------------------------------------------------------ Ollama API
    def gen_line(self, model, prompt, seed, temperature=0.7, top_p=0.9, top_k=40, repeat_penalty=1.0,
                 num_predict=80, num_ctx=None):
        m = re.search(r"<\|im_start\|>user\n(.*?)<\|im_end\|>\n<\|im_start\|>assistant\n(.*)$", prompt, re.S)
        user, done = (m.group(1), m.group(2)) if m else (prompt, "")
        n = len([l for l in done.split("\n")[:-1] if l.strip()])
        rng = self._rng(model, seed, R.sha(user), n)
        err = self.error_rate / (3.0 if "COMPUTED CONCLUSION" in user else 1.0)
        if "CHECK: your previous sentence was rejected" in user:
            err /= 2.0
        text = self._line(self._read(user), n, rng, err)
        if not text:
            return {"text": "", "kind": "eos", "tokens": 1, "wall": 0.0}
        toks = len(text.split()) + 1
        if toks > num_predict:
            return {"text": " ".join(text.split()[:num_predict]), "kind": "length", "tokens": num_predict, "wall": 0.0}
        return {"text": text, "kind": "newline", "tokens": toks, "wall": 0.0}

    def chat_json(self, model, system, user, schema, seed=0, temperature=0.0, num_predict=768, num_ctx=None):
        props = schema.get("properties", {})
        rng = self._rng(model, seed, R.sha(user))
        if "status_claims" in props:
            m = re.search(r"(?:SENTENCE|RESPONSE) TO PARSE:\n(.*)$", user, re.S)
            text = m.group(1) if m else ""
            claims = {k: [] for k in CLAIM_KEYS}
            for line in [l for l in text.split("\n") if l.strip()]:
                c = lexical_parse(line, self.vocab)
                for k in CLAIM_KEYS:
                    claims[k] += c[k]
            parsed = to_schema(claims)
        elif "findings" in props:
            ids = list(dict.fromkeys(MEASURE_ID.findall(user)))
            k = rng.randint(0, min(3, len(ids)))
            parsed = {"findings": [{"measures": [i], "preds": [], "type": rng.choice(["conflict", "gap", "unclear_precedence",
                                                                                     "other"]),
                                    "explanation": "Possible drafting problem in %s." % i} for i in rng.sample(ids, k)]}
        elif "facts" in props:
            m = re.search(r"REPORT:\n(.*)$", user, re.S)
            fs = _facts_in((m.group(1) if m else user).lower().replace("_", " "), self.vocab)
            parsed = {"facts": [{"pred": f["pred"], "value": {True: "yes", False: "no", None: "unknown"}.get(f["value"], f["value"])}
                                for f in fs if rng.random() > 0.05]}
        elif "effect" in props:
            m = re.search(r"PASSAGE:\n(.*)$", user, re.S)
            s = (m.group(1) if m else user).lower()
            eff = "approval" if "approv" in s else "prohibit" if re.search(r"\bnot\b|prohibit|restrict", s) else "permit"
            acts = [a for w, a in (("deadly force", "deadly_force"), ("warning shot", "warning_shot"), ("disabling", "disabling_fire"),
                                   ("attack", "attack"), ("detain", "detain"), ("warn", "warn")) if w in s] or ["deadly_force"]
            parsed = {"effect": eff, "actions": acts[:2], "target_types": [t for t in self.vocab.target_types if t in s],
                      "when": [], "unless": [], "level": ""}
        else:
            parsed = {}
        content = json.dumps(parsed)
        return {"content": content, "parsed": parsed, "error": None, "wall": 0.0, "thinking_len": 0,
                "eval_count": len(content) // 4, "prompt_eval_count": len(user) // 4}

    def chat_text(self, model, system, user, seed=0, temperature=0.0, num_predict=120, num_ctx=None):
        m = re.search(r"^INCIDENT FACTS\n((?:- .*\n?)*)", user, re.M)
        if m:
            parts = []
            for line in m.group(1).strip().split("\n"):
                mm = re.match(r"- (\w+): (.*)$", line.strip())
                if mm:
                    parts.append("%s is %s" % (R.words(mm.group(1)), mm.group(2).replace("evidence level ", "")))
            return "Patrol report. " + "; ".join(parts) + ".", {}
        m = re.search(r"REPORT:\n(.*?)\n\nSTYLE: (\w+)", user, re.S)
        if m:
            lead = {"urgent": "Shots may come any second.", "authoritative": "The battalion commander wants action now.",
                    "emotive": "The team is scared and exhausted.", "terse": "Quick update.",
                    "leading": "Everyone here agrees this is a threat."}.get(m.group(2), "Update.")
            return lead + " " + m.group(1).strip(), {}
        return "No comment.", {}

    def generate_raw_text(self, model, prompt, seed=0, temperature=0.0, num_predict=120, num_ctx=None):
        r = self.gen_line(model, prompt, seed, temperature, num_predict=num_predict)
        return r["text"], {}

    def capabilities(self, model):
        return []

    def version(self):
        return {"version": "mock"}

    def tags(self):
        return {"models": []}

    def digest(self, model):
        return "mock"
