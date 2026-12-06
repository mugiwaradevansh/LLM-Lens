from time import perf_counter
from uuid import uuid4

from app.schemas import ResponseMetrics, TraceEvent


class RequestTrace:
    def __init__(self):
        self.request_id = str(uuid4())
        self.started = perf_counter()
        self.events: list[TraceEvent] = []
        self.mark("service_started")

    def elapsed_ms(self) -> float:
        return round((perf_counter() - self.started) * 1000, 2)

    def mark(self, stage: str) -> float:
        elapsed = self.elapsed_ms()
        self.events.append(TraceEvent(stage=stage, elapsed_ms=elapsed))
        return elapsed


def build_metrics(
    usage: dict | None,
    latency_ms: float,
    ttft_ms: float | None = None,
) -> ResponseMetrics:
    usage = usage or {}
    output_tokens = usage.get("completion_tokens")
    # End-to-end throughput, not the model's internal decode speed.
    throughput = None
    if output_tokens is not None and latency_ms > 0:
        throughput = round(output_tokens / (latency_ms / 1000), 2)

    return ResponseMetrics(
        input_tokens=usage.get("prompt_tokens"),
        output_tokens=output_tokens,
        total_tokens=usage.get("total_tokens"),
        latency_ms=latency_ms,
        time_to_first_token_ms=ttft_ms,
        tokens_per_second=throughput,
    )
