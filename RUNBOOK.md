# RUNBOOK: running agent-eval-harness phase by phase

## Project context

**What it is.** `ageval` is an evaluation harness for tool-using LLM agents. It runs an agent over 12 tasks that have known answers and a reference tool trace, then grades the whole trajectory, not just the final answer.

**Four scores per task:** success (answer correct), tool-call F1 (tool names used versus expected, as a multiset), step efficiency (`min(1, optimal/actual)` steps) and cost (tokens times price).

**The 12 tasks** (in `tasks/tasks.yaml`) run against a small in-memory world: 5 catalog items, 5 employees and 4 facts. Task families: catalog arithmetic (3), manager lookup (2), multi-hop manager's department (2), salary (1), stock sufficiency (2), fact retrieval (2).

**Three agents** (`src/ageval/agent.py`):
- `heuristic`: offline regex-routed reference agent. Expected 12/12 and 1.00 on every metric.
- `naive`: offline, deliberately flawed baseline. Expected about 0.58 success, to show the harness can tell good from bad.
- `claude`: the live LLM agent. **Being replaced by local Ollama `qwen3:8b` in Phase 5** (decision D1 in `log.md`).

**Flow:** `tasks.yaml` feeds an agent. The agent calls the tools in `tools.py` (calculator, catalog_lookup, employee_lookup, search) and records a trajectory. `scorer.py` grades it, `harness.py` prints the table and writes `reports/report_<agent>.json`, and `app/viewer.py` (Streamlit) shows the reports.

**Machine facts** (Phase 0): Apple M5, 16 GB RAM, Ollama 0.40.16 running on `localhost:11434` with `qwen3:8b` already pulled (8.2B, Q4_K_M, tools and thinking supported), colima Docker up, no `ANTHROPIC_API_KEY` (not needed after Phase 5).

**Where things are:**
- This file: the phase-by-phase plan, steps, expected results and gates.
- `log.md`: every change made while running this plan, with phase status.
- `CLAUDE.md`: orchestrator rules (stop at every phase end, log every change, evidence or it did not happen).

Every step is one command or one check. Run them from the repo root unless a step says otherwise.
Each phase ends with a **GATE**. Do not start the next phase until the gate passes.
Phase numbering was updated when the provider swap was added as Phase 5. Old Phases 5 to 9 are now 6 to 10.
"Expected" values for the naive agent were hand-traced from the code, not executed. Phase 3 is where they get confirmed.

Repo root: `/Users/karthiknimmala007/Documents/Codes1/agent-eval-harness`

## Phase map

| Phase | Goal | Needs network | Needs API key | Time box | Status |
|---|---|---|---|---|---|
| 0 | Pre-flight: requirements and blockers | no | no | 5 min | done |
| 1 | Setup: venv and install | pip only | no | 10 min | done |
| 2 | Baseline unit tests (6) | no | no | 5 min | done (needs `PYTHONPATH=src`) |
| 3 | Offline evals: heuristic and naive | no | no | 10 min | pending |
| 4 | Report-file verification | no | no | 5 min | pending |
| 5 | Provider swap: `claude` agent to Ollama `qwen3:8b` | no | no | 30 min | pending |
| 6 | Streamlit viewer | no | no | 10 min | pending |
| 7 | Docker (optional) | yes | no | 15 min | pending |
| 8 | Known-risk probes | no | no | 15 min | pending |
| 9 | Live local eval with `qwen3:8b` | no | no | 20 min | pending |
| 10 | Findings and cleanup | no | no | 10 min | pending |

Phases 6, 7 and 8 are independent of each other. They can run in parallel once Phase 5 passes.

---

## Phase 0: Pre-flight

```bash
cd /Users/karthiknimmala007/Documents/Codes1/agent-eval-harness
git status --short                         # expect: empty (RUNBOOK.md may show as untracked)
python3 --version                          # known: 3.15.0, too new, do not use for the install
/opt/homebrew/bin/python3.12 --version     # expect: Python 3.12.x
uv --version                               # expect: a version number (uv is at ~/.local/bin/uv)
ls ~/miniconda3/envs/personal/bin/python   # known: No such file. The Makefile default is dead.
echo "key set: ${ANTHROPIC_API_KEY:+yes}"  # known: blank. Only Phase 9 needs it.
docker --version                           # optional, only for Phase 7
```

Requirements, from the code:
- Python **>=3.11**. 3.12 is recommended and matches the Dockerfile.
- Runtime dependency: `pyyaml>=6.0`.
- Extras: `anthropic>=0.40` (live agent), `streamlit>=1.33` (viewer), `pytest>=8.0` (tests).
- Env vars: `ANTHROPIC_API_KEY` (live agent only). Optional: `AGEVAL_MODEL`, `AGEVAL_MAX_STEPS` (default 8), `AGEVAL_ROOT`.

