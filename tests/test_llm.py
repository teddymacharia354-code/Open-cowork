from __future__ import annotations

from types import SimpleNamespace

import llm
from providers.base import ProviderError


def _router(monkeypatch, providers, *, cooldown="30"):
    monkeypatch.setenv("LLM_ORDER", ",".join(providers))
    monkeypatch.setenv("LLM_PRIMARY", "")
    monkeypatch.setenv("LLM_COMPLEXITY_ROUTING", "false")
    monkeypatch.setenv("LLM_COOLDOWN", cooldown)
    monkeypatch.setenv("LLM_HEALTH_TTL", "60")

    router = llm.Router(load=False, log=lambda _message: None)
    for name, call in providers.items():
        module = SimpleNamespace(
            PROVIDER_NAME=name,
            ENV_KEY=f"{name.upper()}_API_KEY",
            FREE=True,
            LOCAL=False,
            PAID=False,
            available=lambda: True,
            call=call,
        )
        router.register(module)
    return router


def _response(provider, content="ok"):
    return {"content": content, "tool_calls": [], "model": "fake-model", "provider": provider}


def test_router_fails_over_to_next_provider_after_rate_limit(monkeypatch):
    calls = {"groq": 0, "gemini": 0}

    def groq(messages, tools, complexity, timeout=None):
        calls["groq"] += 1
        raise ProviderError("rate_limit", "quota exceeded", 429)

    def gemini(messages, tools, complexity, timeout=None):
        calls["gemini"] += 1
        return _response("gemini", "answered by fallback")

    router = _router(monkeypatch, {"groq": groq, "gemini": gemini})

    result = router.chat([{"role": "user", "content": "hello"}])

    assert result["provider"] == "gemini"
    assert result["content"] == "answered by fallback"
    assert calls == {"groq": 1, "gemini": 1}
    assert router.cooldown["groq"] > 0


def test_router_retries_recovered_provider_after_cooldown(monkeypatch):
    clock = [1_000.0]
    monkeypatch.setattr(llm.time, "time", lambda: clock[0])
    calls = {"groq": 0, "gemini": 0}

    def groq(messages, tools, complexity, timeout=None):
        calls["groq"] += 1
        if calls["groq"] == 1:
            raise ProviderError("rate_limit", "quota exceeded", 429)
        return _response("groq", "primary recovered")

    def gemini(messages, tools, complexity, timeout=None):
        calls["gemini"] += 1
        return _response("gemini", "fallback response")

    router = _router(monkeypatch, {"groq": groq, "gemini": gemini})

    first = router.chat([{"role": "user", "content": "first request"}])
    assert first["provider"] == "gemini"
    assert calls == {"groq": 1, "gemini": 1}

    clock[0] += 31
    second = router.chat([{"role": "user", "content": "second request"}])

    assert second["provider"] == "groq"
    assert second["content"] == "primary recovered"
    assert calls == {"groq": 2, "gemini": 1}
    assert "groq" not in router.cooldown or router.cooldown["groq"] <= clock[0]


def test_router_hands_multiple_completed_tool_rounds_to_fallback_provider(monkeypatch):
    received_by_gemini = []

    def groq(messages, tools, complexity, timeout=None):
        raise ProviderError("rate_limit", "quota exceeded", 429)

    def gemini(messages, tools, complexity, timeout=None):
        received_by_gemini.extend(messages)
        return _response("gemini", "I used the completed tool results.")

    router = _router(monkeypatch, {"groq": groq, "gemini": gemini})
    history = [
        {"role": "system", "content": "You are a coding assistant."},
        {"role": "user", "content": "Inspect the project and explain it."},
        {
            "role": "assistant",
            "_provider": "groq",
            "content": "",
            "tool_calls": [{
                "id": "call_cat",
                "type": "function",
                "function": {"name": "cat", "arguments": '{"path": "memory.py"}'},
            }],
        },
        {"role": "tool", "tool_call_id": "call_cat", "name": "cat", "content": "memory source"},
        {
            "role": "assistant",
            "_provider": "groq",
            "content": "",
            "tool_calls": [{
                "id": "call_tests",
                "type": "function",
                "function": {"name": "run_command", "arguments": '{"command": "pytest -q"}'},
            }],
        },
        {"role": "tool", "tool_call_id": "call_tests", "name": "run_command", "content": "all tests passed"},
    ]

    result = router.chat(history)

    assert result["provider"] == "gemini"
    assert received_by_gemini
    assert received_by_gemini[-1]["role"] == "user"
    assert all(message["role"] != "tool" for message in received_by_gemini)
    assert all("tool_calls" not in message for message in received_by_gemini)
    transcript = "\\n".join(message.get("content", "") for message in received_by_gemini)
    assert "already-executed tool: cat" in transcript
    assert "memory source" in transcript
    assert "already-executed tool: run_command" in transcript
    assert "all tests passed" in transcript
