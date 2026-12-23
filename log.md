# log.md: change log

Every file or environment change made while executing `RUNBOOK.md` is recorded here, phase by phase.
Format: `ID | action | path or target | what and why`. Actions: CREATED, MODIFIED, DELETED, INSTALLED, RAN (for notable commands with side effects).
See `git log` for what was committed and when.

## Decisions
- D1: The `claude` agent provider is replaced by a local Ollama model `qwen3:8b`. The swap happens in its own phase, after the unmodified baseline passes. (Decided 2026-12-22.)

## Phase plan (updated)
| Phase | Goal | Status |
|---|---|---|
| 0 | Pre-flight, `CLAUDE.md`, `log.md` | complete |
| 1 | Setup: venv and install | complete |
| 2 | Baseline unit tests (6) | complete (needs PYTHONPATH=src, see F-A) |
| 3 | Offline evals: heuristic and naive | pending |
| 4 | Report-file verification | pending |
| 5 | Provider swap: `claude` agent to Ollama `qwen3:8b` | pending |
| 6 | Viewer | pending |
| 7 | Docker (optional) | pending |
| 8 | Known-risk probes | pending |
| 9 | Live local eval with `qwen3:8b` | pending |
| 10 | Findings and cleanup | pending |

## Phase 0: Pre-flight

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 0.1 | CREATED | `RUNBOOK.md` | Phase-by-phase run guide with gates and all tests (written before this log existed; recorded here retroactively). Still describes the hosted `claude` agent and the old phase numbering. It gets updated in Phase 5. |
| 0.2 | CREATED | `CLAUDE.md` | Orchestrator rules adapted from the Orchestrator Playbook: roles, phase gates, logging rule, worker brief template, the qwen3:8b decision, known weaknesses. |
| 0.3 | CREATED | `log.md` | This file. |

Pre-flight worker results (read-only, no files or environment changed by the worker). The orchestrator re-checked the Ollama model list and git status itself.

| Check | Observed | Result |
|---|---|---|
| Ollama installed | `/usr/local/bin/ollama`, version 0.40.16, `/Applications/Ollama.app` present | PASS |
| Ollama server | Running on `127.0.0.1:11434` | PASS |
| `qwen3:8b` present | Yes: 8.2B parameters, Q4_K_M, 5,225,388,164 bytes. Capabilities: completion, tools, thinking. Context length 40960. | PASS |
| Hardware | Apple M5, 16 GB RAM, 251 GB free disk | PASS |
| Ports | 11434 held by ollama (expected), 8501 free | PASS |
| Docker daemon | Up (colima) | PASS |
| Git | Only `CLAUDE.md`, `RUNBOOK.md`, `log.md` are untracked. No tracked file modified. | PASS |

No installs, pulls or other environment changes were needed in Phase 0.

Notes for later phases:
- The model supports tool calling, so the agent loop can use Ollama's native tool API.
- It also supports "thinking" mode, which may produce long output. Phase 5 must decide how to handle it.
- 16 GB RAM is enough for an 8B Q4 model, but a long eval will be slower than the hosted API.

**Phase 0 status: COMPLETE.**

## Phase 1: Setup (venv and install)

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 1.1 | CREATED | `.venv/` (gitignored, 391 MB) | Python 3.12.14 virtualenv via `uv venv --python 3.12 .venv`. The default `python3` (3.15) and the Makefile's conda env are unusable. |
| 1.2 | INSTALLED | into `.venv/` | `uv pip install -e ".[all]"`: 52 packages, `ageval 0.1.0` editable. Key versions: pyyaml 6.0.5, anthropic 2.25.0, streamlit 1.69.0, pytest 9.2.0, pandas 3.1.2, numpy 2.5.5. `hatchling` is not installed in the venv (uv builds in an isolated env). |

Evidence (re-checked by a second run):
- `.venv/bin/python --version` gives `Python 3.12.14`.
- Import check prints `imports ok 0.1.0` (ageval, yaml, anthropic, streamlit, pytest).
- `.venv/bin/ageval --help` shows `--agent {heuristic,naive,claude}` and `--limit`.
- `git status --short` shows only `CLAUDE.md`, `RUNBOOK.md`, `log.md`. `.venv/` is ignored. No tracked file changed.

Notes for later phases:
- `anthropic` is still installed because it is part of the `[all]` extra. Phase 5 decides what to do with it.
- The venv has no `pip`. Use `uv pip ... --python .venv/bin/python` to install anything else.
- The CLI still offers only `heuristic`, `naive` and `claude`. There is no Ollama option until Phase 5.

**Phase 1 status: COMPLETE.**

