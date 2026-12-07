# LLM Lens — Backend

An asynchronous LLM experimentation and observability playground using FastAPI,
Pydantic v2, HTTPX, asyncio, SSE, and OpenAI Chat Completions (no OpenAI SDK).

## Status

Backend milestone: complete; frontend not included. Stateless multi-turn chat,
streaming, provider-reported token usage, observed latency and first-text timing,
concurrent side-by-side experiments, request inspection, selectable models,
shared API-key authentication, and a no-cost local demo mode. The application
does not persist conversation history or experiment results.

## Setup (Windows PowerShell)

From the project root (the directory containing pyproject.toml):

```powershell
uv sync
Copy-Item .env.example .env  # only if you do not already have .env
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs . Click Authorize, then enter your APP_API_KEY
(`demo-local-key` in a newly copied demo configuration).

Run tests:

```powershell
uv run python -m pytest -v
```

The tests run locally without provider credentials. If pytest is unavailable but runtime dependencies are installed,
`python -m scripts.smoke_test` runs these same zero-fixture test functions
directly. TestClient may emit a nonfatal Starlette deprecation warning for
HTTPX on newer versions; the HTTPX provider client remains intentional.
`uv sync` resolves dependencies and generates/updates uv.lock. Commit your
resulting lockfile, not your .env file.

## Live mode

The example configuration defaults to demo mode. To enable paid API calls,
edit your private .env:

```dotenv
DEMO_MODE=false
OPENAI_API_KEY=your_real_provider_key
APP_API_KEY=your_private_generated_application_key
OPENAI_MODEL=gpt-6-luna
REQUEST_TIMEOUT=60
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

Generate a private application key with:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

If you already have an .env from Parts 01–04, keep your existing secrets and add
DEMO_MODE and CORS_ORIGINS as needed. Do not overwrite it. Existing private
application keys must be at least 16 characters in live mode. Restart the
backend after changing environment variables. Real model access and billing
are account-dependent; the live API was not exercised by the automated tests.
Use `uv run python -m scripts.try_llm` to check the configured provider manually.

The default model is gpt-6-luna in non-reasoning mode (reasoning_effort=none).
The older gpt-4o-mini is retained for compatibility during its announced
retirement transition (January 2027); remove it from SUPPORTED_MODELS when it
is no longer available. The provider may change parameter/model availability.

## API contract

| Method | Path | Authentication | Purpose |
| --- | --- | --- | --- |
| GET | /health | No | Liveness and live/demo mode |
| GET | /models | No | Configured model allowlist and default |
| GET | /auth/check | X-API-Key | Verify the application key (204 on success, 401 on rejection) |
| POST | /chat | X-API-Key | Complete response |
| POST | /chat/stream | X-API-Key | SSE delta, done or error events |
| POST | /compare | X-API-Key | Parallel requests with shared conversation |
| GET | /docs | No | Swagger |

Health is a liveness check, not an OpenAI readiness or credit check.
Model discovery is the locally configured allowlist, not a live inventory
of models your provider account can access.

### Chat

POST /chat and POST /chat/stream both accept the same JSON body:

```json
{
  "messages": [
    {"role": "system", "content": "You are a helpful teacher."},
    {"role": "user", "content": "Explain FastAPI."}
  ],
  "model": "gpt-6-luna",
  "temperature": 0.7,
  "max_output_tokens": 512
}
```

The model is optional (defaults to OPENAI_MODEL). Temperature defaults to 0.7;
max_output_tokens defaults to 512. Supported roles: system, user, assistant.
Limits: 1–50 messages, 10,000 characters per message, 50,000 characters
combined, at least one user message, temperature 0–2 and output tokens 1–2048.

ChatResponse preserves the original reply, model_used, and metrics fields,
and adds mode, finish_reason, inspector and tokens_per_second inside metrics.

```json
{
  "reply": "FastAPI is a Python web framework.",
  "model_used": "gpt-6-luna",
  "mode": "live",
  "finish_reason": "stop",
  "metrics": {
    "input_tokens": 20,
    "output_tokens": 10,
    "total_tokens": 30,
    "latency_ms": 1000,
    "time_to_first_token_ms": null,
    "tokens_per_second": 10
  },
  "inspector": {
    "request_id": "example-id",
    "endpoint": "/chat",
    "provider": "OpenAI",
    "mode": "live",
    "payload": {
      "model": "gpt-6-luna",
      "messages": [{"role": "user", "content": "Explain FastAPI."}],
      "temperature": 0.7,
      "max_completion_tokens": 512,
      "stream": false,
      "reasoning_effort": "none"
    },
    "status_code": 200,
    "trace": [
      {"stage": "service_started", "elapsed_ms": 0},
      {"stage": "payload_prepared", "elapsed_ms": 0.1},
      {"stage": "provider_request_started", "elapsed_ms": 0.2},
      {"stage": "provider_response_received", "elapsed_ms": 999.9},
      {"stage": "response_completed", "elapsed_ms": 1000}
    ]
  }
}
```

