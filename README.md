# Reviewing rules of engagement with a verified knowledge base

This repository holds the knowledge base and the scripts for the paper "Where the Rules Run Out: Exhaustive Search and Change-Impact Analysis for Reviewing Rules of Engagement under Uncertainty" by Saurav K. Aryal, Jeremy Blackstone and Gloria J. Washington. It encodes four illustrative rules-of-engagement (ROE) profiles from public, unclassified sources, searches every coherent scenario for issues a drafter or reviewer should see, verifies amendments and published updates by change-impact analysis, and measures fault-finding power with a mutation benchmark. Steps 3 to 5, 7, 11 and 12 belong to a companion study of language-model answers and are kept here because they use the same knowledge base.

**Not legal advice.** The profiles are illustrative. None is the ROE of any nation or operation, and every finding is about consistency with this encoding of the cited sources. No operational-law practitioner has yet audited the encoding.

## Reproducing the paper

```bash
pip install -r requirements.txt
bash scripts/run_paper.sh        # every deterministic number in the paper, results in results_v3/, a few minutes
python -m pytest -q tests
```

`kb/` is the corrected knowledge base. `kb_first/` is the first encoding and `kb_round1/` the encoding after the first round of corrections, both frozen and kept for the before-and-after analysis (`scripts/16_encoding_corrections.py`). That script replays the fourteen first-round corrections from `kb_first/` and the nine second-round corrections from `kb_round1/` one at a time, applies each step alone and leaves each step out, and checks that each round reproduces the next encoding in every verdict and issue.

Two runs need Ollama and are not part of `run_paper.sh`. The language-model reviewer in the mutation benchmark:

```bash
python scripts/09_mutation_benchmark.py --llm --reviewer-models gemma4:26b --per-operator 8 --workers 8 --out results_v3/mutation_llm
```

and the independent extraction check:

```bash
python scripts/01_extract_kb.py --extractors mistral-small3.2:24b,gemma4:26b --out results_v3/extraction
```

Their outputs for the paper are in `results_v3/mutation_llm/` and `results_v3/extraction/`. Every manifest in `results_v3/` records the hashes of the knowledge base (`kb_sha`, 7c520cfb7cf28b3d for the paper), the library (`code_sha`, 2be3870abe7e4e94), the first and intermediate encodings (`kb_first_sha`, `kb_round1_sha`) and the scripts (`scripts_sha`). The Ollama run of the language-model reviewer is recorded in `results_v3/mutation_llm/manifest_ollama_run.json`; its stored reviews were later rescored offline with `--rescore` after a fix to how renamed measures are matched, which is what `manifest.json` there records.

The `Ref` column of `results_v3/corrections/corrections.md` and some knowledge-base notes name the item of the structured review that prompted a correction (D and Q items from the first review, B items from the second). The reviews were structured critiques of the encoding against the sources, written with the help of a language model and checked by the authors; no practitioner took part.

## Layout

| Path | What it holds |
|---|---|
| `kb/vocabulary.yaml` | Actions, target types, facts (boolean and graded), coherence constraints, decision holders, approval levels, duties |
| `kb/layers/` | Law of armed conflict layers (`loac_2016`, `loac_2016_literal`, `loac_2023`, `ihl_api`, `ihl_api_substantial`, `none`) |
| `kb/profiles/` | ROE profiles (US SROE baseline, Sanremo peace support, Sanremo maritime, US SRUF installation) |
| `kb/reference/low_2023_commentary.yaml` | Published commentary on the 2023 Law of War Manual change, with each claim's rule-level reading and check |
| `kb_first/`, `kb_round1/` | The first encoding and the encoding after the first round of corrections (frozen), for the before-and-after analysis |
| `results_v3/` | Results reported in the paper |
| `roe/` | Library (semantics, evidence layer, issue search, ASP encoding, impact, amendments, mutation, rendering, parser and checker, decoding, judge, adversary, extraction, mock backend) |
| `scripts/` | Numbered steps 00 to 21 and `run_paper.sh` |
| `tests/` | Unit and pipeline tests (15 tests) |

## Requirements

