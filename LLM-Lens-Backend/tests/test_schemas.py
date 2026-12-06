from pydantic import ValidationError

from app.schemas import ChatRequest, CompareRequest


def test_valid_chat_schema():
    request = ChatRequest(messages=[{"role": "user", "content": "Hello"}])
    assert request.temperature == 0.7
    assert request.max_output_tokens == 512
    assert request.messages[0].role == "user"


def test_invalid_temperature():
    try:
        ChatRequest(messages=[{"role": "user", "content": "Hello"}], temperature=3.5)
    except ValidationError:
        return
    raise AssertionError("Expected ValidationError")


def test_compare_same_history():
    compare = CompareRequest(
        messages=[{"role": "user", "content": "Hello"}],
        a={"temperature": 0.2}, b={"temperature": 1.0},
    )
    a, b = compare.to_chat_requests()
    assert a.messages == b.messages
    assert a.temperature == 0.2
    assert b.temperature == 1.0
