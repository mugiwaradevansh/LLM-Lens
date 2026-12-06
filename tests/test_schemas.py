
import pytest

from pydantic import ValidationError
from app.schemas import ChatRequest


def test_valid_chat_schema():

    request = ChatRequest(
        messages=[
            {
                "role": "user",
                "content": "Explain Python"
            }
        ]
    )

    assert request.messages[0].role == "user"
    assert request.temperature == 0.7
    assert request.max_output_tokens == 512


def test_invalid_temperature():

    with pytest.raises(ValidationError):

        ChatRequest(
            messages=[
                {
                    "role": "user",
                    "content": "Hello"
                }
            ],
            temperature=3.5
        )
