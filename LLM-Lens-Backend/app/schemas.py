from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import SUPPORTED_MODELS


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=10000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be blank")
        return value


class Conversation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)

    @field_validator("messages")
    @classmethod
    def validate_messages(cls, messages):
        if sum(len(message.content) for message in messages) > 50000:
            raise ValueError("Conversation exceeds 50,000 characters")
        if not any(message.role == "user" for message in messages):
            raise ValueError("At least one user message is required")
        return messages


class GenerationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str | None = Field(default=None, min_length=1, max_length=100)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_output_tokens: int = Field(default=512, ge=1, le=2048)

    @field_validator("model")
    @classmethod
    def validate_model(cls, model):
        if model is not None and model not in SUPPORTED_MODELS:
            raise ValueError("Unsupported model selected")
        return model


class ChatRequest(Conversation, GenerationConfig):
    pass


class ResponseMetrics(BaseModel):
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    latency_ms: float = Field(ge=0)
    time_to_first_token_ms: float | None = Field(default=None, ge=0)
    tokens_per_second: float | None = Field(default=None, ge=0)


class TraceEvent(BaseModel):
    stage: str
    elapsed_ms: float = Field(ge=0)


class RequestInspector(BaseModel):
    request_id: str
    endpoint: str
    provider: str
    mode: Literal["live", "demo"]
    payload: dict
    status_code: int | None = None
    trace: list[TraceEvent]


class ChatResponse(BaseModel):
    reply: str
    model_used: str
    metrics: ResponseMetrics
    mode: Literal["live", "demo"] = "live"
    inspector: RequestInspector | None = None
    finish_reason: str | None = None


class CompareRequest(Conversation):
    a: GenerationConfig
    b: GenerationConfig

    def to_chat_requests(self) -> tuple[ChatRequest, ChatRequest]:
        return (
            ChatRequest(messages=self.messages, **self.a.model_dump()),
            ChatRequest(messages=self.messages, **self.b.model_dump()),
        )


class ErrorDetail(BaseModel):
    code: str
    message: str
    status_code: int


class CompareResult(BaseModel):
    response: ChatResponse | None = None
    error: ErrorDetail | None = None


class CompareResponse(BaseModel):
    a: CompareResult
    b: CompareResult
    elapsed_ms: float = Field(ge=0)
