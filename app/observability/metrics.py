from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "orchestration_requests_total",
    "Orchestration requests",
    ["channel", "outcome"],
)
LATENCY = Histogram(
    "orchestration_latency_seconds",
    "End-to-end orchestration latency",
    ["channel"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60, 120),
)
DEP_LATENCY = Histogram(
    "dependency_latency_seconds",
    "Outbound dependency latency",
    ["dependency"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60),
)