All values above are illustrative. The inspector never includes configured
secrets, Authorization headers or raw upstream error bodies. It does include
the caller's own messages: do not put secrets or personal data into prompts.
Trace timestamps are measured relative to service start, not the complete
FastAPI request lifecycle. Latency is service-observed wall time (including
network and any streaming backpressure), not model-internal computation.
TTFT is elapsed time to the first received nonempty text chunk, which may
contain multiple tokens. Non-streaming TTFT is null. Throughput is approximate
end-to-end provider output tokens per second, not decoding speed. Missing usage
and demo token counts remain null, not estimates.

### Streaming

The content type is text/event-stream. Each event is a JSON object on a data:
line, followed by a blank line.

```text
data: {"type":"delta","text":"FastAPI"}

data: {"type":"delta","text":" is a framework."}

data: {"type":"done","response":{...full ChatResponse...}}

```

The actual done event contains the entire ChatResponse, including usage,
TTFT and accumulated reply. The two terminal event types are mutually
exclusive: done on success, error on failure. An example error:

```text
data: {"type":"error","error":{"code":"provider_timeout","message":"AI provider timed out","status_code":504}}

```

Authentication and schema errors occur before streaming and use ordinary HTTP
status codes. Once streaming begins, HTTP 200 is already committed. Check
the final event rather than assuming 200 means generation succeeded.
An interrupted stream does not produce a fake done event. Missing terminal
events should be treated as failure by the frontend. HTTPX resources close on
stream completion or cancellation. Individual network read timeouts are not
an absolute total-generation deadline.

For React, use fetch with POST, X-API-Key, JSON body, a ReadableStream reader,
TextDecoder and SSE framing. Native EventSource does not support this POST
body and custom header combination. Swagger may buffer the stream; use a
terminal streaming client for a real visual test.

PowerShell live-stream example, using the demo key from .env.example:

```powershell
@'
{"messages":[{"role":"user","content":"Explain FastAPI."}],"temperature":0.7}
'@ | curl.exe -N -X POST http://127.0.0.1:8000/chat/stream -H "Content-Type: application/json" -H "X-API-Key: demo-local-key" --data-binary '@-'
```

### Compare

POST /compare accepts one conversation and two generation configurations.

```json
{
  "messages": [
    {"role": "user", "content": "Write an AI startup tagline."}
  ],
  "a": {"model": "gpt-6-luna", "temperature": 0.2, "max_output_tokens": 128},
  "b": {"model": "gpt-6-luna", "temperature": 1.2, "max_output_tokens": 128}
}
```

Both requests run concurrently with asyncio.gather(). In live mode this
consumes two provider requests. Response shape:

```json
{
  "a": {"response": null, "error": {"code": "provider_error", "message": "AI provider request failed", "status_code": 502}},
  "b": {"response": {"reply": "...", "model_used": "gpt-6-luna", "metrics": {"latency_ms": 800}}, "error": null},
  "elapsed_ms": 810
}
```

The sample is abbreviated; successful response fields match the full
ChatResponse contract. Per-side failure results keep the successful side
available. HTTP 200 means the comparison operation returned both results,
not that both provider calls succeeded. No automatic winner is chosen from
a single experiment. The frontend can export this JSON directly as a file.

### Errors (non-streaming)

401: missing or invalid application key.
422: invalid request body or unsupported model.
502: provider failure or malformed provider response.
503: provider rate limit/quota issue.
504: provider timeout.

## File structure

```text
app/
  config.py             # settings, model allowlist, live/demo mode
  schemas.py            # request, response, comparison and trace models
  dependencies.py       # authentication and shared service dependencies
  main.py               # app factory, lifespan, HTTP client, CORS, routers
  routers/
    health.py           # /health, /models
    chat.py             # /chat, /chat/stream
    compare.py          # /compare
  services/
    llm_client.py       # provider and safe demo implementations
    metrics.py          # measured metrics and trace
    errors.py           # consistent public errors
scripts/
  try_llm.py            # manual provider smoke check
  smoke_test.py         # optional offline test runner
tests/
  test_api.py
  test_llm_client.py
  test_schemas.py
.env.example
.gitignore
pyproject.toml
README.md
```

## Upgrade from Part 04

Back up your current project or commit it. Copy the app/, tests/, and scripts/
contents from this archive into the existing project; replace their matching
files. Copy pyproject.toml if you have not added other project dependencies;
otherwise merge it. Merge .gitignore and .env.example. Replace or merge README.
Keep your own .env and any frontend work. Run uv sync and your tests again.
The old tests expecting 502 for provider HTTP 429 should now expect 503;
the updated tests are included. Schema validation now rejects unallowed models
before provider access.

## Portfolio deployment

Use demo mode for an unprotected public portfolio deployment; demo results
are explicitly labelled and never contact OpenAI. Do not publish the live
application's APP_API_KEY in JavaScript or ship its OpenAI key. A shared live
key is appropriate for private/local use only. Use HTTPS, explicit CORS
origins, rate limits and spending controls before exposing paid live access.
This is a learning project, not a multi-tenant production service.

## References

- FastAPI: https://fastapi.tiangolo.com/advanced/custom-response/
- HTTPX: https://www.python-httpx.org/async/
- OpenAI Chat Completions: https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create
- OpenAI model deprecations: https://developers.openai.com/api/docs/deprecations