## Phase 2: Baseline unit tests (unmodified code)

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 2.1 | MODIFIED | `RUNBOOK.md` | Added a "Project context" section at the top. Renumbered the phases: the provider swap is now Phase 5, so old Phases 5 to 9 are now 6 to 10. This includes gate labels, probe labels (7.x became 8.x) and cross-references. Added a Phase 5 outline stub, a status column in the phase map, and a "stale until Phase 5" banner on the live-eval phase. |
| 2.2 | CREATED | `.pytest_cache/` (5 files, gitignored) | Created by pytest. It includes an empty `lastfailed` from the failed bare run (see finding F-A). |
| 2.3 | CREATED | `tests/__pycache__/` (1 .pyc, gitignored) | Created by pytest. |
| 2.4 | CREATED | `reports/` (gitignored) | New directory. The benchmark tests write here. It did not exist before. |
| 2.5 | CREATED | `reports/report_heuristic.json` (11,537 bytes), `reports/report_naive.json` (9,602 bytes) | Written by `test_heuristic_solves_benchmark` and `test_harness_discriminates_naive_below_heuristic`. Each has 12 rows and 12 trajectories. |
| 2.6 | MODIFIED | `reports/report_heuristic.json` (now 2,501 bytes, 2 rows) | Ran `ageval --agent heuristic --limit 2` as a smoke test, which overwrote the full report with a 2-row one. Phase 3 regenerates the full report. `report_naive.json` was rewritten by a later pytest run, same content. |
| 2.7 | MODIFIED | `.venv/lib/python3.12/site-packages/_editable_impl_ageval.pth` (file flag) | `chflags nohidden` run once as a diagnostic (see F-A). The flag came back within 5 seconds, so this had no lasting effect. |
| 2.8 | RAN | scratch files | Two throwaway tests: a temp `.flagtest.*` directory inside the repo (created and removed in the same command), and a temp dir outside the repo. No leftover files. |
| 2.9 | MODIFIED | `RUNBOOK.md`, `log.md` | Prepared the docs for version control: removed absolute local paths and scratch-directory references, and neutralised session-specific wording. No technical content changed. |
| 2.10 | CREATED | `.claude/settings.local.json` (git-ignored, local only) | Sets empty commit and PR attribution, and makes `git push` ask for approval every time. Not part of the repository history. |
| 2.11 | MODIFIED | local commit history (before any push) | Rewrote the three unpushed docs commits to remove their message trailer, so each commit carries only the repository owner as author. File contents are unchanged. |

Evidence:
- With `PYTHONPATH=src`: `pytest -v` gives **6 passed** (run twice). Test names: `test_answer_correct_numeric_tolerant`, `test_answer_correct_text_substring`, `test_tool_prf_multiset`, `test_step_efficiency_caps_at_one`, `test_heuristic_solves_benchmark`, `test_harness_discriminates_naive_below_heuristic`. Each passes on its own in about 0.1 s.
- Report summaries (first full run):
  - heuristic: `n_tasks 12, success_rate 1.0, mean_tool_f1 1.0, mean_step_efficiency 1.0, total_cost_usd 0.0, total_tokens 0`
  - naive: `n_tasks 12, success_rate 0.5833, mean_tool_f1 0.589, mean_step_efficiency 0.75, total_cost_usd 0.0, total_tokens 0`
  - These match the hand-traced values from the code reading (7/12, 0.589, 0.750).
- `git status --short` still shows only `CLAUDE.md`, `RUNBOOK.md`, `log.md`.

### Finding F-A: the editable install does not work on this machine (needs a decision)
- **Symptom:** the gate command `python -m pytest -v` fails with `ModuleNotFoundError: No module named 'ageval'`. So does the `ageval` CLI script. Phase 1's import check passed at the time, and it fails now.
- **Cause (verified):** the editable-install file `.venv/lib/python3.12/site-packages/_editable_impl_ageval.pth` has the macOS `hidden` file flag. Python 3.12 deliberately ignores hidden `.pth` files, so `src/` never reaches `sys.path`.
- **What re-applies the flag:** something on this Mac. A new `.pth` file created inside this repo folder gets the flag within about 10 seconds. A `.md` file in the same folder does not, and a `.pth` in a system temp folder does not. So it depends on the folder (under `~/Documents`) and on `.pth` files. I did not identify the process. `chflags nohidden` fixed it for only a few seconds.
- **Workaround used for Phase 2 and later:** `export PYTHONPATH=src` (run from the repo root). Nothing was installed or changed in tracked files for this.
- **Options for the user:**
  1. Keep `PYTHONPATH=src` (current choice, no code change). It must be set in every shell, including the Makefile targets.
  2. Add `pythonpath = ["src"]` under `[tool.pytest.ini_options]` in `pyproject.toml`. That fixes `pytest` only, not the CLI, and is a tracked-file change.
  3. Move the venv outside `~/Documents` (for example `~/.venvs/ageval`). Not tested. The `.pth` would still be created, so it only helps if the flag comes from the folder.

Other notes:
- The 6 tests write into the real `reports/` directory (confirms finding 10 in the runbook).
- `src/ageval/__pycache__/` already existed before Phase 2.

**Phase 2 status: COMPLETE with workaround `PYTHONPATH=src`. The gate command as written (no workaround) fails, see F-A.**

## Version control

Branch: `docs/baseline-validation`, cut from `main` at `93a5c0f`. One commit per file, so each can be reviewed and reverted on its own:

| Commit | Files | Purpose |
|---|---|---|
| `docs: add CLAUDE.md with project conventions and working rules` | `CLAUDE.md` | Environment notes, commands, the local-model decision, working rules |
| `docs: add RUNBOOK.md for setting up and validating the harness` | `RUNBOOK.md` | Project context and the phase-by-phase run and test guide |
| `docs: add log.md recording the baseline validation (phases 0-2)` | `log.md` | Change log for pre-flight, setup and the baseline unit tests |

No source, test or task files are modified in these commits. The provider swap (Phase 5) will be committed separately, with its own tests.
