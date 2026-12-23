# Agent Eval Harness

A small harness for answering one question: **did the agent actually do the job, and how well?**

It runs a tool-calling agent through a set of multi-step tasks where the correct answer and the ideal sequence of tool calls are already known. Each run is graded on four things: whether the task succeeded, whether the right tools were used, how many steps it took, and what it cost. Together these show whether an agent is ready to be trusted, which a pass/fail on the final answer alone cannot do.

Grading only the final answer hides how the agent got there. This harness scores the whole trajectory, so an agent that reaches the right answer in 8 wandering steps for $0.40 scores lower than one that reaches it in 3 steps for $0.05.

---

## Architecture

![architecture](docs/assets/architecture.png)

An interactive version that can be exported is in [`docs/assets/architecture.html`](docs/assets/architecture.html).

```
tasks/tasks.yaml          agent (heuristic, naive or ollama)
  prompt                       │  tool-use loop, records the trajectory
  gold answer                  ▼
  expected tool trace     ┌──────────────┐    tools.py: calculator, catalog_lookup,
  optimal steps  ───────► │  Trajectory  │◄── employee_lookup, search (deterministic world)
                          │ steps+tokens │
                          └──────┬───────┘
                                 │  scorer.py: success, tool F1, step efficiency, cost
                                 ▼
            reports/report_<agent>.json  ──►  CLI table, Streamlit trajectory viewer
```

## What gets measured

| Metric | What it tells you |
|---|---|
| **Success rate** | Whether the final answer is right. Numbers match within a small tolerance, text matches by substring. |
| **Tool-call accuracy** | Precision, recall and F1 of the tools called, compared as a multiset against the reference trace. |
| **Step efficiency** | `optimal_steps / actual_steps`, capped at 1.0. Low values mean the agent looped or repeated itself. |
| **Cost per task** | Token cost in USD. Always $0 for the local Ollama agent; the tokens are still counted. |

---

## The three agents

All three are graded by the same scorer and run on the same 12 tasks.

| Agent | What it is | success | tool F1 | step eff | cost/task |
|---|---|---|---|---|---|
| `heuristic` | A competent reference agent that routes each prompt with rules. Runs offline. | 1.00 | 1.00 | 1.00 | $0.00 |
| `naive` | A deliberately weak baseline: it guesses at arithmetic, stops after one hop of a multi-hop question, repeats lookups and answers facts from memory. Runs offline. | 0.58 | 0.59 | 0.75 | $0.00 |
| `ollama` | A real tool-calling loop against a local Ollama server (default model `qwen3:8b`). No API key, no cost. | not recorded yet | | | $0.00 |

The `naive` agent is flawed on purpose. Its low score is the point: an evaluation is only useful if it can tell a good agent from a bad one.

```
$ ageval --agent naive
task        ok  toolF1   eff  steps     cost$  pred / gold
cost_01      ❌    0.50  1.00   1/3    0.00000  '37.5' / 75.5      # guessed, ignored the 2nd item
hop_01       ✅    0.67  1.00   1/2    0.00000  'Engineering'      # skipped a hop, right by luck
mgr_01       ✅    0.67  0.50   2/1    0.00000  'carol'            # repeated lookup, efficiency 0.5
fact_01      ❌    0.00  0.00   0/1    0.00000  '2000' / 1993      # answered from memory, no search
...
success_rate=0.583  mean_tool_f1=0.589  mean_step_eff=0.750
```

---

## Getting started

You need Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[all]"          # package, Streamlit, pytest

# offline, nothing else needed
ageval --agent heuristic
ageval --agent naive
python -m streamlit run app/viewer.py    # run from the repo root

# live agent: a local model through Ollama (no API key, no cost)
ollama pull qwen3:8b
ollama serve                     # skip if the Ollama app is already running
ageval --agent ollama --limit 2

# tests
python -m pytest -q
```

The Ollama agent reads `AGEVAL_MODEL` (default `qwen3:8b`) and `AGEVAL_OLLAMA_URL` (falls back to `OLLAMA_HOST`, default `http://localhost:11434`). It checks that the server is up and the model is pulled before the first task, and stops with a clear message if not.

`--limit N` runs only the first N tasks. Every run writes `reports/report_<agent>.json`, which holds the summary, the per-task scores and the full trajectories. The viewer reads those files, so run an agent first.

A `Dockerfile` is included for running the offline agents in a container (the live agent needs the host's Ollama, e.g. `-e AGEVAL_OLLAMA_URL=http://host.docker.internal:11434`): `docker build -t ageval . && docker run --rm ageval`.

---

## The benchmark

`tasks/tasks.yaml` has 12 tasks in six groups, all using multiple tool calls:

- **Catalog arithmetic** (3): "What is the total cost of 3 widgets and 2 gadgets?" needs a lookup per item, then the calculator.
- **Manager lookup** (2): "Who is Alice's manager?"
- **Multi-hop** (2): "Which department is Alice's manager in?" needs two chained lookups.
- **Salary** (1): "What is Carol's salary?"
- **Stock check** (2): "Is there enough stock for 10 cogs?"
- **Fact retrieval** (2): "What year was Acme Corp founded?" needs a search.

Each task defines its `gold` answer, an `answer_type` (numeric or text), `expected_tools` (the ideal set of calls) and `optimal_steps`. To evaluate an agent on your own domain, add tasks and tools in the same format.

---

## Project layout

```
agent-eval-harness/
├── src/ageval/
│   ├── tools.py     deterministic tools over a small in-memory world
│   ├── agent.py     OllamaAgent, HeuristicAgent, NaiveAgent, and the Trajectory record
│   ├── scorer.py    success, tool F1, step efficiency, cost
│   ├── harness.py   runs the benchmark, aggregates, writes the report (CLI: ageval)
│   └── config.py    model name, Ollama URL, paths
├── tasks/tasks.yaml the benchmark
├── app/viewer.py    Streamlit viewer: per-task results and trajectories
├── tests/           scorer, discrimination and Ollama-agent tests (fake local server), no key or model needed
├── docs/            architecture diagram
└── pyproject.toml, Dockerfile, Makefile
```

The Makefile has shortcuts (`make eval`, `make naive`, `make ollama`, `make test`, `make viewer`). It defaults to a conda interpreter path, so override it for your machine: `make PY=.venv/bin/python test`.

## License

MIT. See [`LICENSE`](LICENSE).
