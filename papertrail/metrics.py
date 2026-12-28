from collections import Counter
from time import perf_counter

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


requests_total = Counter()
request_duration_seconds = Counter()


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = perf_counter()
        response = await call_next(request)
        duration = perf_counter() - started
        key = f"{request.method} {request.url.path} {response.status_code}"
        requests_total[key] += 1
        request_duration_seconds[key] += duration
        response.headers["X-Process-Time-Ms"] = str(round(duration * 1000, 2))
        return response


def prometheus_text() -> str:
    lines = [
        "# HELP papertrail_requests_total Total HTTP requests by route and status.",
        "# TYPE papertrail_requests_total counter",
    ]
    for key, value in sorted(requests_total.items()):
        method, path, status = key.split(" ", 2)
        lines.append(
            f'papertrail_requests_total{{method="{method}",path="{path}",status="{status}"}} {value}'
        )
    lines.extend([
        "# HELP papertrail_request_duration_seconds Cumulative request duration.",
        "# TYPE papertrail_request_duration_seconds counter",
    ])
    for key, value in sorted(request_duration_seconds.items()):
        method, path, status = key.split(" ", 2)
        lines.append(
            f'papertrail_request_duration_seconds{{method="{method}",path="{path}",status="{status}"}} {value:.6f}'
        )
    return "\n".join(lines) + "\n"

