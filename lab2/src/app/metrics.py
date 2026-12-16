from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response


# ---------------------------------------------------------------------------
# HTTP metrics
# ---------------------------------------------------------------------------

HTTP_REQUESTS = Counter(
    "crm_http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)

HTTP_ERRORS = Counter(
    "crm_http_errors_total",
    "Total number of HTTP 5xx errors",
    ["method", "endpoint", "status"],
)

HTTP_REQUEST_DURATION = Histogram(
    "crm_http_request_duration_seconds",
    "HTTP request processing duration in seconds",
    ["method", "endpoint"],
    buckets=(
        0.01,
        0.025,
        0.05,
        0.1,
        0.25,
        0.5,
        1.0,
        2.5,
        5.0,
        10.0,
    ),
)


# ---------------------------------------------------------------------------
# Metrics endpoint
# ---------------------------------------------------------------------------

def metrics_response() -> Response:
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )