from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter(
    "insightflow_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "insightflow_http_request_latency_seconds",
    "HTTP request latency",
    ["method", "path"],
)
LLM_TOKENS = Counter(
    "insightflow_llm_tokens_total",
    "LLM tokens consumed",
    ["provider", "model", "type"],
)
