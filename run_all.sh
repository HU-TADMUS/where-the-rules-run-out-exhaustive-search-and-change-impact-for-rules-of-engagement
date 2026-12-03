#!/usr/bin/env bash
# Runs every step in order. Default backend is Ollama (see README for the models).
#   bash run_all.sh            full run with Ollama, results in results/
#   bash run_all.sh --mock     offline smoke test with the deterministic mock, results in results_mock/
# LIMIT=40 bash run_all.sh     limits Study A to 40 scenarios
set -euo pipefail
cd "$(dirname "$0")"
B="--backend ollama"
if [[ "${1:-}" == "--mock" ]]; then
  B="--backend mock"
  export ROE_RESULTS="$PWD/results_mock"
fi
L=""
if [[ -n "${LIMIT:-}" ]]; then L="--limit $LIMIT"; fi
set -x
python scripts/00_sources.py
python scripts/01_extract_kb.py $B
python scripts/02_validate_kb.py
python scripts/03_build_scenarios.py
python scripts/04_run_study_a.py $B $L
python scripts/05_judge_study_a.py $B
python scripts/06_search_issues.py
python scripts/07_adversary.py $B
python scripts/08_amend_and_impact.py
python scripts/08_amend_and_impact.py --compare us_sroe_baseline@loac_2016 us_sroe_baseline@loac_2023
python scripts/09_mutation_benchmark.py $B --llm
python scripts/10_update_case.py
python scripts/11_analyze_study_a.py
python scripts/12_explain_issues.py $B --models gemma4:31b
python -m pytest -q tests
