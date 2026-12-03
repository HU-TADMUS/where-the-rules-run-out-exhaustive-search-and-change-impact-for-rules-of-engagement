"""Check that Ollama is reachable, the models are pulled, and each generator answers one line through its raw
chat template. Run this before the model steps.

  python scripts/check_ollama.py [--models a,b] [--parser-model m] [--judge-model m]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.llm import Ollama  # noqa: E402
from roe.render import SYSTEM, model_family, render_raw  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ollama-url", default=None)
    ap.add_argument("--models", default=",".join(C.GENERATORS))
    ap.add_argument("--parser-model", default=C.PARSER_MODEL)
    ap.add_argument("--judge-model", default=C.JUDGE_MODEL)
    args = ap.parse_args()
    be = Ollama(url=args.ollama_url)
    try:
        have = {m.get("name") for m in be.tags().get("models", [])}
    except Exception as e:
        sys.exit("Ollama not reachable (%s). Start it with `ollama serve`." % e)
    gens = [m for m in args.models.split(",") if m]
    ok = True
    for m in gens + [args.parser_model, args.judge_model]:
        if m not in have:
            print("missing  %s   (ollama pull %s)" % (m, m))
            ok = False
    for m in gens:
        if m not in have:
            continue
        try:
            fam = model_family(m)
        except ValueError as e:
            print("no template  %s  %s" % (m, e))
            ok = False
            continue
        r = be.gen_line(m, render_raw(m, SYSTEM, "QUESTION: Reply with one short sentence."), seed=1, num_predict=40)
        print("%-34s %-7s %-8s %r" % (m, fam, r["kind"], r["text"][:70]))
    print("ready" if ok else "fix the items above, then rerun")


if __name__ == "__main__":
    main()
