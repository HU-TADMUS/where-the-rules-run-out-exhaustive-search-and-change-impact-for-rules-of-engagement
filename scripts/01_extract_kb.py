"""Step 1. Two-model extraction of rule structure from the quoted or paraphrased rule text in the knowledge base,
scored against the hand encoding and between models. Writes a review list of rules where both models agree with
each other but not with the encoding.

  python scripts/01_extract_kb.py --extractors mistral-small3.2:24b,gemma4:31b
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.extract import agreement, describe, encoded, extract, measures_with_text  # noqa: E402
from roe.schema import load_profile  # noqa: E402
from roe.stats import cohen_kappa  # noqa: E402

FIELDS = ("effect", "actions", "targets", "conditions", "level", "exact")


def main():
    ap = argparse.ArgumentParser()
    C.add_backend_args(ap, generators=False)
    ap.add_argument("--extractors", default=",".join(C.EXTRACTORS))
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "extraction"))
    args = ap.parse_args()
    vocab, profiles = C.load_kb()
    layers = [load_profile(profiles[0].id, vocab, loac_override=l) for l in ("loac_2016", "ihl_api")]
    ms = measures_with_text(profiles + layers)
    be = C.backend(args)
    models = [m if args.backend != "mock" else "mock-" + m.replace(":", "-") for m in args.extractors.split(",") if m]
    rows = []
    for m in ms:
        enc = encoded(m, vocab)
        row = {"measure": m.id, "basis": m.src().get("basis"), "encoded": describe(enc), "models": {}}
        norms = {}
        for mod in models:
            r = extract(be, mod, m, vocab)
            norms[mod] = r["norm"]
            row["models"][mod] = {"ok": r["ok"], "extracted": describe(r["norm"]) if r["ok"] else None,
                                  "vs_encoding": agreement(r["norm"], enc) if r["ok"] else None, "error": r["error"]}
        if len(models) >= 2 and all(norms[x] for x in models[:2]):
            a, b = norms[models[0]], norms[models[1]]
            row["between_models"] = agreement(a, b)
            row["review"] = bool(row["between_models"]["exact"]) and not row["models"][models[0]]["vs_encoding"]["exact"]
        rows.append(row)
    C.write_json(os.path.join(args.out, "extraction.json"), rows)
    md = ["# Extraction agreement", "", "%d rules with quoted or paraphrased text; extractors: %s." % (len(ms), ", ".join(models)),
          "", "| Comparison | " + " | ".join(FIELDS) + " |", "|---|" + "---|" * len(FIELDS)]
    for mod in models:
        ok = [r["models"][mod]["vs_encoding"] for r in rows if r["models"][mod]["ok"]]
        md.append("| %s vs encoding (n=%d) | %s |" % (mod, len(ok), " | ".join(
            "%.2f" % (sum(x[f] for x in ok) / len(ok)) if ok else "n/a" for f in FIELDS)))
    bm = [r["between_models"] for r in rows if "between_models" in r]
    if bm:
        md.append("| between models (n=%d) | %s |" % (len(bm), " | ".join("%.2f" % (sum(x[f] for x in bm) / len(bm)) for f in FIELDS)))
        pairs = [(r["models"][models[0]]["extracted"].split(" ")[0], r["models"][models[1]]["extracted"].split(" ")[0])
                 for r in rows if "between_models" in r]
        md += ["", "Cohen's kappa on effect between models: %.2f." % cohen_kappa(pairs)]
    rev = [r for r in rows if r.get("review")]
    md += ["", "## Rules to re-check (both models agree with each other, not with the encoding)", ""]
    md += ["- %s. Encoded: %s. Models: %s." % (r["measure"], r["encoded"], r["models"][models[0]]["extracted"]) for r in rev] or ["None."]
    C.write_text(os.path.join(args.out, "summary.md"), "\n".join(md))
    C.manifest(args.out, args, {"extractors": models, "counts": dict(collections.Counter(r["basis"] for r in rows))})
    print("\n".join(md))


if __name__ == "__main__":
    main()
