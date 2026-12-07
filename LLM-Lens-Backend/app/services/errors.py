from app.schemas import ErrorDetail
from app.services.llm_client import LLMError, LLMTimeoutError, UnsupportedModelError


def describe_error(exc: LLMError | UnsupportedModelError) -> ErrorDetail:
    if isinstance(exc, UnsupportedModelError):
        return ErrorDetail(code="unsupported_model", message="Unsupported model selected", status_code=422)
    if isinstance(exc, LLMTimeoutError):
        return ErrorDetail(code="provider_timeout", message="AI provider timed out", status_code=504)
    if exc.provider_status == 401:
        return ErrorDetail(code="provider_auth", message="OpenAI rejected the backend's OPENAI_API_KEY. Update it on the backend and restart the server.", status_code=502)
    if exc.provider_status == 403:
        return ErrorDetail(code="provider_forbidden", message="OpenAI denied access. Check the backend provider key's project and model permissions.", status_code=502)
    if exc.provider_status == 404:
        return ErrorDetail(code="provider_model_unavailable", message="OpenAI could not find the requested resource. Check that the selected model is available to the backend's project.", status_code=502)
    if exc.provider_status == 429:
        return ErrorDetail(code="provider_rate_limit", message="AI provider rate limit or quota reached", status_code=503)
    return ErrorDetail(code="provider_error", message="AI provider request failed", status_code=502)
