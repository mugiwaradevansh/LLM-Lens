from typing import Literal

from pydantic import BaseModel, Field, field_validator

class ChatMessage(BaseModel):
    role: Literal["system","user","assistant"]

    content: str = Field(
        min_length=1,
        max_length=10000
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls,value:str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be blank")

        return value

class ChatRequest(BaseModel):
    messages:list[ChatMessage] = Field(
        min_length=1,
        max_length=50
    )

    model: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    temperature:float = Field(
        default=0.7,
        ge=0.0,
        le=2.0
    )

    max_output_tokens: int = Field(
        default=512,
        ge=1,
        le=2048
    )


class ResponseMetrics(BaseModel):

    input_tokens: int | None = Field(
        default=None,
        ge=0
    )

    output_tokens: int | None = Field(
        default=None,
        ge=0
    )

    total_tokens: int | None = Field(
        default=None,
        ge=0
    )

    latency_ms: float = Field(ge=0)

    time_to_first_token_ms: float | None = Field(
        default=None,
        ge=0
    )


class ChatResponse(BaseModel):

    reply: str

    model_used: str

    metrics: ResponseMetrics