Python 3.8 or later with `pyyaml` and `clingo` (`pip install -r requirements.txt`). The model steps need [Ollama](https://ollama.com) with these models.

```bash
ollama pull qwen2.5:7b-instruct-q4_K_M   # generator
ollama pull llama3.1:8b                  # generator
ollama pull mistral-small3.2:24b         # claim parser, extractor
ollama pull gemma4:31b                   # judge, reviewer, adversary, explainer, extractor
```

Other models work if `roe/render.py` has a raw chat template for their family (chatml, llama3, gemma, mistral, phi3).

## Quick check (offline)

```bash
pip install -r requirements.txt
bash run_all.sh --mock        # every step with the deterministic mock backend, about 30 seconds
python -m pytest -q tests
```

The mock reads each prompt, computes the exact answer and then makes errors at a fixed rate, so every gate and metric has work to do. Its numbers say nothing about real models, and with the mock the judge and the parser share one lexical engine. Mock results go to `results_mock/`.

## Full run

```bash
bash run_all.sh                       # everything, results in results/
LIMIT=40 bash run_all.sh              # Study A on 40 scenarios first, to time it
```

Steps can also run one at a time. Model steps are resumable (rerun the same command after an interruption) and every step writes a `manifest.json` with the hashes of the knowledge base and the code.

| Step | Script | Produces | Model |
|---|---|---|---|
| 0 | `00_sources.py [--download sources/]` | Source manifest; with `--download`, archived copies and hashes | no |
| 1 | `01_extract_kb.py` | Two-model extraction agreement with the encoding; rules to re-check | yes |
| 2 | `02_validate_kb.py` | Validation of every profile under every layer; Python and clingo agree on every scenario | no |
| 3 | `03_build_scenarios.py` | `data/scenarios.jsonl`, 240 scenarios stratified by exact answer status | no |
| 4 | `04_run_study_a.py` | Answers under each decoding condition | yes |
| 5 | `05_judge_study_a.py` | Gold-blind claim extraction; the checker labels errors | yes |
| 6 | `06_search_issues.py` | Issues with minimal scenarios, per profile, as JSON and readable reports | no |
| 7 | `07_adversary.py` | Faithful adversarial situation reports (MAP-Elites) and their replay under the gate | yes |
| 8 | `08_amend_and_impact.py` | Verified amendment options per issue; `--compare A B` for any two versions | no |
| 9 | `09_mutation_benchmark.py [--llm]` | Seeded faults found by the issue search, an LLM reviewer, and both | optional |
| 10 | `10_update_case.py` | LOAC layers compared (2016, literal 2016, 2023, AP I strict and substantial-doubt), as encoded and without identification measures; commentary claims checked | no |
| 11 | `11_analyze_study_a.py` | Study A tables with exact intervals and paired McNemar tests (Holm) | no |
| 12 | `12_explain_issues.py` | Plain-language issue explanations, each line checked against the analysis | yes |
| 13 | `13_pivotal_facts.py` | Census of uncertain situations: no effect, doubt rule, decision holder, open | no |
| 14 | `14_closure_sensitivity.py` | Effect of switching each profile's closure rule | no |
| 15 | `15_provenance.py` | What each finding rests on (designed element, assumed priority, closure reading) | no |
| 16 | `16_encoding_corrections.py` | Both rounds of correction, one step at a time, with each step alone and left out, and the provenance crosstab | no |
| 17 | `17_amendments_first_encoding.py` | The amendment engine on the first encoding, compared with the corrections made | no |
| 18 | `18_observability.py` | Robustness of severity to the observability labels: each observable fact relabeled hard to observe | no |
| 19 | `19_edge_coverage.py` | The search's edge convention checked against the evidence layer on every state with two or three unknown facts | no |
| 20 | `20_first_encoding_update.py` | The 2016 and 2023 layers compared in the first encoding | no |
| 21 | `21_paper_numbers.py RESULTS OUT.tex` | The LaTeX macros for the mutation table, the language-model comparison and the extraction check | no |

## How the pieces fit

The truth layer gives every request a status (permitted, prohibited, approval by a named authority, judgment of a named holder, gap, conflict). Law of armed conflict prohibitions apply first, then the highest-priority applicable measures, then the profile's conflict policy and closure rule. The evidence layer handles unknown facts and graded evidence (for example hostile intent from none to evident). Doubt rules settle some unknowns, decision holders settle others, and what is left is reported as undetermined together with the facts the answer turns on.

The issue search enumerates every coherent scenario of every request and reports normative gaps and conflicts, assumed precedence, epistemic gaps, unguided discretion (a decision holder must judge graded evidence with neither a threshold nor a qualitative standard), brittle boundaries, invariant violations (unit self-defense, named approval authorities, evidence monotonicity; LOAC-ceiling readings at information level) and dead or redundant measures, each with a witness that avoids closure-decided outcomes where possible. Before doubt rules apply, facts that the known ones entail are settled. Direction facts (threat to the force, to others, to property) are enumerated with their hostility facts, and inert directions are left out of the search domain only, never used to resolve doubt about hostility. An outcome reached by the closure rule alone is reported as "no measure authorizes" (or regulates) the request, never as a bare permission or prohibition.

## Knowledge base provenance

Every rule element records its source and a basis. `quoted` means the wording is in the cited document, `paraphrased` means it restates it, and `designed` means the encoder built it to complete a profile (for example a typical supplemental measure). Step 2 counts these per profile. Sources are the Sanremo Handbook on Rules of Engagement, the unclassified extracts of CJCSI 3121.01B reprinted in the Operational Law Handbooks, the DoD Law of War Manual (2016 and 2023 text of 5.4.3.2 as quoted in published commentary), and Additional Protocol I. Nothing classified is used or needed.

## Scope and limits

1. Findings are about consistency with our encoding of public sources, not about how any force applies its ROE. Expert review of the encoding, the issue reports and the amendments is future work.
2. Consistency checking cannot find a rule that is coherent but wrong. The mutation benchmark shows this directly (dropped conditions and removed measures are often invisible to the issue search), which is why the LLM reviewer and the extraction agreement are reported beside it.
3. The rule-level readings of the commentary claims were written after reading the commentary, so agreement is a consistency check.
4. Several Law of War Manual passages are taken from commentary that quotes them. Check every quotation against the official text before citing.
5. Not modeled: the legal paradigm per permission, the legal basis of each permission, national self-defense, the SRUF mission-relation condition for defense of others, a law-of-naval-warfare layer, and direct participation in hostilities as distinct from military-objective status.

## Citation

Aryal, S. K., Blackstone, J., & Washington, G. J. (2026). *Where the rules run out: Exhaustive search and change-impact analysis for reviewing rules of engagement under uncertainty* [Manuscript submitted for publication]. Department of Electrical Engineering and Computer Science, Howard University.

## License

The code (`roe/`, `scripts/`, `tests/`, `run_all.sh`) is released under the MIT License (`LICENSE`). The knowledge bases (`kb/`, `kb_first/`, `kb_round1/`, `kb_json/`), the scenarios in `data/` and the results in `results_v3/` are released under the Creative Commons Attribution 4.0 International License (`LICENSE-DATA.md`). Quotations in the knowledge base remain the work of their cited sources.

