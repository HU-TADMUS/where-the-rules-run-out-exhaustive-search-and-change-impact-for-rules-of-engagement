"""Step 4. Study A: run each generator under each decoding condition on every scenario (resumable).

  python scripts/04_run_study_a.py --models qwen2.5:7b-instruct-q4_K_M,llama3.1:8b \
      --conditions kg,kgc,prefill,posthoc,dscd,prefill_dscd --parser-model mistral-small3.2:24b --workers 4
  python scripts/04_run_study_a.py --backend mock --limit 40        # offline smoke test
"""
import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.decode import CONDITIONS, Ctx, run_condition  # noqa: E402
from roe.monitor import LLMParser  # noqa: E402

DEFAULT_CONDITIONS = "kg,kgc,prefill,posthoc,dscd,prefill_dscd,dscd_status,dscd_lex,template"


def main():
    ap = argparse.ArgumentParser()
    C.add_backend_args(ap, parser=True)
    ap.add_argument("--scenarios", default=os.path.join(C.DATA, "scenarios.jsonl"))
    ap.add_argument("--conditions", default=DEFAULT_CONDITIONS)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(C.RESULTS, "study_a"))
    args = ap.parse_args()
    conds = [c for c in args.conditions.split(",") if c]
    for c in conds:
        if c not in CONDITIONS:
            sys.exit("unknown condition %s (choose from %s)" % (c, ", ".join(CONDITIONS)))
    scns = C.read_jsonl(args.scenarios)
    if not scns:
        sys.exit("no scenarios; run scripts/03_build_scenarios.py first")
    if args.limit:
        scns = scns[::max(1, len(scns) // args.limit)][:args.limit]
    vocab, profiles = C.load_kb(sorted({s["profile"] for s in scns}))
    pmap = {p.id: p for p in profiles}
    be = C.backend(args)
    parser = LLMParser(be, C.role_model(args, "parser_model"), vocab)
    C.manifest(args.out, args, {"n_scenarios": len(scns)})
    lock = threading.Lock()
    for model in C.model_list(args):
        ctx = Ctx(be, model, vocab, pmap, parser)
        for cond in conds:
            fn = os.path.join(args.out, C.safe(model), cond + ".jsonl")
            done = {r["id"] for r in C.read_jsonl(fn)}
            todo = [s for s in scns if s["id"] not in done]
            t0 = time.time()

            def one(s):
                rec = run_condition(ctx, s, cond)
                with lock:
                    C.append_jsonl(fn, rec)
                return rec["released"]
            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
                rel = list(ex.map(one, todo))
            print("%-34s %-13s %4d new, %4d released, %.1fs" % (model, cond, len(todo), sum(rel), time.time() - t0),
                  flush=True)


if __name__ == "__main__":
    main()
