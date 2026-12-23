# log.md: change log

Every file or environment change made while executing `RUNBOOK.md` is recorded here, phase by phase.
Format: `ID | action | path or target | what and why`. Actions: CREATED, MODIFIED, DELETED, INSTALLED, RAN (for notable commands with side effects).
Nothing in this log has been committed to git unless a row says so.

## Decisions
- D1: The `claude` agent provider is replaced by a local Ollama model `qwen3:8b`. The swap happens in its own phase, after the unmodified baseline passes. (User request, 2026-12-22.)

## Phase plan (updated)
| Phase | Goal | Status |
|---|---|---|
| 0 | Pre-flight, `CLAUDE.md`, `log.md` | complete |
| 1 | Setup: venv and install | complete |
| 2 | Baseline unit tests (6) | complete (needs PYTHONPATH=src, see F-A) |
| 3 | Offline evals: heuristic and naive | complete |
| 4 | Report-file verification | complete |
| 5 | Provider swap: `claude` agent to Ollama `qwen3:8b` | complete (branch feat/ollama-agent, pushed) |
| 6 | Viewer | complete |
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

**Phase 0 status: COMPLETE. Waiting for the user's go-ahead for Phase 1.**

## Phase 1: Setup (venv and install)

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 1.1 | CREATED | `.venv/` (gitignored, 391 MB) | Python 3.12.14 virtualenv via `uv venv --python 3.12 .venv`. The default `python3` (3.15) and the Makefile's conda env are unusable. |
| 1.2 | INSTALLED | into `.venv/` | `uv pip install -e ".[all]"`: 52 packages, `ageval 0.1.0` editable. Key versions: pyyaml 6.0.5, anthropic 2.25.0, streamlit 1.69.0, pytest 9.2.0, pandas 3.1.2, numpy 2.5.5. `hatchling` is not installed in the venv (uv builds in an isolated env). |

Evidence (worker report, re-checked by the orchestrator):
- `.venv/bin/python --version` gives `Python 3.12.14`.
- Import check prints `imports ok 0.1.0` (ageval, yaml, anthropic, streamlit, pytest).
- `.venv/bin/ageval --help` shows `--agent {heuristic,naive,claude}` and `--limit`.
- `git status --short` shows only `CLAUDE.md`, `RUNBOOK.md`, `log.md`. `.venv/` is ignored. No tracked file changed.

Notes for later phases:
- `anthropic` is still installed because it is part of the `[all]` extra. Phase 5 decides what to do with it.
- The venv has no `pip`. Use `uv pip ... --python .venv/bin/python` to install anything else.
- The CLI still offers only `heuristic`, `naive` and `claude`. There is no Ollama option until Phase 5.

**Phase 1 status: COMPLETE. Waiting for the user's go-ahead for Phase 2.**

## Phase 2: Baseline unit tests (unmodified code)

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 2.1 | MODIFIED | `RUNBOOK.md` | Added a "Project context" section at the top. Renumbered the phases: the provider swap is now Phase 5, so old Phases 5 to 9 are now 6 to 10. This includes gate labels, probe labels (7.x became 8.x) and cross-references. Added a Phase 5 outline stub, a status column in the phase map, and a "stale until Phase 5" banner on the live-eval phase. A copy of the old file is in the scratchpad at `/private/tmp/claude-501/s/119941248403/scratchpad/RUNBOOK.before.md`. |
| 2.2 | CREATED | `.pytest_cache/` (5 files, gitignored) | Created by pytest. It includes an empty `lastfailed` from the failed bare run (see finding F-A). |
| 2.3 | CREATED | `tests/__pycache__/` (1 .pyc, gitignored) | Created by pytest. |
| 2.4 | CREATED | `reports/` (gitignored) | New directory. The benchmark tests write here. It did not exist before. |
| 2.5 | CREATED | `reports/report_heuristic.json` (11,537 bytes), `reports/report_naive.json` (9,602 bytes) | Written by `test_heuristic_solves_benchmark` and `test_harness_discriminates_naive_below_heuristic`. Each has 12 rows and 12 trajectories. |
| 2.6 | MODIFIED | `reports/report_heuristic.json` (now 2,501 bytes, 2 rows) | The orchestrator ran `ageval --agent heuristic --limit 2` as a smoke test, which overwrote the full report with a 2-row one. Phase 3 regenerates the full report. `report_naive.json` was rewritten by the orchestrator's later pytest run, same content. |
| 2.7 | MODIFIED | `.venv/lib/python3.12/site-packages/_editable_impl_ageval.pth` (file flag) | `chflags nohidden` run once as a diagnostic (see F-A). The flag came back within 5 seconds, so this had no lasting effect. |
| 2.8 | RAN | scratch files | Two throwaway tests: a temp `.flagtest.*` directory inside the repo (created and removed in the same command), and a temp dir outside the repo. No leftover files. Worker snapshots are in the scratchpad: `phase2_before.txt`, `phase2_after.txt`. |

