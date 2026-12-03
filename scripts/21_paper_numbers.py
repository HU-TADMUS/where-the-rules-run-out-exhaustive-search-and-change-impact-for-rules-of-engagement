"""Step 21. Writes the LaTeX macros that carry the numbers of the mutation table, the language-model comparison and
the extraction check into the manuscript, from the result files.

  python scripts/21_paper_numbers.py RESULTS_DIR OUT_TEX
"""
import collections, json, os, statistics, sys
from math import comb

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from roe.stats import cohen_kappa  # noqa: E402

R = sys.argv[1]
OUT = sys.argv[2]
LLM = os.path.join(R, "mutation_llm", "mutants.jsonl")
LLM = LLM if os.path.exists(LLM) else None
EXT = os.path.join(R, "extraction", "extraction.json")
EXT = EXT if os.path.exists(EXT) else None
BYC = ("add_conflicting", "remove_authority")
BYD = ("delete_doubt_rule", "delete_assessor", "drop_standard")
CLS = [("By construction", lambda op: op in BYC), ("By definition", lambda op: op in BYD),
       ("Semantic", lambda op: op not in BYC and op not in BYD), ("All operators", lambda op: True)]


def cp(k, n, a=0.05):
    if n == 0:
        return (0.0, 1.0)
    def cdf(x, p):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, x + 1))
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    return (0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, p) < a / 2),
            1.0 if k == n else solve(lambda p: cdf(k, p) > a / 2))


def f(k, n):
    if n == 0:
        return "--"
    lo, hi = cp(k, n)
    return "%d (%.0f\\%%; %.0f--%.0f)" % (k, 100.0 * k / n, 100 * lo, 100 * hi)


def pct(k, n):
    return "%.0f" % (100.0 * k / n) if n else "0"


allr = [json.loads(l) for l in open(os.path.join(R, "mutation_all", "mutants.jsonl"))]
seeded = [r for r in allr if not r["operator"].startswith("benign")]
ne_all = [r for r in seeded if not r["equivalent"]]
sample, benign, eq, model = [], [], [], None
if LLM:
    for l in open(LLM):
        r = json.loads(l)
        model = model or next(iter(r["llm"]))
        if r["operator"].startswith("benign"):
            benign.append(r)
        elif r["equivalent"]:
            eq.append(r)
        else:
            sample.append(r)
rows = []
for name, test in CLS:
    a = [r for r in ne_all if test(r["operator"])]
    s = [r for r in sample if test(r["operator"])]
    if LLM:
        cells = [str(len(s)), f(sum(r["localized_adjusted"] for r in s), len(s)),
                 f(sum(r["llm"][model]["site_flagged_adjusted"] for r in s), len(s)),
                 f(sum(r["localized_adjusted"] or r["llm"][model]["site_flagged_adjusted"] for r in s), len(s))]
    else:
        cells = ["pending"] * 4
    line = "%s & %d & %s & %s \\\\" % (name, len(a), f(sum(r["detected"] for r in a), len(a)), " & ".join(cells))
    if name == "All operators":
        line = "\\midrule\n" + line
    rows.append(line)
