# CLAUDE.md: agent-eval-harness

## What this project is
`ageval` runs a tool-calling agent over 12 tasks with known answers and scores the whole trajectory: success, tool-call F1, step efficiency and cost. Package: `src/ageval/`. Tasks: `tasks/tasks.yaml`. Tests: `tests/test_harness.py`. Viewer: `app/viewer.py` (Streamlit). Phase-by-phase run guide: `RUNBOOK.md`. Change history: `log.md`.

## Decision on record
The hosted `claude` agent was replaced by a **local Ollama model, `qwen3:8b`**, in Phase 5 (branch `feat/ollama-agent`, not merged yet). The CLI agent is now `ollama`. All live evals use it. No API key is needed and cost is always $0. The swap was done after the unmodified baseline was verified, so a harness bug can be told apart from a swap bug.

## Environment (this machine)
- Python 3.12 via `uv venv --python 3.12 .venv`. The default `python3` (3.15) and the Makefile's conda path are unusable.
- Run everything with `.venv/bin/...`, or `make PY=.venv/bin/python PIP=.venv/bin/pip <target>`.
- **`export PYTHONPATH=src` before running anything.** The editable install's `.pth` file gets the macOS `hidden` flag from something on this machine, and Python 3.12 ignores hidden `.pth` files, so `import ageval` fails without it. Details are in `log.md`, finding F-A. Use `make PYTHONPATH=src PY=...` or `PYTHONPATH=src make ...` for Makefile targets.
- `reports/`, `.venv/` and `.env` are gitignored.
- Run the viewer and the harness from the repo root. The viewer reads the relative path `reports/`.

## Commands
```bash
.venv/bin/python -m pytest -q                 # unit tests (6 on the baseline, 14 after the swap)
.venv/bin/ageval --agent heuristic            # offline reference, expect 1.000 on all metrics
.venv/bin/ageval --agent naive                # offline flawed baseline, expect about 0.58 success
.venv/bin/ageval --agent ollama --limit 2     # live local model (needs `ollama serve` and `ollama pull qwen3:8b`), on the feat/ollama-agent branch
.venv/bin/python -m streamlit run app/viewer.py
```

## Roles
- **Orchestrator (this session)** holds the plan, writes briefs, reads evidence, decides, and talks to the user. It does not edit product code by hand. The only exceptions are a one-line fix it can prove with one command, and docs it owns (`CLAUDE.md`, `log.md`, `RUNBOOK.md`).
- **Workers** are disposable agents with one scoped job and one time box per phase. A worker's report is model output, not truth. The orchestrator re-checks the key claims itself.
- **Skeptic pass:** anything that changes scoring, the provider call or reported numbers gets a second agent that tries to refute it.

## Rules (from the Orchestrator Playbook, adapted)
1. **Phase gates.** Work runs phase by phase from `RUNBOOK.md`. At the end of every phase, STOP and report to the user. Never start the next phase without their go-ahead.
2. **Every change is logged in `log.md` in the same phase it happens.** One entry per created, modified or deleted file or artifact: phase, action, path, what and why. Include environment changes too (venv created, packages installed, models pulled).
3. **Every worker brief states:** the goal, what is already ruled out, the files to read, the exact evidence to return, a time box, and "do not push or post". Workers do not re-read `CLAUDE.md`.
4. **Evidence or it did not happen.** "Done" needs a command and its output, a test line, or a path. A partial result is reported as "partial: X missing".
5. **Time-box everything.** Prove a fix on 2 to 3 cases. If a time box blows, report and ask. Do not keep digging.
6. **Parallelize independent work.** Phases and steps with no dependency run in parallel.
7. **Reuse what exists.** Extend the current flow in `agent.py` and `harness.py`. Do not build a parallel mechanism.
8. **Baseline before change.** Do not modify `src/` until the unmodified suite and offline evals are green and recorded.
9. **Outward actions need approval.** This includes `git commit`, `git push`, pull requests, and any download or install that is large or reaches the network beyond package installs. Show a draft or the exact command first. Nothing goes to GitHub without approval. Never merge your own PR and never push to `main`.
10. **Security.** Never print or move secrets, and never read credential files.
11. **One decision at a time,** with a recommendation first.
12. **Plain words.** Report user-visible outcomes, not jargon.
13. **Clean up.** Workers remove temp files, throwaway directories and containers they created. Stop only the processes you started.

## Worker brief template
```
You are <role> on agent-eval-harness. LOCAL ONLY. Do not push or post.
Goal: <one sentence, user-visible outcome>
Already ruled out: <...>
Read first: <3 to 6 files>
Constraints: <what not to touch; no secrets; no pulls/installs unless listed>
Do: <numbered steps>
Verify: <exact commands>
Time box: <N min>. At the box, stop and report what is left.
Return: <command output / paths / pass-fail table>. No prose beyond that.
```

## Known weaknesses (don't be surprised, don't silently fix)
- Text scoring is a substring match (`scorer.py:32`), so "unknown" matches gold "no". Numeric scoring reads only the first number in the answer.
- An empty task list crashes `_print` (`harness.py:45`).
- Live-agent errors are swallowed into `traj.error` and not printed, so a dead server shows as a table of failures. Always check the `error` fields in the report.
- Tests write into the real `reports/` directory.
Fixing any of these is a separate, logged, user-approved change.

## Pause and resume
On "pause": stop only the processes started here, make sure `log.md` is current, and state exactly which phase and step is next. On "resume": read `log.md` first, then `git status`, and continue from that step.
