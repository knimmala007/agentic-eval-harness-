"""Model + paths."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.getenv("AGEVAL_ROOT", Path(__file__).resolve().parents[2]))
TASKS_PATH = ROOT / "tasks" / "tasks.yaml"
REPORTS = ROOT / "reports"

MODEL = os.getenv("AGEVAL_MODEL", "qwen3:8b")
MAX_STEPS = int(os.getenv("AGEVAL_MAX_STEPS", "8"))


def _ollama_url() -> str:
    url = os.getenv("AGEVAL_OLLAMA_URL") or os.getenv("OLLAMA_HOST") or "http://localhost:11434"
    if "://" not in url:
        url = "http://" + url
    return url.rstrip("/")


OLLAMA_URL = _ollama_url()


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Cost of a run in USD.

    Always 0.0: the agent runs on a local Ollama model, so there is no per-token price.
    The function (and its signature) is kept so scorer.py and the report format stay
    unchanged, and so a priced backend can be added later.
    """
    return 0.0
