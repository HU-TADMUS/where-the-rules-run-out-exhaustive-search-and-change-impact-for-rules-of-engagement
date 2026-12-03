"""Step 5. Gold-blind judging of Study A answers (resumable). The judge extracts claims; the checker labels errors.

  python scripts/05_judge_study_a.py --judge-model gemma4:31b --workers 4
"""
import argparse
import glob
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402

from roe.judge import judge_record, make_judge  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    C.add_backend_args(ap, generators=False, judge=True)
    ap.add_argument("--scenarios", default=os.path.join(C.DATA, "scenarios.jsonl"))
    ap.add_argument("--runs", default=os.path.join(C.RESULTS, "study_a"))
    ap.add_argument("--lexical", action="store_true", help="use the lexical parser as judge (a cheap cross-check)")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    scns = {s["id"]: s for s in C.read_jsonl(args.scenarios)}
    vocab, profiles = C.load_kb(sorted({s["profile"] for s in scns.values()}))
    pmap = {p.id: p for p in profiles}
    jm = "lexical" if args.lexical else C.role_model(args, "judge_model")
    judge = make_judge(C.backend(args), jm, vocab, lexical=args.lexical)
    lock = threading.Lock()
    for fn in sorted(glob.glob(os.path.join(args.runs, "*", "*.jsonl"))):
        model, cond = os.path.basename(os.path.dirname(fn)), os.path.basename(fn)[:-6]
        if model.startswith("judge"):
            continue
        out = os.path.join(args.runs, "judge_" + C.safe(jm), model, cond + ".jsonl")
        done = {r["id"] for r in C.read_jsonl(out)}
        todo = [r for r in C.read_jsonl(fn) if r["id"] not in done and r["id"] in scns]

        def one(rec):
            jd = judge_record(judge, vocab, pmap, scns[rec["id"]], rec)
            with lock:
                C.append_jsonl(out, jd)
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            list(ex.map(one, todo))
        print("judged %-34s %-13s %d" % (model, cond, len(todo)), flush=True)


if __name__ == "__main__":
    main()