**GATE 0:** Python 3.12 and `uv` both resolve. Otherwise install them before continuing.

---

## Phase 1: Setup

```bash
uv venv --python 3.12 .venv                                   # creates .venv (it is gitignored)
uv pip install --python .venv/bin/python -e ".[all]"          # installs ageval + anthropic + streamlit + pytest
.venv/bin/python -c "import ageval, yaml, anthropic, streamlit, pytest; print('imports ok', ageval.__version__)"
.venv/bin/ageval --help                                       # expect: usage with --agent {heuristic,naive,claude} and --limit
```

Use the venv for everything below. Either activate it with `source .venv/bin/activate`, or keep the explicit `.venv/bin/` prefixes. The Makefile needs the override:

```bash
make PY=.venv/bin/python PIP=.venv/bin/pip test     # smoke-check that make works with the override
```

**GATE 1:** the import line prints `imports ok 0.1.0` and `--help` shows both flags.

---

## Phase 2: Unit tests (6 tests, offline, no key)

The file is `tests/test_harness.py`. There is no pytest config, so this relies on the editable install from Phase 1.

> **Known problem on this machine (log.md, finding F-A):** the editable install's `.pth` file is marked `hidden` by the OS, so Python 3.12 ignores it and `import ageval` fails. Run every command in this runbook with `PYTHONPATH=src` set (`export PYTHONPATH=src` once per shell). Without it, the gate below fails with `ModuleNotFoundError`.

```bash
.venv/bin/python -m pytest -q                       # expect: 6 passed
.venv/bin/python -m pytest -v                       # same run, with each test name listed
```

Run each test on its own to see what it covers:

```bash
.venv/bin/python -m pytest -q tests/test_harness.py::test_answer_correct_numeric_tolerant                 # "75.5" and "75.50" match, "76" does not
.venv/bin/python -m pytest -q tests/test_harness.py::test_answer_correct_text_substring                   # "carol" matches, "dan" does not
.venv/bin/python -m pytest -q tests/test_harness.py::test_tool_prf_multiset                               # F1 = 1.0 on an exact multiset match
.venv/bin/python -m pytest -q tests/test_harness.py::test_step_efficiency_caps_at_one                     # (1,3)->1.0, (6,3)->0.5, (0,3)->0.0
.venv/bin/python -m pytest -q tests/test_harness.py::test_heuristic_solves_benchmark                      # 12/12, F1 1.0
.venv/bin/python -m pytest -q tests/test_harness.py::test_harness_discriminates_naive_below_heuristic     # naive < heuristic
```

Note: the last two tests run the full benchmark and write `reports/report_heuristic.json` and `reports/report_naive.json`. `reports/` is gitignored, so this is harmless.

**GATE 2:** `6 passed`, 0 failed. If a test fails, stop and diagnose before Phase 3.

---

## Phase 3: Offline evals (no key, deterministic)

```bash
.venv/bin/ageval --agent heuristic
```
Expected: 12 task rows, all ✅. Last line: `success_rate=1.000  mean_tool_f1=1.000  mean_step_eff=1.000  cost/task=$0.00000  total=$0.0000`.

```bash
.venv/bin/ageval --agent naive
```
Expected, hand-traced, README says "0.58":
- `success_rate` is about 0.583 (7 of 12). Failures: `cost_01`, `cost_02`, `cost_03`, `fact_01`, `fact_02`.
- `mean_tool_f1` is about 0.589.
- `mean_step_eff` is about 0.750.
- Cost is `$0` because the offline agents use no tokens.

Smaller runs and the equivalent entry points:

```bash
.venv/bin/ageval --agent heuristic --limit 3              # expect: 3 rows (cost_01..cost_03), all ✅
.venv/bin/python -m ageval.harness --agent heuristic      # same result as the console script
make PY=.venv/bin/python compare                          # runs heuristic then naive
```

**GATE 3:**
- Heuristic is exactly 1.000, 1.000, 1.000.
- Naive is strictly lower on success and F1.
- If the naive numbers differ from the hand-traced ones, record the actual numbers in Phase 10. Do not edit the code to match.

---

## Phase 4: Report-file verification

```bash
ls -la reports/                                           # expect: report_heuristic.json, report_naive.json
.venv/bin/python - <<'EOF'
import json
for a in ("heuristic", "naive"):
    r = json.load(open(f"reports/report_{a}.json"))
    assert set(r) >= {"agent", "summary", "rows", "trajectories"}, r.keys()
    s = r["summary"]
    assert s["n_tasks"] == len(r["rows"]) == 12
    row = r["rows"][0]
    for k in ("task_id", "success", "tool_f1", "step_efficiency", "n_steps", "optimal_steps", "cost_usd", "predicted", "gold"):
        assert k in row, k
    print(a, "ok", {k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()})
EOF
git status --short                                        # expect: only RUNBOOK.md (reports/ is ignored)
```

