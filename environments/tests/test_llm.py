import json

import pytest

from assay_env import llm
from assay_env.episode import Episode
from conftest import SAMPLE


def says(content=None, calls=()):
    made = [{"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": a if isinstance(a, str) else json.dumps(a)}} for i, (n, a) in enumerate(calls)]
    return {"choices": [{"message": {"role": "assistant", "content": content, **({"tool_calls": made} if made else {})}}]}


def test_a_model_works_an_episode_through_tool_calls(stand_in):
    ep = Episode(SAMPLE[0])
    run = llm.run_model(ep, "http://model/v1/chat/completions", "stand-in", request={"temperature": 0.2}, post=stand_in.knows(ep))
    assert ep.result()["solved"] and run["stopped"] == "report handed in" and run["turns"] == ep.calls
    assert run["usage"] == {"prompt_tokens": 900 * run["turns"], "completion_tokens": 40 * run["turns"]}
    first = stand_in.requests[0]["body"]
    assert first["model"] == "stand-in" and first["tool_choice"] == "auto" and first["temperature"] == 0.2
    assert [t["function"]["name"] for t in first["tools"]][-1] == "submit_report" and all(t["type"] == "function" for t in first["tools"])
    assert [m["role"] for m in first["messages"]] == ["system", "user"] and first["messages"][1]["content"] == ep.instruction
    roles = [m["role"] for m in run["messages"]]
    assert roles[2:] == ["assistant", "tool"] * run["turns"]
    for asked, answered in zip(run["messages"][2::2], run["messages"][3::2]):
        assert asked["tool_calls"][0]["id"] == answered["tool_call_id"] and json.loads(answered["content"])
    assert "score" not in json.dumps(run["messages"]) and "solved" not in json.dumps(run["messages"])


def test_the_key_comes_from_the_environment_and_goes_only_in_the_header(stand_in, endpoint, monkeypatch):
    monkeypatch.setenv("TEST_MODEL_KEY", "sk-not-a-real-key")
    ep = Episode(SAMPLE[1])
    stand_in.knows(ep)
    run = llm.run_model(ep, endpoint, "stand-in", key_env="TEST_MODEL_KEY")
    assert ep.result()["solved"]
    assert all(r["headers"]["Authorization"] == "Bearer sk-not-a-real-key" for r in stand_in.requests)
    assert "sk-not-a-real-key" not in json.dumps(run) and "sk-not-a-real-key" not in json.dumps(ep.transcript("stand-in"))
    monkeypatch.delenv("TEST_MODEL_KEY")
    with pytest.raises(llm.ModelError, match="TEST_MODEL_KEY is not set"):
        llm.run_model(Episode(SAMPLE[1]), endpoint, "stand-in", key_env="TEST_MODEL_KEY")


def test_a_busy_endpoint_is_tried_again_and_a_refusal_is_not(stand_in, endpoint, monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    ep = Episode(SAMPLE[2])
    stand_in.knows(ep).fail = [503, 429]
    llm.run_model(ep, endpoint, "stand-in")
    assert ep.result()["solved"]
    stand_in.fail = [401]
    with pytest.raises(llm.ModelError, match="HTTP 401"):
        llm.run_model(Episode(SAMPLE[2]), endpoint, "stand-in")
    stand_in.fail = [500, 500, 500]
    with pytest.raises(llm.ModelError, match="HTTP 500"):
        llm.run_model(Episode(SAMPLE[2]), endpoint, "stand-in")
    with pytest.raises(llm.ModelError):
        llm.http_post("http://127.0.0.1:9/v1/chat/completions", {}, {}, timeout=2, retries=0)


def test_a_model_that_only_talks_is_nudged_and_then_stopped():
    ep, asked = Episode(SAMPLE[0]), []
    run = llm.run_model(ep, "u", "m", post=lambda url, body, headers: asked.append(body) or says("I think it was the oven."))
    assert run["stopped"] == "the model stopped calling tools" and run["turns"] == 3 and ep.result()["total"] == 0
    assert [m["content"] for m in run["messages"] if m["role"] == "user"][1:] == [llm.NUDGE, llm.NUDGE]


def test_bad_arguments_go_back_to_the_model_as_an_error():
    ep = Episode(SAMPLE[0])
    replies = iter([says(calls=[("maintenance_log", "{not json")]), says(calls=[("lots", {"first": "L-0400"})]),
                    says(calls=[("maintenance_log", {}), ("tooling_log", {})]), says("done")] + [says("done")] * 3)
    run = llm.run_model(ep, "u", "m", post=lambda *a: next(replies))
    tool = [json.loads(m["content"]) for m in run["messages"] if m["role"] == "tool"]
    assert "maintenance_log takes: nothing" in tool[0]["error"] and "Missing: last" in tool[1]["error"]
    assert "rows" in tool[2] and "rows" in tool[3] and ep.pulls == 2 and ep.calls == 4, "two calls in one turn are both answered"


def test_the_turn_limit_and_the_call_limit_both_end_a_run():
    ep = Episode(SAMPLE[0])
    run = llm.run_model(ep, "u", "m", max_turns=4, post=lambda *a: says(calls=[("maintenance_log", {})]))
    assert run["stopped"] == "turn limit reached" and run["turns"] == 4 and not ep.done
    ep = Episode(SAMPLE[0], max_calls=5)
    run = llm.run_model(ep, "u", "m", post=lambda *a: says(calls=[("maintenance_log", {})]))
    assert run["stopped"] == "tool calls used up" and ep.done and ep.result()["total"] == 0


def test_an_answer_with_no_message_is_reported():
    with pytest.raises(llm.ModelError, match="no message"):
        llm.run_model(Episode(SAMPLE[0]), "u", "m", post=lambda *a: {"error": {"message": "model not found"}})
