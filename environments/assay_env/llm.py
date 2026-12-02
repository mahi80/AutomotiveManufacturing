"""Run a model through an episode, over any endpoint that speaks OpenAI-style chat completions
with tool calls (vLLM, Ollama, hosted APIs that offer that format).

The model gets the instruction and the tool list, calls tools until it hands in its report,
and never sees the score. The key is read from an environment variable, never from a file.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .episode import Episode

SYSTEM = "You are investigating a quality complaint at a factory. Work only through the tools you are given. When you have the answer, hand it in with submit_report."
NUDGE = "Use a tool, or hand in your report with submit_report."
RETRY = {408, 409, 429, 500, 502, 503, 504}


class ModelError(Exception):
    """The endpoint could not be used. The message says why."""


def http_post(url: str, body: dict, headers: dict, timeout: float = 120, retries: int = 2) -> dict:
    data, last = json.dumps(body).encode(), "no answer"
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            last = f"HTTP {error.code}: {error.read()[:300].decode(errors='replace')}"
            if error.code not in RETRY:
                break
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            last = str(error)
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
    raise ModelError(f"{url}: {last}")


def run_model(episode: Episode, url: str, model: str, key_env: str | None = None, request: dict | None = None,
              max_turns: int = 60, post=http_post) -> dict:
    """Let the model work the episode. Returns the conversation and what it used; the score is episode.result()."""
    headers = {}
    if key_env:
        if not os.environ.get(key_env):
            raise ModelError(f"The environment variable {key_env} is not set.")
        headers["Authorization"] = f"Bearer {os.environ[key_env]}"
    tools = [{"type": "function", "function": schema} for schema in episode.tools]
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": episode.instruction}]
    usage, idle, turns, stopped = {"prompt_tokens": 0, "completion_tokens": 0}, 0, 0, "report handed in"
    while not episode.done:
        if turns >= max_turns:
            stopped = "turn limit reached"
            break
        turns += 1
        answer = post(url, {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto", **(request or {})}, headers)
        try:
            message = answer["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise ModelError(f"The endpoint's answer has no message: {json.dumps(answer)[:300]}")
        for key in usage:
            usage[key] += (answer.get("usage") or {}).get(key) or 0
        calls = message.get("tool_calls") or []
        messages.append({"role": "assistant", "content": message.get("content") or "", **({"tool_calls": calls} if calls else {})})
        if not calls:
            idle += 1
            if idle > 2:
                stopped = "the model stopped calling tools"
                break
            messages.append({"role": "user", "content": NUDGE})
            continue
        for call in calls:
            function = call.get("function") or {}
            try:
                args = json.loads(function.get("arguments") or "{}")
            except ValueError:
                args = None
            # After the report, later calls in the same turn still need an answer for the conversation to stay valid.
            result = episode.call(function.get("name", ""), args) if isinstance(args, dict) else episode.call(function.get("name", ""), {"arguments": "not valid JSON"})
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": json.dumps(result, ensure_ascii=False)})
    if episode.done and episode.report is None:
        stopped = "tool calls used up"
    return {"model": model, "endpoint": url, "turns": turns, "usage": usage, "stopped": stopped, "messages": messages}
