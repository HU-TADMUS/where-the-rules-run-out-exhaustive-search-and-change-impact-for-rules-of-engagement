#!/usr/bin/env bash
# Regenerates every deterministic result in the MOR manuscript from the frozen knowledge bases (kb/, kb_round1/,
# kb_first/). The language-model runs (the reviewer in the mutation benchmark and the extraction check) are separate
# and need Ollama; see README.
set -euo pipefail
cd "$(dirname "$0")/.."
export ROE_RESULTS="${ROE_RESULTS:-$PWD/results_v3}"
python scripts/export_kb_json.py
python scripts/02_validate_kb.py
python scripts/06_search_issues.py
python scripts/08_amend_and_impact.py
python scripts/09_mutation_benchmark.py --per-operator 0 --out "$ROE_RESULTS/mutation_all"
python scripts/09_mutation_benchmark.py --per-operator 8 --out "$ROE_RESULTS/mutation_sample"
python scripts/10_update_case.py
python scripts/13_pivotal_facts.py
python scripts/14_closure_sensitivity.py
python scripts/15_provenance.py
python scripts/16_encoding_corrections.py
python scripts/17_amendments_first_encoding.py
python scripts/18_observability.py
python scripts/19_edge_coverage.py
python scripts/20_first_encoding_update.py
python scripts/21_paper_numbers.py "$ROE_RESULTS" "$ROE_RESULTS/paper_numbers.tex"   # needs mutation_llm/ and extraction/ from the Ollama runs
echo "hashes:"; python -c "import json;d=json.load(open('$ROE_RESULTS/issues/manifest.json'));print({k: v for k, v in d.items() if k.endswith('_sha')})"
