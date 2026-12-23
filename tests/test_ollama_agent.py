"""OllamaAgent against a scripted fake Ollama server on 127.0.0.1 (no real model, no key)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ageval.agent import OllamaAgent
from ageval.config import cost_usd


class FakeOllama:
    """Serves /api/tags and /api/chat; /api/chat replays `chat_script` (last item repeats)."""

    def __init__(self, models=("qwen3:8b",), chat_script=(), chat_status=200):
        self.requests: list[dict] = []
        outer = self
        script = list(chat_script)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/api/tags":
                    self._send(200, {"models": [{"name": m, "model": m} for m in models]})
                else:
                    self._send(404, {"error": "not found"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                if chat_status != 200:
                    return self._send(chat_status, {"error": "boom"})
                i = min(len(outer.requests) - 1, len(script) - 1)
                self._send(200, script[i])

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake():
    made = []

    def make(**kw):
        f = FakeOllama(**kw)
        made.append(f)
        return f

    yield make
    for f in made:
        f.close()


def tool_msg(name, args, p=10, e=5):
    return {"message": {"role": "assistant", "content": "",
                        "tool_calls": [{"function": {"name": name, "arguments": args}}]},
            "prompt_eval_count": p, "eval_count": e}


def final_msg(text, p=20, e=7):
    return {"message": {"role": "assistant", "content": text},
            "prompt_eval_count": p, "eval_count": e}


def test_two_turn_tool_loop(fake):
    f = fake(chat_script=[tool_msg("catalog_lookup", {"item": "widget"}), final_msg(" 12.5 \n")])
    traj = OllamaAgent(base_url=f.url).run("t1", "price of a widget?")
    assert traj.error is None and not traj.hit_step_limit
    assert traj.tools_used == ["catalog_lookup"]
    assert traj.steps[0].args == {"item": "widget"}
    assert traj.steps[0].result == {"price": 12.5, "stock": 40}
    assert traj.final_answer == "12.5"
    assert (traj.input_tokens, traj.output_tokens) == (30, 12)
    assert cost_usd(traj.input_tokens, traj.output_tokens) == 0.0

    first, second = f.requests
    assert first["model"] == "qwen3:8b" and first["stream"] is False and first["think"] is False
    assert first["options"] == {"temperature": 0, "seed": 0, "num_predict": 1024}
    assert first["tools"][0]["type"] == "function"
    assert second["messages"][-1] == {"role": "tool", "tool_name": "catalog_lookup",
                                      "content": str({"price": 12.5, "stock": 40})}


def test_string_arguments_are_tolerated(fake):
    f = fake(chat_script=[tool_msg("calculator", '{"expression": "2+3"}'), final_msg("5")])
    traj = OllamaAgent(base_url=f.url).run("t", "2+3?")
    assert traj.steps[0].args == {"expression": "2+3"} and traj.steps[0].result == 5
    assert traj.final_answer == "5"


def test_think_block_is_stripped(fake):
    f = fake(chat_script=[final_msg("<think>hmm\nlet me see</think>\n\n1993")])
    traj = OllamaAgent(base_url=f.url).run("t", "year?")
    assert traj.final_answer == "1993"


def test_step_limit(fake):
    f = fake(chat_script=[tool_msg("calculator", {"expression": "1+1"})])
    traj = OllamaAgent(base_url=f.url, max_steps=3).run("t", "loop forever")
    assert traj.hit_step_limit and traj.n_steps == 3 and traj.error is None
    assert len(f.requests) == 3


def test_http_error_lands_in_traj_error(fake):
    f = fake(chat_status=500)
    traj = OllamaAgent(base_url=f.url).run("t", "anything")
    assert traj.error and "HTTPError" in traj.error
    assert traj.final_answer == "" and not traj.hit_step_limit


def test_connection_failure_mid_run_lands_in_traj_error(fake):
    f = fake(chat_script=[final_msg("x")])
    agent = OllamaAgent(base_url=f.url)
    f.close()  # server disappears after the startup check
    traj = agent.run("t", "anything")
    assert traj.error and "URLError" in traj.error


def test_init_raises_when_server_unreachable(fake):
    f = fake()
    url = f.url
    f.close()
    with pytest.raises(RuntimeError, match=r"cannot reach Ollama at .*ollama serve"):
        OllamaAgent(base_url=url)


def test_init_raises_when_model_missing(fake):
    f = fake(models=("llama3:8b",))
    with pytest.raises(RuntimeError, match=r"model qwen3:8b not found.*ollama pull qwen3:8b"):
        OllamaAgent(base_url=f.url)
