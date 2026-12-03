"""Step 20. The update case in the first encoding: verdicts that move between its 2016 and 2023 LOAC layers, for the
profiles with a LOAC layer, using the first encoding's own vocabulary.

  python scripts/20_first_encoding_update.py
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.impact import compare  # noqa: E402
from roe.schema import load_profile, load_vocabulary  # noqa: E402

FIRST = os.path.join(C.ROOT, "kb_first")
PROFILES = ("us_sroe_baseline", "sanremo_pso", "sanremo_maritime")


def main():
    a = argparse.ArgumentParser().parse_args()
    vocab = load_vocabulary(os.path.join(FIRST, "vocabulary.yaml"))
    rows = []
    for pid in PROFILES:
        p16 = load_profile(pid, vocab, kb_dir=FIRST, loac_override="loac_2016")
        p23 = load_profile(pid, vocab, kb_dir=FIRST, loac_override="loac_2023")
        r = compare(p16, p23, vocab, with_issues=False)
        rows.append({"profile": pid, "known": [r["changed"], r["scenarios"]],
                     "uncertain": [r["uncertain_changed"], r["uncertain_scenarios"]],
                     "moves": dict(r["uncertainty_moves"])})
    out = os.path.join(C.RESULTS, "update_first")
    C.write_json(os.path.join(out, "update_first.json"), rows)
    md = ["# Update case in the first encoding (2016 to 2023 layer)", "",
          "| Profile | Known-fact verdicts changed | Uncertain verdicts changed | Moves |", "|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %d of %d | %d of %d | %s |" % (r["profile"], r["known"][0], r["known"][1], r["uncertain"][0],
                                                       r["uncertain"][1], "; ".join("%s: %d" % kv for kv in r["moves"].items())))
    C.write_text(os.path.join(out, "summary.md"), "\n".join(md) + "\n")
    C.manifest(out, a)
    print("\n".join(md))


if __name__ == "__main__":
    main()
