from app.schemas import ErrorDetail
from app.services.llm_client import LLMError, LLMTimeoutError, UnsupportedModelError


def describe_error(exc: LLMError | UnsupportedModelError) -> ErrorDetail:
    if isinstance(exc, UnsupportedModelError):
        return ErrorDetail(code="unsupported_model", message="Unsupported model selected", status_code=422)
    if isinstance(exc, LLMTimeoutError):
        return ErrorDetail(code="provider_timeout", message="AI provider timed out", status_code=504)
    if exc.provider_status == 429:
        return ErrorDetail(code="provider_rate_limit", message="AI provider rate limit or quota reached", status_code=503)
    return ErrorDetail(code="provider_error", message="AI provider request failed", status_code=502)