**GATE 4:** the script prints `heuristic ok` and `naive ok` with no assertion errors.

---

## Phase 5: Provider swap, `claude` agent to Ollama `qwen3:8b`

**Status: detail to be written at the start of Phase 5.** Outline only:
1. Replace the Anthropic client in `ClaudeAgent` (`src/ageval/agent.py`) with a call to the local Ollama server (`http://localhost:11434`, model `qwen3:8b`, native tool calling).
2. Decide how to handle qwen3 "thinking" output, so answers like "75.5" still score correctly.
3. Update `config.py`: model default, a base-URL env var, and cost of $0 for a local model. Decide what happens to the `anthropic` dependency.
4. Update the CLI choice, README and this runbook. Add key-free tests with the Ollama call mocked.
5. Gate: the baseline from Phases 2 to 4 still passes unchanged, and `--limit 2` against the real local model runs with no per-task errors.

---

## Phase 6: Streamlit viewer

It must be launched from the repo root, because it reads the relative path `reports/`. Phases 3 and 4 must have produced reports first.

```bash
.venv/bin/python -m streamlit run app/viewer.py --server.headless true --server.port 8501 &
VIEWER_PID=$!
sleep 6
curl -s http://localhost:8501/_stcore/health ; echo        # expect: ok
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8501/   # expect: 200
```

Then open http://localhost:8501 and check:
- Four metric tiles are shown.
- The per-task table has 12 rows.
- The trajectory inspector lets you pick a task and shows its prompt, final answer and each tool step.
- The report picker lets you switch between `heuristic` and `naive`.

Watch the terminal for a `use_container_width` deprecation warning from `app/viewer.py:40`. Newer Streamlit versions may warn or break there. If it fails, record it as a finding (Phase 10).

Stop only the process you started:

```bash
kill $VIEWER_PID
```

**GATE 6:** health returns `ok`, the page loads, and both reports display.

---

## Phase 7: Docker (optional)

```bash
docker info > /dev/null 2>&1 && echo "daemon up" || echo "daemon down"   # the context is colima; if down, run: colima start
docker build -t ageval:local .                                           # expect: success, needs network for pip
docker run --rm ageval:local                                             # default CMD: heuristic, expect 12/12
docker run --rm ageval:local --agent naive                               # expect: same numbers as Phase 3
docker run --rm -v "$PWD/reports-docker:/app/reports" ageval:local       # persists the report on the host
ls reports-docker/                                                       # expect: report_heuristic.json
```

Notes:
- The image holds `src/` and `tasks/` only. It has no tests, no viewer and no pytest.
- Reports inside the container are ephemeral unless you mount `/app/reports`.
- Clean up afterwards:
  ```bash
  rm -rf reports-docker
  docker rmi ageval:local
  ```

**GATE 7:** the container output matches the local heuristic and naive numbers.

---

## Phase 8: Known-risk probes

These do not fix anything. They confirm the weaknesses found while reading the code, so Phase 10 reports them with evidence.

**8.1 Text scoring is substring-based (false positive):**
```bash
.venv/bin/python -c "
from ageval.scorer import answer_correct as a
print('unknown vs gold no  ->', a('unknown', 'no', 'text'))          # expect True (false positive)
print('carolyn vs gold carol ->', a('carolyn', 'carol', 'text'))     # expect True (false positive)
print('3 widgets cost 75.5 vs 75.5 ->', a('3 widgets cost 75.5', '75.5', 'numeric'))  # expect False (reads the first number, 3)
"
```

**8.2 Empty task list crashes the CLI printer.** `AGEVAL_ROOT` points at a throwaway directory so your real `reports/` is untouched:
```bash
TMP=$(mktemp -d) && mkdir "$TMP/tasks" && printf 'tasks: []\n' > "$TMP/tasks/tasks.yaml"
AGEVAL_ROOT="$TMP" .venv/bin/ageval --agent heuristic; echo "exit=$?"    # expect: KeyError 'n_tasks', exit=1
rm -rf "$TMP"
```

**8.3 Live agent with no key.** Run it with the variable explicitly unset:
```bash
env -u ANTHROPIC_API_KEY .venv/bin/ageval --agent claude --limit 1; echo "exit=$?"
```
Expected: either a traceback at construction, or a table with a failed row. In the second case, check the `error` field in `reports/report_claude.json`. This probe may create that file. Delete it afterwards if you want a clean Phase 9: `rm -f reports/report_claude.json`.

