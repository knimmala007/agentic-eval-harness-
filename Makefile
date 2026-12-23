PY  ?= ~/miniconda3/envs/personal/bin/python
PIP ?= ~/miniconda3/envs/personal/bin/pip

.PHONY: install eval naive ollama compare viewer test

install:
	$(PIP) install -e ".[all]"

eval:        # offline reference agent
	$(PY) -m ageval.harness --agent heuristic

naive:       # deliberately-flawed baseline (shows the harness discriminates)
	$(PY) -m ageval.harness --agent naive

ollama:      # live eval on a local Ollama model (ollama pull qwen3:8b)
	$(PY) -m ageval.harness --agent ollama

compare: eval naive

viewer:
	$(PY) -m streamlit run app/viewer.py

test:
	$(PY) -m pytest -q
