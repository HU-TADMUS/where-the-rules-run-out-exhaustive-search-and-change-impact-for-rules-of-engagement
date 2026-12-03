"""Mirror kb/**/*.yaml into kb_json/**/*.json for Pythons without pyyaml (the Mac-side runner)."""
import glob
import json
import os

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for fn in glob.glob(os.path.join(ROOT, "kb", "**", "*.yaml"), recursive=True):
    out = os.path.join(ROOT, "kb_json", os.path.relpath(fn, os.path.join(ROOT, "kb")))[:-5] + ".json"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(fn) as f, open(out, "w") as g:
        json.dump(yaml.safe_load(f), g, indent=1, default=str)
print("kb_json written")