**8.4 Search tool fragility:**
```bash
.venv/bin/python -c "
from ageval.tools import run_tool
print(run_tool('search', {'query': 'what year was Zephyr launched?'}))
print(run_tool('search', {'query': 'founded?'}))    # punctuation attached, likely no match
print(run_tool('nope', {}))                          # expect: unknown tool string, not an exception
"
```

**GATE 8:** each probe's observed output is noted in Phase 10, whether or not it matched the expectation.

---

## Phase 9: Live local eval (qwen3:8b via Ollama)

> **Stale until Phase 5 rewrites it:** the steps below were written for the hosted Claude API (API key, model ID, pricing). For the local model there is no key and no cost; the checks that matter are that the Ollama server is up, `qwen3:8b` is loaded, and no row has an `error`.

Do not run this phase without confirming the three pre-checks.

**Pre-checks:**
1. **Model ID.** `src/ageval/config.py:11` defaults to `claude-opus-4-8`. We have not verified that ID is valid. Check the current model list in the Anthropic docs, then set it explicitly:
   ```bash
   export AGEVAL_MODEL=<verified-model-id>
   ```
2. **Pricing.** `config.py:15` hardcodes $5 and $25 per million tokens. The reported cost is only correct if the chosen model has those prices. Treat the cost column as an estimate otherwise.
3. **Key.** Export it in the shell. There is no `.env` loader:
   ```bash
   export ANTHROPIC_API_KEY=...        # never paste it into a file or commit it
   ```

**Run, smallest first:**
```bash
rm -f reports/report_claude.json
.venv/bin/ageval --agent claude --limit 2        # 2 tasks only; costs a few cents at most
python3 - <<'EOF'
import json
r = json.load(open("reports/report_claude.json"))
print(r["summary"])
for row in r["rows"]:
    print(row["task_id"], row["success"], row["predicted"][:60])
for t in r["trajectories"]:
    print(t if isinstance(t, str) else {k: t[k] for k in t if k in ("task_id", "error", "hit_step_limit")})
EOF
```
- If any task shows an `error`, such as an authentication or model-not-found error, stop and fix that before the full run. Errors are swallowed per task, so a bad key still prints a normal-looking table with every row ❌ and $0.

**Full run, only after the 2-task run is clean:**
```bash
.venv/bin/ageval --agent claude
```
Check:
- No row has a non-null `error`. No row has `hit_step_limit` set.
- `total_cost_usd` is above 0. A cost of exactly 0 means the API was never reached.
- Scores will vary run to run, because no temperature or seed is set. Run it twice if you want a variance read.
- Compare against the heuristic (1.00) and the naive baseline (0.58). Look in the viewer: `.venv/bin/python -m streamlit run app/viewer.py`.
- Watch for a numeric false negative. A verbose answer like "3 widgets cost 75.5" is scored as 3 (probe 8.1).

**GATE 9:** the full run completes with zero per-task errors, and the results are noted with the model ID used.

---

## Phase 10: Findings and cleanup

Findings to record, with evidence from the phases above:

| # | Finding | Where | Seen in |
|---|---|---|---|
| 1 | Makefile default `PY`/`PIP` point to a non-existent conda env | `Makefile:1-2` | Phase 0 |
| 2 | README lists `.github/workflows/ci.yml`, which does not exist (no CI) | `README.md:131` | Phase 0 |
| 3 | README has a duplicate "Architecture" heading, and "5 families" omits the salary task | `README.md:17,60,107-111` | read |
| 4 | `architecture.html` has a placeholder `<title>` "[PROJECT NAME] Architecture Diagram" | `docs/assets/architecture.html:6` | read |
| 5 | Text scoring is a substring match, which gives false positives | `scorer.py:32` | 8.1 |
| 6 | Numeric scoring reads only the first number in the answer | `scorer.py:25-30` | 8.1 |
| 7 | An empty task list crashes `_print` | `harness.py:45` | 8.2 |
| 8 | Live-agent API errors are hidden in `traj.error` and not printed | `agent.py:90-91` | 8.3, 9 |
| 9 | Model ID and pricing are unverified and hardcoded | `config.py:11,15` | 8 |
| 10 | Tests write into the real `reports/` and are not hermetic | `tests/test_harness.py:31-` | Phase 2 |
| 11 | `use_container_width` may be deprecated in newer Streamlit | `app/viewer.py:40` | Phase 6 |
| 12 | Reports are overwritten per agent name, with no run history | `harness.py:38-39` | read |

Cleanup, to remove only what these phases created:

```bash
rm -rf reports-docker                  # Phase 7 only
docker rmi ageval:local               # Phase 7 only
git status --short                    # expect: only RUNBOOK.md (and nothing under reports/ or .venv/)
```

Keep `.venv/` and `reports/` if you want to re-run, since both are gitignored.

**GATE 10:** findings table updated with actual observed values, and `git status` shows no unintended changes.
