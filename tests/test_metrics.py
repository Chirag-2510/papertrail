from papertrail.metrics import prometheus_text, request_duration_seconds, requests_total


def test_metrics_are_prometheus_compatible() -> None:
    requests_total["GET /health 200"] += 1
    request_duration_seconds["GET /health 200"] += 0.012

    output = prometheus_text()

    assert 'papertrail_requests_total{method="GET",path="/health",status="200"}' in output
    assert "papertrail_request_duration_seconds" in output

