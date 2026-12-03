"""Step 0. Source manifest: every document the knowledge base cites, with its URL, the rules that cite it and the
basis of each (quoted, paraphrased, designed). With --download the public sources are fetched and hashed so the
quotes can be checked against a fixed copy (run this on a machine with open internet access).

  python scripts/00_sources.py [--download sources/]
"""
import argparse
import collections
import glob
import hashlib
import os
import sys
import time
import urllib.request

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C  # noqa: E402


def walk(obj, where, out):
    if isinstance(obj, dict):
        if "doc" in obj and ("basis" in obj or "url" in obj):
            out.append((where, obj))
        for k, v in obj.items():
            walk(v, "%s.%s" % (where, k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk(v, "%s[%s]" % (where, (v.get("id") if isinstance(v, dict) and "id" in v else i)), out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", default="", help="directory to fetch the cited URLs into")
    args = ap.parse_args()
    cites = []
    for fn in sorted(glob.glob(os.path.join(C.ROOT, "kb", "**", "*.yaml"), recursive=True)):
        with open(fn) as f:
            walk(yaml.safe_load(f), os.path.relpath(fn, C.ROOT), cites)
    docs = collections.OrderedDict()
    for where, s in cites:
        key = (s["doc"], s.get("url"))
        d = docs.setdefault(key, {"doc": s["doc"], "url": s.get("url"), "cited_by": [], "basis": collections.Counter()})
        d["cited_by"].append(where)
        d["basis"][s.get("basis", "?")] += 1
    with open(os.path.join(C.ROOT, "kb", "reference", "low_2023_commentary.yaml")) as f:
        for c in yaml.safe_load(f)["claims"]:
            s = c["source"]
            docs.setdefault(("ref", s["url"]), {"doc": "%s, %s" % (s["author"], s["title"]), "url": s["url"],
                                       "cited_by": [], "basis": collections.Counter()})["cited_by"].append("reference:" + c["id"])
    if args.download:
        os.makedirs(args.download, exist_ok=True)
        for key, d in docs.items():
            if not d["url"]:
                continue
            try:
                req = urllib.request.Request(d["url"], headers={"User-Agent": "Mozilla/5.0 (research source archive)"})
                data = urllib.request.urlopen(req, timeout=60).read()
                h = hashlib.sha256(data).hexdigest()
                ext = ".pdf" if data[:4] == b"%PDF" else ".html"
                with open(os.path.join(args.download, h[:16] + ext), "wb") as f:
                    f.write(data)
                d.update(sha256=h, bytes=len(data), file=h[:16] + ext, fetched=time.strftime("%Y-%m-%d"))
            except Exception as e:                      # keep going; record the failure
                d["fetch_error"] = str(e)[:200]
    rows = [dict(d, basis=dict(d["basis"])) for d in docs.values()]
    C.write_json(os.path.join(C.ROOT, "kb", "sources_manifest.json"), rows)
    md = ["# Sources cited by the knowledge base", "", "Where a document has no public copy of its own, the URL is the "
          "page where its wording was checked (for example a commentary that quotes the Manual).", "",
          "| Document | URL | Citations | Basis |", "|---|---|---|---|"]
    md += ["| %s | %s | %d | %s |" % (r["doc"], r["url"] or ("(designed by the encoder)" if r["doc"] == "encoder" else
                                                            "(no URL; add one)"), len(r["cited_by"]),
                                      ", ".join("%s %d" % kv for kv in sorted(r["basis"].items()))) for r in rows]
    C.write_text(os.path.join(C.RESULTS, "kb", "sources.md"), "\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
