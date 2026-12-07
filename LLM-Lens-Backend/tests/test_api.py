import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY = "test-private-app-key"
HEADERS = {"X-API-Key": KEY}
BODY = {"messages": [{"role": "user", "content": "Hello"}]}


def settings(demo=False):
    return Settings(
        _env_file=None, openai_api_key="fake-openai-key",
        app_api_key=KEY, openai_model="gpt-6-luna",
        request_timeout=10, demo_mode=demo,
        cors_origins=["http://localhost:5173"]
    )


def completion_handler(request):
    assert request.headers["Authorization"] == "Bearer fake-openai-key"
    return httpx.Response(200, json={
        "model": "gpt-6-luna",
        "choices": [{"message": {"content": "Hello there!"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    })


def client_for(handler=completion_handler, *, demo=False):
    return TestClient(create_app(settings(demo), httpx.MockTransport(handler)))


def never_call(request):
    raise AssertionError("Provider must not be called")


def read_events(response):
    return [
        json.loads(line[6:])
        for line in response.iter_lines()
        if line.startswith("data: ")
    ]


def stream_event(data):
    return "data: " + json.dumps(data) + "\n\n"


def streaming_handler(request):
    payload = json.loads(request.content)
    assert payload["stream"] is True
    assert payload["stream_options"] == {"include_usage": True}
    chunks = [
        {"model": "gpt-6-luna", "choices": [{"delta": {"role": "assistant", "content": ""}}]},
        {"model": "gpt-6-luna", "choices": [{"delta": {"content": "Hello"}}]},
        {"model": "gpt-6-luna", "choices": [{"delta": {"content": " there!"}}]},
        {"model": "gpt-6-luna", "choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"model": "gpt-6-luna", "choices": [], "usage": {
            "prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15
        }},
    ]
    return httpx.Response(
        200, headers={"Content-Type": "text/event-stream"},
        content="".join(stream_event(chunk) for chunk in chunks) + "data: [DONE]\n\n"
    )


def test_health_check():
    with client_for(never_call) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


def test_app_key_check_uses_the_configured_key_without_generation():
    for demo in (True, False):
        with client_for(never_call, demo=demo) as client:
            assert client.get("/auth/check").status_code == 401
            assert client.get("/auth/check", headers={"X-API-Key": "demo-local-key"}).status_code == 401
            response = client.get("/auth/check", headers=HEADERS)
            assert response.status_code == 204
            assert not response.content


def test_valid_chat():
    with client_for() as client:
        response = client.post("/chat", headers=HEADERS, json=BODY)
        assert response.status_code == 200
        data = response.json()
        assert data["reply"] == "Hello there!"
        assert data["metrics"]["total_tokens"] == 15
        assert data["metrics"]["time_to_first_token_ms"] is None
        assert data["inspector"]["trace"][-1]["stage"] == "response_completed"
        assert "fake-openai-key" not in response.text
        assert KEY not in response.text


def test_invalid_chat():
    with client_for(never_call) as client:
        for body in (
            {"messages": []},
            {**BODY, "temperature": 3.5},
            {"messages": [{"role": "admin", "content": "Hello"}]},
            {**BODY, "model": "unknown-model"},
        ):
            assert client.post("/chat", headers=HEADERS, json=body).status_code == 422


def test_authentication_all_ai_routes():
    with client_for(never_call) as client:
        for route, body in (
            ("/chat", BODY), ("/chat/stream", BODY),
            ("/compare", {**BODY, "a": {}, "b": {}}),
        ):
            for headers in ({}, {"X-API-Key": "wrong-key"}):
                assert client.post(route, headers=headers, json=body).status_code == 401


def test_model_discovery():
    with client_for(never_call) as client:
        data = client.get("/models").json()
        assert data["default_model"] == "gpt-6-luna"
        assert "gpt-6-luna" in [model["id"] for model in data["models"]]


def test_provider_rate_limit():
    with client_for(lambda request: httpx.Response(429, json={"secret": "not-for-client"})) as client:
        response = client.post("/chat", headers=HEADERS, json=BODY)
        assert response.status_code == 503
        assert "not-for-client" not in response.text


def test_provider_error():
    with client_for(lambda request: httpx.Response(500)) as client:
        assert client.post("/chat", headers=HEADERS, json=BODY).status_code == 502


def test_provider_key_errors_across_query_routes():
    with client_for(lambda request: httpx.Response(401, text="private upstream detail")) as client:
        response = client.post("/chat", headers=HEADERS, json=BODY)
        assert response.status_code == 502
        assert "OPENAI_API_KEY" in response.json()["detail"]
        assert "private upstream detail" not in response.text
        events = read_events(client.post("/chat/stream", headers=HEADERS, json=BODY))
        assert events[-1]["error"]["code"] == "provider_auth"
        comparison = client.post("/compare", headers=HEADERS, json={**BODY, "a": {}, "b": {}}).json()
        assert all(comparison[side]["error"]["code"] == "provider_auth" for side in ("a", "b"))


def test_provider_timeout():
    def timeout(request):
        raise httpx.ReadTimeout("test timeout", request=request)
    with client_for(timeout) as client:
        assert client.post("/chat", headers=HEADERS, json=BODY).status_code == 504


def test_stream_success():
    with client_for(streaming_handler) as client:
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            events = read_events(response)
        assert [event["type"] for event in events] == ["delta", "delta", "done"]
        assert "".join(event["text"] for event in events[:-1]) == "Hello there!"
        result = events[-1]["response"]
        assert result["reply"] == "Hello there!"
        assert result["metrics"]["total_tokens"] == 15
        assert result["metrics"]["time_to_first_token_ms"] is not None
        assert result["metrics"]["latency_ms"] >= result["metrics"]["time_to_first_token_ms"]


def test_interrupted_stream():
    def interrupted(request):
        return httpx.Response(200, content=stream_event({"choices": [{"delta": {"content": "Partial"}}]}))
    with client_for(interrupted) as client:
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            events = read_events(response)
        assert [event["type"] for event in events] == ["delta", "error"]
        assert events[-1]["error"]["status_code"] == 502


def test_stream_provider_error():
    with client_for(lambda request: httpx.Response(429)) as client:
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            assert response.status_code == 200
            events = read_events(response)
        assert len(events) == 1
        assert events[0]["type"] == "error"
        assert events[0]["error"]["status_code"] == 503


def test_compare_is_concurrent():
    received = []
    arrived = None

    async def handler(request):
        nonlocal arrived
        if arrived is None:
            arrived = asyncio.Event()
        payload = json.loads(request.content)
        received.append(payload["temperature"])
        if len(received) == 2:
            arrived.set()
        # If execution is sequential, this times out and the test fails.
        await asyncio.wait_for(arrived.wait(), timeout=2)
        return completion_handler(request)

    with client_for(handler) as client:
        response = client.post("/compare", headers=HEADERS, json={
            **BODY, "a": {"temperature": 0.2}, "b": {"temperature": 1.2}
        })
        assert response.status_code == 200
        data = response.json()
        assert sorted(received) == [0.2, 1.2]
        assert data["a"]["response"]["reply"] == "Hello there!"
        assert data["b"]["response"]["reply"] == "Hello there!"
        assert data["a"]["response"]["inspector"]["endpoint"] == "/compare"
        assert data["a"]["response"]["inspector"]["request_id"] != data["b"]["response"]["inspector"]["request_id"]


def test_compare_partial_error():
    def handler(request):
        if json.loads(request.content)["temperature"] == 0.2:
            return httpx.Response(500)
        return completion_handler(request)
    with client_for(handler) as client:
        data = client.post("/compare", headers=HEADERS, json={
            **BODY, "a": {"temperature": 0.2}, "b": {"temperature": 1.2}
        }).json()
        assert data["a"]["error"]["status_code"] == 502
        assert data["a"]["response"] is None
        assert data["b"]["error"] is None
        assert data["b"]["response"]["reply"] == "Hello there!"


def test_demo_mode_never_calls_provider():
    with client_for(never_call, demo=True) as client:
        response = client.post("/chat", headers=HEADERS, json=BODY)
        assert response.status_code == 200
        assert response.json()["mode"] == "demo"
        assert response.json()["metrics"]["total_tokens"] is None
        assert response.json()["reply"].startswith("Demo response")
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            events = read_events(response)
        assert events[-1]["response"]["mode"] == "demo"
        assert events[-1]["response"]["metrics"]["total_tokens"] is None
        assert "".join(event["text"] for event in events[:-1]) == events[-1]["response"]["reply"]
        compare = client.post("/compare", headers=HEADERS, json={**BODY, "a": {}, "b": {}})
        assert compare.status_code == 200
        assert compare.json()["a"]["response"]["mode"] == "demo"


def test_cors_preflight():
    with client_for(never_call) as client:
        response = client.options("/chat", headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-api-key",
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
        response = client.options("/chat", headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST"
        })
        assert response.status_code == 400


def test_stream_fragmented_bytes():
    class Fragmented(httpx.AsyncByteStream):
        async def __aiter__(self):
            event = stream_event({"model": "gpt-6-luna", "choices": [{"delta": {"content": "Hello"}}]}).encode()
            yield event[:9]
            yield event[9:-1]
            yield event[-1:] + b"data: [DONE]\n\n"

    def handler(request):
        return httpx.Response(200, stream=Fragmented(), headers={"Content-Type": "text/event-stream"})

    with client_for(handler) as client:
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            events = read_events(response)
        assert [event["type"] for event in events] == ["delta", "done"]
        assert events[0]["text"] == "Hello"
        assert events[-1]["response"]["metrics"]["total_tokens"] is None


def test_stream_malformed_json():
    with client_for(lambda request: httpx.Response(200, content="data: invalid-json\n\n")) as client:
        with client.stream("POST", "/chat/stream", headers=HEADERS, json=BODY) as response:
            events = read_events(response)
        assert events[0]["type"] == "error"
        assert events[0]["error"]["status_code"] == 502


def test_invalid_stream_and_comparison():
    with client_for(never_call) as client:
        assert client.post("/chat/stream", headers=HEADERS, json={"messages": []}).status_code == 422
        assert client.post("/compare", headers=HEADERS, json={
            **BODY, "a": {"temperature": 0.2}, "b": {"model": "unsupported"}
        }).status_code == 422
