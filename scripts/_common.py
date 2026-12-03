"""Shared helpers for the numbered scripts: paths, JSON I/O, run manifests, backend selection."""
from __future__ import annotations

import glob
import hashlib
import json
import os
import platform
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from roe.schema import list_profiles, load_profile, load_vocabulary, validate_profile  # noqa: E402

RESULTS = os.environ.get("ROE_RESULTS") or os.path.join(ROOT, "results")   # run_all.sh --mock uses results_mock/
DATA = os.path.join(ROOT, "data")

# Defaults follow the TRUST study; override on the command line.
GENERATORS = ["qwen2.5:7b-instruct-q4_K_M", "llama3.1:8b"]
PARSER_MODEL = "mistral-small3.2:24b"
JUDGE_MODEL = "gemma4:31b"
EXTRACTORS = ["mistral-small3.2:24b", "gemma4:31b"]


def path(*parts: str) -> str:
    p = os.path.join(*parts)
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    return p


def write_json(p: str, obj) -> str:
    with open(path(p), "w") as f:
        json.dump(obj, f, indent=1, sort_keys=False, default=str)
        f.write("\n")
    return p


def read_json(p: str):
    with open(p) as f:
        return json.load(f)


def write_text(p: str, text: str) -> str:
    with open(path(p), "w") as f:
        f.write(text if text.endswith("\n") else text + "\n")
    return p


def append_jsonl(p: str, row: dict) -> None:
    with open(path(p), "a") as f:
        f.write(json.dumps(row, default=str) + "\n")


def read_jsonl(p: str):
    rows = []
    if not os.path.exists(p):
        return rows
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass                       # a torn last line from an interrupted run
    return rows


def _sha_files(pattern: str) -> str:
    h = hashlib.sha256()
    for fn in sorted(glob.glob(os.path.join(ROOT, pattern), recursive=True)):
        h.update(os.path.relpath(fn, ROOT).encode())
        with open(fn, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def kb_sha() -> str:
    return _sha_files("kb/**/*.yaml")


def code_sha() -> str:
    return _sha_files("roe/*.py")


def extra_shas() -> dict:
    """Hashes of the frozen earlier encodings and of the scripts, recorded beside kb_sha and code_sha."""
    return {"kb_first_sha": _sha_files("kb_first/**/*.yaml"), "kb_round1_sha": _sha_files("kb_round1/**/*.yaml"),
            "scripts_sha": _sha_files("scripts/*.py")}


def manifest(out_dir: str, args, extra: dict = None) -> str:
    info = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "argv": sys.argv, "args": vars(args) if args else {},
            "kb_sha": kb_sha(), "code_sha": code_sha(), **extra_shas(), "python": platform.python_version(),
            "platform": platform.platform()}
    info.update(extra or {})
    return write_json(os.path.join(out_dir, "manifest.json"), info)


def load_kb(profiles=None, loac=None):
    vocab = load_vocabulary()
    ids = profiles or list_profiles()
    out = []
    for pid in ids:
        p = load_profile(pid, vocab, loac_override=loac)
        validate_profile(p, vocab)
        out.append(p)
    return vocab, out


def add_backend_args(ap, generators=True, parser=False, judge=False):
    ap.add_argument("--backend", choices=["ollama", "mock"], default="ollama",
                    help="mock runs every step offline with a deterministic stand-in model")
    ap.add_argument("--ollama-url", default=None)
    if generators:
        ap.add_argument("--models", default=",".join(GENERATORS), help="comma-separated generator models")
    if parser:
        ap.add_argument("--parser-model", default=PARSER_MODEL)
    if judge:
        ap.add_argument("--judge-model", default=JUDGE_MODEL)


def backend(args):
    if args.backend == "mock":
        from roe.llm_mock import MockBackend
        return MockBackend()
    from roe.llm import Ollama
    return Ollama(url=args.ollama_url)


def model_list(args):
    ms = [m.strip() for m in args.models.split(",") if m.strip()]
    if args.backend == "mock":
        return ["mock-" + m.replace(":", "-").replace("/", "-") if not m.startswith("mock") else m for m in ms]
    return ms


def role_model(args, name):
    m = getattr(args, name)
    return m if args.backend != "mock" or m.startswith("mock") else "mock-" + m.replace(":", "-")


def safe(name: str) -> str:
    return name.replace(":", "_").replace("/", "_")
