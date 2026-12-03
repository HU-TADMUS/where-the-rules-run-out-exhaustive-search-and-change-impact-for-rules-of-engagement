"""Deterministic issue reports: what the issue is, the minimal scenario, the measures and sources involved,
why it matters, and the verified amendment options. Every sentence is generated from the knowledge base and
the search trace, so the report cannot misstate the rules. Optional model-written prose (scripts/12) is
gated against the same trace.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .issues import Issue
from .schema import Profile, Vocabulary

STATUS_WORDS = {"permitted": "permitted", "prohibited": "prohibited", "approval": "allowed only with approval",
                "judgment": "reserved to a decision holder", "gap": "undetermined (nothing applies)",
                "conflict": "undetermined (measures conflict)", "indeterminate": "undetermined (depends on an unknown)"}


def fact_line(vocab: Vocabulary, pred: str, value) -> str:
    P = vocab.predicates[pred]
    if value is None:
        return "%s: unknown" % pred
    if P.kind == "graded":
        return "%s: evidence level '%s'" % (pred, value)
    return "%s: %s" % (pred, "yes" if value else "no")


def outcome_words(o: Optional[dict]) -> str:
    if not o:
        return "n/a"
    s = STATUS_WORDS.get(o["status"], o["status"])
    if o.get("param"):
        s += " (%s)" % o["param"]
    if o.get("decisive"):
        s += ", decided by " + ", ".join(o["decisive"])
    elif o.get("via") == "closure":
        s += ", decided by the closure rule"
    return s


def why_it_matters(issue: Issue) -> str:
    d = issue.detail
    if issue.type in ("epistemic_gap", "unguided_discretion"):
        b = d.get("branches") or {}
        if b:
            return ("If %s holds the request is %s; if it does not, the request is %s. %s" % (
                issue.preds[0], outcome_words(b.get("if_true")), outcome_words(b.get("if_false")),
                "Nothing in the rules says how to act while this is unresolved." if issue.type == "epistemic_gap" else
                "The decision holder must judge whether the evidence suffices without a stated standard."))
    if issue.type == "normative_conflict":
        return "Measures at the same priority give different answers, so the rules do not settle the request."
    if issue.type == "priority_ambiguity":
        return ("The outcome is %s only because the encoding ranks %s above %s, and that ranking is not stated in the "
                "sources." % (outcome_words(d.get("outcome")), ", ".join(m for m in issue.measures if m not in d.get("against", [])),
                              ", ".join(d.get("against", [])) or "other measures"))
    if issue.type == "invariant_violation":
        inv = d.get("invariant", "")
        if inv == "evidence_monotonicity":
            return "Stronger evidence moves the outcome from %s to %s, against the direction the evidence points." % (
                outcome_words(d.get("from")), outcome_words(d.get("to")))
        if inv == "loac_ceiling_drafting":
            return "The ROE text reads as an authorization that the law of armed conflict does not allow, which invites misreading."
        if inv.startswith("self_defense"):
            return "A supplemental measure narrows self-defense, which the standing rules say supplemental measures must not do."
        return "A declared invariant of the profile fails (%s)." % inv
    if issue.type == "brittle_boundary":
        return ("The verdict changes at the stated standard (%s), between %s and %s, and the rules give no observable "
                "indicators for telling the levels apart." % (d.get("standard"), outcome_words(d.get("below")),
                                                             outcome_words(d.get("at_or_above"))))
    if issue.type == "normative_gap":
        return "No measure addresses the request, so the outcome comes from the closure rule (%s)." % outcome_words(d.get("outcome"))
    if issue.type in ("dead_measure", "redundant_measure"):
        return "The measure never changes an answer, which usually signals a drafting slip or a measure meant for another case."
    return ""


def render_issue(issue: Issue, profile: Profile, vocab: Vocabulary, amendments: Optional[List[dict]] = None) -> str:
    lines = ["### %s, %s (%s)" % (issue.type.replace("_", " "), issue.request, issue.severity), "",
             issue.summary, "", "**Why it matters.** " + why_it_matters(issue), ""]
    if issue.witness:
        lines.append("**Minimal scenario** (%d scenario%s show this issue)." % (issue.count, "" if issue.count == 1 else "s"))
        for p in sorted(issue.witness):
            lines.append("- " + fact_line(vocab, p, issue.witness[p]))
        lines.append("")
    ms = [m for m in profile.measures if m.id in issue.measures]
    if ms:
        lines.append("**Measures and sources.**")
        for m in ms:
            src = m.src()
            lines.append("- %s (%s, %s, priority %d, %s). %s Source: %s%s, %s." % (
                m.id, m.layer, m.effect + (" " + m.level if m.level else ""), m.priority, m.priority_basis, m.text,
                src.get("doc", "?"), (", " + src["loc"]) if src.get("loc") else "", src.get("basis", "?")))
        lines.append("")
    if amendments:
        lines += ["**Candidate amendments (verified).**", "",
                  "| Option | Closes the issue | New issues | Scenarios changed | Uncertain verdicts changed |",
                  "|---|---|---|---|---|"]
        for a in amendments:
            lines.append("| %s | %s | %d | %d | %d |" % (a["description"], "yes" if a["closes_issue"] else "no",
                                                       a["n_new_issues"], a["changed_scenarios"], a["uncertain_changed"]))
        lines.append("")
    return "\n".join(lines)


def render_profile_report(profile: Profile, vocab: Vocabulary, issues: List[Issue],
                          amendments: Optional[Dict[str, List[dict]]] = None, include_info: bool = False) -> str:
    order = {"high": 0, "medium": 1, "info": 2}
    shown = [i for i in issues if include_info or i.severity != "info"]
    shown.sort(key=lambda i: (order[i.severity], i.type, i.request))
    counts: Dict[str, int] = {}
    for i in issues:
        counts["%s/%s" % (i.type, i.severity)] = counts.get("%s/%s" % (i.type, i.severity), 0) + 1
    out = ["# Issue report for %s" % profile.id, "", profile.title + ". " + profile.description, "",
           "LOAC layer %s, closure rule %s, conflict policy %s." % (profile.loac, profile.closure, profile.conflict_policy), "",
           "| Issue type and severity | Count |", "|---|---|"]
    out += ["| %s | %d |" % (k, v) for k, v in sorted(counts.items())]
    out.append("")
    for i in shown:
        out.append(render_issue(i, profile, vocab, (amendments or {}).get(i.key)))
    return "\n".join(out)
