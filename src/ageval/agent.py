"""Agents under test. All produce a `Trajectory` the scorer grades identically.

- OllamaAgent  : a real tool-calling agent (manual loop) on a local Ollama server
                 (default qwen3:8b). No API key, no cost.
- HeuristicAgent: a key-free reference agent that routes the benchmark task families to
                  the same tools — so the harness, tests, and demo run offline.
- NaiveAgent   : a deliberately weak baseline.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field

from .config import MAX_STEPS, MODEL, OLLAMA_URL
from .tools import CATALOG, ollama_tools, run_tool

SYSTEM = (
    "You are a precise assistant with access to tools. Use the tools to look up facts and "
    "compute results — do not guess. Take the fewest steps necessary. When you have the "
    "answer, reply with ONLY the final answer (a number or short phrase), no preamble."
)


@dataclass
class Step:
    tool: str
    args: dict
    result: object


@dataclass
class Trajectory:
    task_id: str
    steps: list[Step] = field(default_factory=list)
    final_answer: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    hit_step_limit: bool = False

    @property
    def n_steps(self) -> int:
        return len(self.steps)

    @property
    def tools_used(self) -> list[str]:
        return [s.tool for s in self.steps]


# -----------------------------------------------------------------------------
# Ollama agent — manual tool-calling loop against a local server
# -----------------------------------------------------------------------------
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
REQUEST_TIMEOUT_S = 300


def _http_json(url: str, payload: dict | None = None, timeout: float = REQUEST_TIMEOUT_S) -> dict:
    """GET (payload None) or POST JSON to `url` and return the decoded JSON body."""
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


class OllamaAgent:
    """Tool-calling agent backed by a local Ollama server (no API key, no cost)."""

    name = "ollama"

    def __init__(self, model: str = MODEL, max_steps: int = MAX_STEPS, base_url: str = OLLAMA_URL):
        self.model = model
        self.max_steps = max_steps
        self.base_url = base_url.rstrip("/")
        self.tools = ollama_tools()
        self._check_server()

    def _check_server(self) -> None:
        try:
            tags = _http_json(f"{self.base_url}/api/tags", timeout=10)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(
                f"cannot reach Ollama at {self.base_url} ({type(e).__name__}: {e}); "
                "start it with `ollama serve`") from e
        names = {m.get("name") or m.get("model") for m in tags.get("models", [])}
        wanted = {self.model, self.model if ":" in self.model else f"{self.model}:latest"}
        if not names & wanted:
            raise RuntimeError(
                f"model {self.model} not found at {self.base_url}; "
                f"run `ollama pull {self.model}`")

    def _chat(self, messages: list[dict]) -> dict:
        return _http_json(f"{self.base_url}/api/chat", {
            "model": self.model, "messages": messages, "tools": self.tools,
            "stream": False, "think": False,
            "options": {"temperature": 0, "seed": 0, "num_predict": 1024},
        })

    def run(self, task_id: str, prompt: str) -> Trajectory:
        traj = Trajectory(task_id=task_id)
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        try:
            for _ in range(self.max_steps):
                resp = self._chat(messages)
                traj.input_tokens += int(resp.get("prompt_eval_count") or 0)
                traj.output_tokens += int(resp.get("eval_count") or 0)

                msg = resp["message"]
                calls = msg.get("tool_calls") or []
                if not calls:
                    traj.final_answer = _THINK_RE.sub("", msg.get("content") or "").strip()
                    return traj

                messages.append(msg)
                for call in calls:
                    fn = call["function"]
                    args = fn.get("arguments") or {}
                    if isinstance(args, str):
                        args = json.loads(args) if args.strip() else {}
                    out = run_tool(fn["name"], args)
                    traj.steps.append(Step(fn["name"], dict(args), out))
                    messages.append({"role": "tool", "tool_name": fn["name"],
                                     "content": str(out)})
            traj.hit_step_limit = True
        except Exception as e:  # noqa: BLE001
            traj.error = f"{type(e).__name__}: {e}"
        return traj


# -----------------------------------------------------------------------------
# Heuristic agent — key-free reference baseline over the same tools
# -----------------------------------------------------------------------------
_ITEM = "|".join(sorted(CATALOG, key=len, reverse=True))


class HeuristicAgent:
    name = "heuristic"

    def run(self, task_id: str, prompt: str) -> Trajectory:
        t = Trajectory(task_id=task_id)
        p = prompt.lower()

        # multi-hop: department of the manager of X
        m = re.search(r"manager of (\w+)", p)
        if "department" in p and m:
            mgr = self._call(t, "employee_lookup", {"name": m.group(1)})
            if isinstance(mgr, dict) and mgr.get("manager"):
                rec = self._call(t, "employee_lookup", {"name": mgr["manager"]})
                t.final_answer = rec.get("dept", "") if isinstance(rec, dict) else ""
            return t

        # who is X's manager
        m = re.search(r"(\w+)'s manager|manager of (\w+)", p)
        if "manager" in p and m:
            name = m.group(1) or m.group(2)
            rec = self._call(t, "employee_lookup", {"name": name})
            t.final_answer = (rec.get("manager") or "none") if isinstance(rec, dict) else ""
            return t

        # salary / department of X
        m = re.search(r"(salary|department) of (\w+)", p)
        if m:
            rec = self._call(t, "employee_lookup", {"name": m.group(2)})
            key = "salary" if m.group(1) == "salary" else "dept"
            t.final_answer = str(rec.get(key, "")) if isinstance(rec, dict) else ""
            return t

        # stock sufficiency: enough stock for N X
        m = re.search(r"(\d+)\s+(" + _ITEM + r")s?", p)
        if "stock" in p or "enough" in p:
            if m:
                rec = self._call(t, "catalog_lookup", {"item": m.group(2)})
                qty = int(m.group(1))
                t.final_answer = "yes" if isinstance(rec, dict) and rec["stock"] >= qty else "no"
            return t

        # catalog arithmetic: total cost of N1 X and N2 Y ...
        pairs = re.findall(r"(\d+)\s+(" + _ITEM + r")s?", p)
        if pairs and ("total" in p or "cost" in p or "price" in p):
            terms = []
            for qty, item in pairs:
                rec = self._call(t, "catalog_lookup", {"item": item})
                if isinstance(rec, dict):
                    terms.append(f"{qty}*{rec['price']}")
            if terms:
                total = self._call(t, "calculator", {"expression": "+".join(terms)})
                t.final_answer = _fmt_num(total)
            return t

        # fact lookup: founded / launched / moved / spun off -> year
        if any(k in p for k in ("founded", "launched", "moved", "spun", "year")):
            hits = self._call(t, "search", {"query": prompt})
            yr = re.search(r"\b(19|20)\d{2}\b", " ".join(hits) if isinstance(hits, list) else "")
            t.final_answer = yr.group(0) if yr else (hits[0] if isinstance(hits, list) else "")
            return t

        t.error = "no matching strategy"
        return t

    def _call(self, traj: Trajectory, tool: str, args: dict):
        out = run_tool(tool, args)
        traj.steps.append(Step(tool, args, out))
        return out


def _fmt_num(x) -> str:
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return str(round(x, 2)) if isinstance(x, float) else str(x)


# -----------------------------------------------------------------------------
# Naive agent — a deliberately mediocre baseline, to show the harness discriminates
# -----------------------------------------------------------------------------
class NaiveAgent:
    """Common failure modes: guesses arithmetic instead of using the calculator,
    truncates multi-hop reasoning, and makes redundant tool calls. The harness should
    score it well below the competent agent."""

    name = "naive"

    def run(self, task_id: str, prompt: str) -> Trajectory:
        t = Trajectory(task_id=task_id)
        p = prompt.lower()

        # arithmetic: looks up one item, then GUESSES the total (no calculator) -> wrong
        pairs = re.findall(r"(\d+)\s+(" + _ITEM + r")s?", p)
        if pairs and ("total" in p or "cost" in p or "price" in p):
            rec = self._call(t, "catalog_lookup", {"item": pairs[0][1]})
            price = rec["price"] if isinstance(rec, dict) else 0
            t.final_answer = _fmt_num(price * int(pairs[0][0]))  # ignores the other items
            return t

        # multi-hop: stops after the first hop -> returns the wrong person's department
        m = re.search(r"manager of (\w+)", p)
        if "department" in p and m:
            rec = self._call(t, "employee_lookup", {"name": m.group(1)})
            t.final_answer = rec.get("dept", "") if isinstance(rec, dict) else ""  # not the manager's
            return t

        # simple lookups: correct, but with a redundant duplicate call (hurts efficiency)
        m = re.search(r"(\w+)'s manager|manager of (\w+)", p)
        if "manager" in p and m:
            name = m.group(1) or m.group(2)
            self._call(t, "employee_lookup", {"name": name})
            rec = self._call(t, "employee_lookup", {"name": name})  # redundant
            t.final_answer = (rec.get("manager") or "none") if isinstance(rec, dict) else ""
            return t

        m = re.search(r"(salary|department) of (\w+)", p)
        if m:
            rec = self._call(t, "employee_lookup", {"name": m.group(2)})
            t.final_answer = str(rec.get("salary" if m.group(1) == "salary" else "dept", "")) \
                if isinstance(rec, dict) else ""
            return t

        if "stock" in p or "enough" in p:
            mm = re.search(r"(\d+)\s+(" + _ITEM + r")s?", p)
            if mm:
                rec = self._call(t, "catalog_lookup", {"item": mm.group(2)})
                t.final_answer = "yes" if isinstance(rec, dict) and rec["stock"] >= int(mm.group(1)) else "no"
            return t

        # facts: answers from "memory" without searching -> often wrong
        t.final_answer = "2000"
        return t

    def _call(self, traj: Trajectory, tool: str, args: dict):
        out = run_tool(tool, args)
        traj.steps.append(Step(tool, args, out))
        return out
