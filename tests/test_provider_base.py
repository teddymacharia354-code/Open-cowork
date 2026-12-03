import json

from providers.base import parse_openai_response, to_openai_tool_calls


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