para, abs_ = "", ""
if LLM:
    n = len(sample)
    raw = sum(r["llm"][model]["site_flagged"] for r in sample)
    adj = sum(r["llm"][model]["site_flagged_adjusted"] for r in sample)
    s_adj = sum(r["localized_adjusted"] for r in sample)
    either = sum(r["localized_adjusted"] or r["llm"][model]["site_flagged_adjusted"] for r in sample)
    only = sum(1 for r in sample if r["llm"][model]["site_flagged_adjusted"] and not r["localized_adjusted"])
    raw_eq = sum(r["llm"][model]["site_flagged"] for r in eq)
    raw_b = sum(r["llm"][model]["site_flagged"] for r in benign)
    adj_eq = sum(r["llm"][model]["site_flagged_adjusted"] for r in eq)
    adj_b = sum(r["llm"][model]["site_flagged_adjusted"] for r in benign)
    errs = sum(1 for r in sample + eq + benign if r["llm"][model].get("error"))
    nf = sorted(r["llm"][model]["n_findings"] for r in sample + eq + benign)
    para = ("The language-model reviewer named the mutated site in %d of %d non-equivalent mutants in the balanced sample "
            "(%s percent), but also in %s percent of %d equivalent mutants and %s percent of %d benign edits, so naming a "
            "site carries little signal by itself. Held to the criterion that it had not raised the site on the unmutated "
            "profile, it found %d (%s percent), against %d (%s percent) for the search, and %d mutants that the search "
            "did not find under that criterion, so either reviewer found %d (%s percent). Under that criterion it flagged %d of the %d equivalent "
            "mutants and %d of the %d benign edits, against none for the search. It listed a median of %d findings per "
            "profile, and %s.") % (
        raw, n, pct(raw, n), pct(raw_eq, len(eq)), len(eq), pct(raw_b, len(benign)), len(benign), adj, pct(adj, n),
        s_adj, pct(s_adj, n), only, either, pct(either, n), adj_eq, len(eq), adj_b, len(benign), nf[len(nf) // 2] if nf else 0,
        ("%d of its %d reviews of mutants and edits broke off before the answer was complete, at about ten thousand "
         "characters, and count as no finding" % (errs, len(sample + eq + benign)))
        if errs else "every call returned a parseable answer")
    abs_ = ("A language-model reviewer found %s percent of a balanced sample, against %s percent for the search under the "
            "same criterion.") % (pct(adj, n), pct(s_adj, n))
ext_macros = {}
if EXT:
    xs = json.load(open(EXT))
    models = list(xs[0]["models"])
    def mean(rows, m, f):
        v = [r["models"][m]["vs_encoding"][f] for r in rows if r["models"][m]["ok"]]
        return statistics.mean(v) if v else 0.0
    def bmean(rows, f):
        v = [r["between_models"][f] for r in rows if r.get("between_models")]
        return statistics.mean(v) if v else 0.0
    q = [r for r in xs if r["basis"] == "quoted"]
    p = [r for r in xs if r["basis"] == "paraphrased"]
    pairs = [(r["models"][models[0]]["extracted"].split(" ")[0], r["models"][models[1]]["extracted"].split(" ")[0])
             for r in xs if r.get("between_models")]
    ext_macros = {
        "ExtN": len(xs), "ExtQuoted": len(q), "ExtPara": len(p),
        "ExtEffA": "%.0f" % (100 * mean(xs, models[0], "effect")), "ExtEffB": "%.0f" % (100 * mean(xs, models[1], "effect")),
        "ExtEffBetween": "%.0f" % (100 * bmean(xs, "effect")), "ExtKappa": "%.2f" % cohen_kappa(pairs),
        "ExtCondA": "%.2f" % mean(xs, models[0], "conditions"), "ExtCondB": "%.2f" % mean(xs, models[1], "conditions"),
        "ExtCondBetween": "%.2f" % bmean(xs, "conditions"),
        "ExtCondQA": "%.2f" % mean(q, models[0], "conditions"), "ExtCondQB": "%.2f" % mean(q, models[1], "conditions"),
        "ExtCondPA": "%.2f" % mean(p, models[0], "conditions"), "ExtCondPB": "%.2f" % mean(p, models[1], "conditions"),
        "ExtExactA": "%.0f" % (100 * mean(xs, models[0], "exact")), "ExtExactB": "%.0f" % (100 * mean(xs, models[1], "exact")),
        "ExtExactBetween": "%.0f" % (100 * bmean(xs, "exact")), "ExtReview": sum(1 for r in xs if r.get("review"))}
with open(OUT, "w") as fo:
    fo.write("%% generated by scripts/21_paper_numbers.py in the code repository; do not edit\n")
    fo.write("\\newcommand{\\MUTROWS}{%s}\n" % "\n".join(rows))
    fo.write("\\newcommand{\\LLMPARA}{%s}\n" % para)
    fo.write("\\newcommand{\\LLMABS}{%s}\n" % abs_)
    for k, v in ext_macros.items():
        fo.write("\\newcommand{\\%s}{%s}\n" % (k, v))
print(open(OUT).read())