Evidence:
- With `PYTHONPATH=src`: `pytest -v` gives **6 passed** (worker run, then re-run by the orchestrator). Test names: `test_answer_correct_numeric_tolerant`, `test_answer_correct_text_substring`, `test_tool_prf_multiset`, `test_step_efficiency_caps_at_one`, `test_heuristic_solves_benchmark`, `test_harness_discriminates_naive_below_heuristic`. Each passes on its own in about 0.1 s.
- Report summaries (from the worker, first full run):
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

**Phase 2 status: COMPLETE with workaround `PYTHONPATH=src`. The gate command as written (no workaround) FAILS, see F-A. Waiting for the user's go-ahead for Phase 3.**

## Version control (phases 0-2)

Branch `docs/baseline-validation`, cut from `main` at `93a5c0f`. Pushed (see V.10).

| ID | Action | Target | What and why |
|---|---|---|---|
| V.1 | COMMITTED | `CLAUDE.md`, `RUNBOOK.md`, `log.md` | Three docs commits, one per file, plus one follow-up log commit. |
| V.2 | MODIFIED | `LICENSE` | `LICENSE` had been deleted in the working tree. Restored it and added a second copyright line for Karthik Nimmala below the original. The original notice is kept because MIT requires it in copies of the work. |
| V.3 | MODIFIED | `pyproject.toml` | Author set to Karthik Nimmala. Distribution name changed from `ageval` to `agent-eval`. The import package and the `ageval` CLI are unchanged. |
| V.4 | MODIFIED | `RUNBOOK.md`, `log.md` | Committed the working-tree versions as they were, at the owner's request. |
| V.5 | MODIFIED | `README.md` | Rewrote in new wording. Fixed the duplicate Architecture heading, the missing salary task, the conda-only setup and the reference to CI workflows that no longer exist. Removed the personal framing section. Scores and sample output re-checked against the Phase 2 naive report. |
| V.6 | CONFIG | `.claude/settings.local.json` (git-ignored) | Empty commit and PR attribution, and `git push` asks for approval every time. |
| V.7 | CONFIG | git remotes | Renamed `origin` (the original author's repo) to `upstream`. Added `origin` = `github.com/knimmala007/agentic-eval-harness-` (public, admin access, created by the owner with an auto-generated Initial commit holding a README, an Apache-2.0 LICENSE and a Python .gitignore). |
| V.8 | MERGED | local `main` at `5fffd97` | Merged the remote Initial commit into `main` with `--allow-unrelated-histories -X ours`, done in a temporary worktree so the working files were untouched. The merge tree is identical to the previous `main`: our MIT `LICENSE`, `README.md` and `.gitignore` were kept, and the Apache-2.0 LICENSE and template .gitignore exist only in history. |
| V.9 | PUSHED | `origin/main` | Fast-forward `16b4917..5fffd97`. No force-push, nothing overwritten. |
| V.10 | PUSHED | `origin/docs/baseline-validation` | New branch at `45809ad`, the 10 phase 0-2 commits. A pull request into `main` is possible but not opened yet. |

Authorship check on the pushed history: 12 commits by `knimmala007`, 6 by Taimour Abdul Karim. No commit by `knimmala007` has a `Co-Authored-By` or "Generated with" line. Three of the original author's commits (`3733b29`, `206cabe`, `93a5c0f`) contain such lines. They are published upstream history and were left unchanged.

| V.11 | PUSHED | `origin/feat/ollama-agent` at `58d3d98` | New branch with the four Phase 5 code commits (`83fdec3`, `f1c3a7b`, `f453eec`, `58d3d98`), on top of the ten docs commits. No force-push. |
| V.12 | COMMITTED and PUSHED | `CLAUDE.md`, `RUNBOOK.md`, `log.md` on `feat/ollama-agent` | The Phase 3 to 5 documentation updates, one commit per file, pushed to the same branch. |

| V.13 | COMMITTED and PUSHED | `feat/ollama-agent` | The viewer fix (`aad5b0d`) and the Phase 6 documentation updates to `RUNBOOK.md` and `log.md`, one commit per file. No force-push. |

No pull request is open. `main` still holds only the original history plus the bootstrap merge.

## Phase 3: Offline evals (heuristic and naive, unmodified code)

| ID | Action | Path or target | What and why |
|---|---|---|---|
| 3.1 | MODIFIED | `reports/report_heuristic.json` (gitignored) | Overwritten by the full 12-task run. It went from the 2-row smoke-test report (2,501 bytes) to 11,537 bytes, 12 rows. |
| 3.2 | MODIFIED | `reports/report_naive.json` (gitignored) | Rewritten by the full run and by `make compare`. Same size (9,602 bytes) as before. |
| 3.3 | RAN | scratch captures outside the repo | Command output saved for comparison (`h.txt`, `n1.txt`, `n2.txt` in the session scratchpad). Nothing in the repo. |

Commands run, all with `PYTHONPATH=src` (finding F-A), all exit 0:
- `ageval --agent heuristic --limit 3`: 3 rows, all pass.
- `python -m ageval.harness --agent heuristic --limit 1`: 1 row, passes (the `-m` entry point works).
- `make PY=.venv/bin/python compare`: heuristic then naive on all 12 tasks.
- Final full runs of `ageval --agent heuristic` and `ageval --agent naive`.
- A second naive run, diffed against the first: byte-identical, so both offline agents are deterministic.

Results (worker run, then checked by the orchestrator from the report files):

| Agent | success | tool F1 | step eff | cost | failing tasks |
|---|---|---|---|---|---|
| heuristic | 1.000 (12/12) | 1.000 | 1.000 | $0 | none |
| naive | 0.583 (7/12) | 0.589 | 0.750 | $0 | `cost_01`, `cost_02`, `cost_03`, `fact_01`, `fact_02` |

Naive failure details: it guesses `37.5`, `29` and `44` on the three cost tasks (it ignores the other items), and answers `2000` on both fact tasks without calling `search`. It passes `mgr_01` and `mgr_02` but with a repeated lookup (efficiency 0.50), and passes `hop_01` and `hop_02` after one hop (tool F1 0.67).

Both match the values hand-traced during code reading and the README. No deviations. No tracked file was changed by this phase.

Gate 3: PASS. Heuristic is exactly 1.000 on all three metrics and naive is strictly lower on success and F1.

**Phase 3 status: COMPLETE. Waiting for the user's go-ahead for Phase 4.**

## Phase 4: Report-file verification

No files were created, modified or deleted in this phase. The worker only read `reports/report_heuristic.json`, `reports/report_naive.json` and `tasks/tasks.yaml`.

| Check | heuristic | naive |
|---|---|---|
| Top-level keys are exactly `agent`, `summary`, `rows`, `trajectories`, and `agent` matches the file name | PASS | PASS |
| `summary` has all 7 keys; `n_tasks` = rows = trajectories = 12 | PASS | PASS |
| Each row has the 9 required keys, `success` is a bool, `tool_f1` and `step_efficiency` are within [0, 1] | PASS | PASS |
| Task ids, `gold` and `optimal_steps` match `tasks/tasks.yaml`, same order | PASS (12/12) | PASS (12/12) |
| Summary equals the values recomputed from the rows | PASS (1.0 / 1.0 / 1.0 / $0) | PASS (0.5833 / 0.589 / 0.75 / $0) |
| Steps per trajectory equal the row's `n_steps` | PASS (0 mismatches) | PASS (0 mismatches) |
| Substring-scoring false positives or negatives on these runs | none | none |

Observations:
- Rows carry six extra keys beyond the required nine: `error`, `hit_step_limit`, `input_tokens`, `output_tokens`, `tool_precision`, `tool_recall`. No row has an `error` or `hit_step_limit` set.
- Trajectory keys are `final_answer`, `prompt`, `steps`, `task_id`. Each step has `args`, `result`, `tool`. There is no per-trajectory token count (it is in the rows).
- Cost and tokens are 0 in both reports, as expected for non-LLM agents.
- The substring false-positive weakness is real in the code but did not trigger on these 12 tasks. Probe 8.1 in Phase 8 demonstrates it directly.

Gate 4: PASS.

**Phase 4 status: COMPLETE. Waiting for the user's go-ahead for Phase 5 (the first phase that changes code).**

## Phase 5: Provider swap, `claude` agent to Ollama `qwen3:8b`

Work was done on branch `feat/ollama-agent` (cut from `docs/baseline-validation` at `45809ad`) in a separate worktree. Four commits, pushed to `origin/feat/ollama-agent` (V.11). The orchestrator re-checked the diff, the commit messages, the test run and one live task itself.

| ID | Action | Target | What and why |
|---|---|---|---|
| 5.1 | CREATED | branch `feat/ollama-agent` | Keeps the verified baseline untouched. |
| 5.2 | CREATED, then REMOVED | git worktrees `wt-phase5` and `wt-main` in the session scratchpad | Isolated checkouts for the Phase 5 work and for the history merge. Removed at the end of the phase; the branches and commits remain. |
| 5.3 | COMMITTED `83fdec3` | `src/ageval/agent.py`, `config.py`, `tools.py`, `harness.py` | `OllamaAgent` replaces `ClaudeAgent`. Standard library only (`urllib`). POST `/api/chat` with `stream: false`, `think: false`, `temperature: 0`, `seed: 0`, `num_predict: 1024`, request timeout 300 s. Same loop, step limit and error handling as before. `<think>` blocks stripped from answers. Start-up check of `/api/tags` that fails with a clear message if the server is down or the model is missing. `ollama_tools()` replaces `anthropic_tools()`. `config.py`: model default `qwen3:8b`, URL from `AGEVAL_OLLAMA_URL` or `OLLAMA_HOST`, Anthropic prices removed, `cost_usd()` always 0.0. CLI choices are now `heuristic`, `naive`, `ollama`. |
| 5.4 | COMMITTED `f1c3a7b` | `tests/test_ollama_agent.py` (new, 145 lines) | 8 tests with a fake local server: two-turn tool loop, string arguments, `<think>` stripping, step limit, HTTP error, mid-run disconnect, server unreachable, model missing. |
| 5.5 | COMMITTED `f453eec` | `pyproject.toml`, `Dockerfile`, `Makefile` | Removed the `claude` extra and the `anthropic` dependency (`all` is now app + dev) and the matching keywords. Dockerfile installs `.` with no extra and notes how to reach the host's Ollama. Make target `claude` renamed `ollama`. The distribution name is unchanged. |
| 5.6 | COMMITTED `58d3d98` | `README.md` | Replaced the `claude` agent row, description and quickstart with the Ollama agent. Score marked "not recorded yet". |
| 5.7 | MODIFIED (uncommitted) | `RUNBOOK.md`, `CLAUDE.md`, `log.md` | Phase 5 section rewritten as done, Phase 9 and probe 8.3 rewritten for the local model, API-key references removed, decision text updated. |
| 5.8 | CREATED | `reports/report_ollama.json` (inside the removed worktree, gitignored) | Output of the live `--limit 2` check. Not kept. |

Evidence:
- Diff: 9 files, +267 / -67. `scorer.py`, `tasks.yaml`, the heuristic and naive agents and `app/viewer.py` are untouched.
- `pytest`: **14 passed** (6 old, 8 new), run by the worker and again by the orchestrator.
- Offline baselines unchanged: heuristic 1.000 / 1.000 / 1.000, naive 0.583 / 0.589 / 0.750.
- Live `ageval --agent ollama --limit 2` against the real `qwen3:8b`: **2/2 correct**, tool F1 1.00, step efficiency 1.00, `error` None on both rows, no step limit hit. 21.3 s for two tasks (about 10 s each). Tool calls were `catalog_lookup` twice then `calculator`, with the right arguments. Tokens per task: about 1,240 in and 80 out. A single-task re-run by the orchestrator also passed (`cost_01`, 75.5).
- `grep -rniE "anthropic|claude"` over `src`, `tests`, `pyproject.toml`, `Dockerfile`, `Makefile` and `README.md`: no matches.
- Commit messages: 0 trailers. They mention "Anthropic client" and "claude agent" only to describe what was removed.

Deviations and notes:
- A system message is now the first item in the chat history, because Ollama has no separate system parameter. `SYSTEM` itself is unchanged.
- The model check also accepts `<name>:latest` when the configured name has no tag.
- `OLLAMA_URL` is read once at import time. `OllamaAgent` also accepts `base_url=` (used by the tests).
- Per-row report fields contain only `total_tokens`. The input/output split was read from a separate live run, not from the report.
- The string-arguments and `<think>`-stripping paths are exercised only by the fake-server tests; the live model never triggered them.
- `test_harness.py` still writes into `reports/`, as before. The new tests do not.
- The known scoring weaknesses were intentionally left alone.

Gate 5: PASS.

**Phase 5 status: COMPLETE on branch `feat/ollama-agent` (pushed, not merged, no PR open). Waiting for the user's go-ahead for Phase 6.**

## Phase 6: Streamlit viewer

Checked on branch `feat/ollama-agent` against the existing `report_heuristic.json` and `report_naive.json` (12 rows each). Streamlit 1.69.0, pandas 3.1.2. The check itself did not modify `app/viewer.py`; the two findings were fixed afterwards (6.3).

| ID | Action | Target | What and why |
|---|---|---|---|
| 6.1 | RAN | `streamlit run app/viewer.py` on port 8501 (headless, usage stats off) | Started by the worker, health-checked, then stopped by its process id. Port 8501 is free again and no streamlit process is running. |
| 6.2 | CREATED | scratch files outside the repo | Test scripts and logs in the session scratchpad (`apptest.py`, `neg.py`, `apptest.err`, `viewer.log`). A throwaway temp directory for the no-reports test was created and removed. |
| 6.3 | MODIFIED and COMMITTED `aad5b0d` | `app/viewer.py` (2 lines) | Fixed F-B and F-C at the owner's request: `use_container_width=True` became `width="stretch"` on the results table, and the empty-state hint now says `naive`/`ollama` instead of `naive`/`claude`. Commit is on `feat/ollama-agent` and was pushed with V.13. |

No tracked or repo file changed during the check itself (`git status` empty). Entry 6.3 below is the follow-up fix.

Results:

| Check | Result |
|---|---|
| Headless render with Streamlit's `AppTest`, default report (heuristic) | PASS: no exceptions, 4 metrics (100% / 1.00 / 1.00 / $0.00000), table with 12 rows, 12 tasks in the picker |
| Switch to the naive report | PASS: metrics change to 58% / 0.59 / 0.75 / $0.00000 |
| Trajectory inspector, all 12 tasks in both reports | PASS: no exception on any combination. `cost_01` shows catalog_lookup, catalog_lookup, calculator for heuristic. For naive it shows 1 step and the wrong answer `37.5`, and `fact_01` / `fact_02` show "No tool calls" |
| Live server | PASS: `/_stcore/health` returns `ok` after 2 s, `/` returns 200 |
| Launched with no reports present | PASS: shows the "No reports" warning and stops cleanly, no exception |

Findings (not fixed; each is a separate approved change):
- **F-B (FIXED in `aad5b0d`)** `app/viewer.py:40`: `st.dataframe(..., use_container_width=True)` is deprecated. Streamlit 1.69.0 still accepts it and prints "Please replace `use_container_width` with `width`" on every run. The announced removal date (2025-12-31) has passed, so it may stop working in a later release. Fix: `width="stretch"`.
- **F-C (FIXED in `aad5b0d`)** `app/viewer.py:21`: the "No reports" message still says "(or `naive`/`claude`)". After Phase 5 the live agent is `ollama`, so the hint is wrong.
- The viewer reads the relative path `reports/`, so it must be started from the repo root.
- The live-server check did not open a browser session, so the deprecation warning appears only in the headless render output, not in the server log.

Fix verification (worker, then re-checked by the orchestrator): the diff is exactly the two one-line changes. A headless render before the fix printed the `use_container_width` deprecation warning 6 times; after it, 0 times. 0 exceptions, 4 metrics, table (12, 8), the naive report still shows 58% / 0.59 / 0.75, and the no-reports warning now reads `naive`/`ollama`. `pytest` 14 passed. The commit message has no trailers.

Gate 6: PASS.

**Phase 6 status: COMPLETE. Waiting for the user's go-ahead for Phase 7 (Docker, optional).**
