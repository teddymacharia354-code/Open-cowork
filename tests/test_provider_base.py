import json

from providers.base import messages_for_provider, parse_openai_response, to_openai_tool_calls


def test_gemini_thought_signature_survives_tool_call_history_round_trip():
    signature = "opaque-gemini-signature"
    response = {
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [{
                    "id": "call_123",
                    "type": "function",
                    "extra_content": {"google": {"thought_signature": signature}},
                    "function": {
                        "name": "cat",
                        "arguments": json.dumps({"path": "memory.py"}),
                    },
                }],
            },
        }],
    }

    normalized = parse_openai_response(response, "gemini-3.5-flash-lite", "gemini")
    history_calls = to_openai_tool_calls(normalized["tool_calls"])

    assert history_calls[0]["extra_content"]["google"]["thought_signature"] == signature
    assert history_calls[0]["function"]["name"] == "cat"
    assert json.loads(history_calls[0]["function"]["arguments"]) == {"path": "memory.py"}


def test_tool_calls_without_provider_metadata_keep_openai_shape():
    calls = [{"id": "call_456", "name": "ls", "arguments": {"path": "."}}]

    result = to_openai_tool_calls(calls)

    assert result == [{
        "id": "call_456",
        "type": "function",
        "function": {"name": "ls", "arguments": '{"path": "."}'},
    }]


def test_same_provider_keeps_native_tool_call_and_gemini_signature():
    messages = [
        {"role": "assistant", "_provider": "gemini", "content": "",
         "tool_calls": [{
             "id": "call_g", "type": "function",
             "extra_content": {"google": {"thought_signature": "keep-me"}},
             "function": {"name": "cat", "arguments": '{"path": "memory.py"}'},
         }]},
        {"role": "tool", "tool_call_id": "call_g", "name": "cat", "content": "file contents"},
    ]

    result = messages_for_provider(messages, "gemini")

    assert result[0]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "keep-me"
    assert result[1]["role"] == "tool"
    assert "_provider" not in result[0]


def test_cross_provider_tool_history_becomes_user_context_not_executable_calls():
    messages = [
        {"role": "user", "content": "Read memory.py and explain it."},
        {"role": "assistant", "_provider": "groq", "content": "",
         "tool_calls": [{
             "id": "call_g", "type": "function",
             "function": {"name": "cat", "arguments": '{"path": "memory.py"}'},
         }]},
        {"role": "tool", "tool_call_id": "call_g", "name": "cat", "content": "actual file contents"},
        {"role": "assistant", "_provider": "groq", "content": "",
         "tool_calls": [{
             "id": "call_cmd", "type": "function",
             "function": {"name": "run_command", "arguments": '{"command": "sed -n 1,10p memory.py"}'},
         }]},
        {"role": "tool", "tool_call_id": "call_cmd", "name": "run_command", "content": "command output"},
    ]

    result = messages_for_provider(messages, "gemini")

    assert all("tool_calls" not in message for message in result)
    assert all(message["role"] != "tool" for message in result)
    assert result[-1]["role"] == "user"
    transcript = "\\n".join(message.get("content", "") for message in result)
    assert "already-executed tool: cat" in transcript
    assert "actual file contents" in transcript
    assert "already-executed tool: run_command" in transcript
    assert "command output" in transcript
