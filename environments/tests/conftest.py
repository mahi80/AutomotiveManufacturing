import json

import pytest

from assay_env import agents, tasks
from assay_env.plants import fasteners as plant
from assay_env.episode import Episode

SAMPLE = tasks.tasks(42)                     # six blocks: every fault three times at each level


@pytest.fixture
def episode():
    def make(fault="bake_delay", level=1, seed=1000, plant_name=plant.PLANT, **kw):
        return Episode(tasks.Task(id=f"test-{fault}-{seed}", plant=plant_name, seed=seed, level=level, split="train", fault=fault), **kw)
    return make


def solve(ep):
    """Run the reference solver and return the score."""
    return agents.play("scripted", ep)


def text(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


class Stand_in:
    """Stands in for a model: plays the reference solver's moves as tool calls, in the chat-completions format."""

    def __init__(self):
        self.briefs, self.moves, self.requests, self.count = {}, {}, [], 0

    def knows(self, ep):
        self.briefs[ep.instruction] = ep.brief
        return self

    def __call__(self, url, body, headers):
        self.requests.append({"url": url, "body": json.loads(json.dumps(body)), "headers": dict(headers)})     # as sent, before the list grows
        asked, last = body["messages"][1]["content"], body["messages"][-1]
        if asked not in self.moves:
            self.moves[asked] = agents.scripted(self.briefs[asked], None)
            move = next(self.moves[asked])
        else:
            move = self.moves[asked].send(json.loads(last["content"]))
        self.count += 1
        call = {"id": f"call_{self.count}", "type": "function", "function": {"name": move[0], "arguments": json.dumps(move[1])}}
        return {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [call]}}], "usage": {"prompt_tokens": 900, "completion_tokens": 40}}


@pytest.fixture
def stand_in():
    return Stand_in()


@pytest.fixture
def endpoint(stand_in):
    """The stand-in behind a real HTTP port."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fail = stand_in.fail.pop(0) if getattr(stand_in, "fail", None) else None
            data = json.dumps({"error": "busy"} if fail else stand_in("http", body, self.headers)).encode()
            self.send_response(fail or 200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
    server.shutdown()
