"""Layer 0: two-model extraction of rule structure from rule text, compared with the hand encoding and between the
models. Agreement is an automated validity proxy for the encoding; cases where both models agree with each other and
not with the encoding are listed for the encoder to re-check. It is not a substitute for expert validation.
"""
from __future__ import annotations

from typing import Dict, List

from .schema import EFFECTS, Measure, Vocabulary

EXTRACT_SYSTEM = (
    "You formalize one rule of engagement. Given the rule text and the vocabulary, return: its effect (permit, "
    "prohibit, approval, judgment); the actions and target types it covers (all target types if the text does not "
    "limit them); when it applies (a list of alternatives, each a list of fact=value pairs that must all hold; an "
    "empty list if always); its exceptions (same form); and the approving authority or decision holder (level), or "
    "an empty string. Use only the vocabulary given.")


def schema(vocab: Vocabulary) -> dict:
    lit = {"type": "object", "required": ["pred", "value"],
           "properties": {"pred": {"enum": sorted(vocab.predicates)}, "value": {"enum": ["yes", "no"]}}}
    dnf = {"type": "array", "items": {"type": "array", "items": lit}}
    return {"type": "object", "required": ["effect", "actions", "target_types", "when", "unless", "level"], "properties": {
        "effect": {"enum": list(EFFECTS)}, "actions": {"type": "array", "items": {"enum": list(vocab.actions)}},
        "target_types": {"type": "array", "items": {"enum": list(vocab.target_types)}}, "when": dnf, "unless": dnf,
        "level": {"type": "string"}}}


def passage(m: Measure) -> str:
    q = m.src().get("quote", "")
    return " ".join(x for x in (m.text, ("Source wording: " + q) if q and q not in m.text else "") if x)


def user_message(m: Measure, vocab: Vocabulary) -> str:
    v = ["ACTIONS: " + ", ".join(vocab.actions), "TARGET TYPES: " + ", ".join(vocab.target_types),
         "FACTS: " + "; ".join("%s (%s)" % (p, P.description.strip()) for p, P in vocab.predicates.items()),
         "AUTHORITIES AND DECISION HOLDERS: " + ", ".join(list(vocab.approval_levels) + list(vocab.holders))]
    return "\n".join(v) + "\n\nPASSAGE:\n" + passage(m)


def _dnf(x) -> frozenset:
    out = set()
    for conj in x or []:
        if isinstance(conj, list):
            lits = frozenset((l.get("pred"), l.get("value") in ("yes", True)) for l in conj if isinstance(l, dict))
            if lits:
                out.add(lits)
    return frozenset(out)


def normalize(d: dict, vocab: Vocabulary) -> dict:
    return {"effect": d.get("effect"), "actions": frozenset(a for a in d.get("actions") or [] if a in vocab.actions),
            "targets": frozenset(t for t in d.get("target_types") or [] if t in vocab.target_types) or frozenset(vocab.target_types),
            "when": _dnf(d.get("when")), "unless": _dnf(d.get("unless")), "level": (d.get("level") or "").strip()}


def encoded(m: Measure, vocab: Vocabulary) -> dict:
    conv = lambda dnf: frozenset(frozenset((l.pred, l.value) for l in c) for c in dnf if c)  # noqa: E731
    return {"effect": m.effect, "actions": frozenset(m.actions), "targets": frozenset(m.target_types or vocab.target_types),
            "when": conv(m.when), "unless": conv(m.unless), "level": m.level}


def _jac(a, b):
    return 1.0 if not a and not b else len(a & b) / float(len(a | b))


def _lits(dnf):
    return {l for c in dnf for l in c}


def agreement(a: dict, b: dict) -> Dict[str, float]:
    la, lb = _lits(a["when"]) | {("unless",) + l for l in _lits(a["unless"])}, _lits(b["when"]) | {("unless",) + l for l in _lits(b["unless"])}
    return {"effect": float(a["effect"] == b["effect"]), "actions": _jac(a["actions"], b["actions"]),
            "targets": _jac(a["targets"], b["targets"]), "conditions": _jac(la, lb),
            "exact": float(a == b), "level": float(a["level"] == b["level"])}


def extract(be, model: str, m: Measure, vocab: Vocabulary, seed: int = 0) -> dict:
    r = be.chat_json(model, EXTRACT_SYSTEM, user_message(m, vocab), schema(vocab), seed=seed, temperature=0.0, num_predict=700,
                     num_ctx=8192)
    d = r.get("parsed") if isinstance(r.get("parsed"), dict) else None
    return {"ok": d is not None, "raw": d, "error": r.get("error"), "norm": normalize(d, vocab) if d else None}


def describe(n: dict) -> str:
    def dnf(x):
        return " or ".join("(" + " and ".join("%s=%s" % (p, "yes" if v else "no") for p, v in sorted(c)) + ")" for c in sorted(x, key=sorted)) or "always"
    return "%s %s on %s when %s unless %s%s" % (n["effect"], ",".join(sorted(n["actions"])), ",".join(sorted(n["targets"])),
                                                 dnf(n["when"]), dnf(n["unless"]) if n["unless"] else "nothing",
                                                 (" [%s]" % n["level"]) if n["level"] else "")


def measures_with_text(profiles) -> List[Measure]:
    seen, out = set(), []
    for p in profiles:
        for m in p.measures:
            if m.id not in seen and m.src().get("basis") in ("quoted", "paraphrased") and passage(m):
                seen.add(m.id)
                out.append(m)
    return out
