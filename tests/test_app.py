"""Unit and integration tests for the DevOps Flask application."""

import pytest

from app.main import APP_VERSION, create_app


@pytest.fixture()
def client():
    """Provide an isolated Flask test client per test case."""
    flask_app = create_app()
    flask_app.config.update({"TESTING": True})
    with flask_app.test_client() as test_client:
        yield test_client


def test_dashboard_route_returns_html(client):
    """GET / should return HTTP 200 with the status dashboard markup."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"DevOps CI/CD Service Dashboard" in response.data
    assert APP_VERSION.encode("utf-8") in response.data


def test_health_endpoint_returns_200_json(client):
    """GET /health should return HTTP 200 with healthy JSON payload."""
    response = client.get("/health")
    assert response.status_code == 200

    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "devops-mini-project"
    assert data["version"] == APP_VERSION
    assert "uptime_seconds" in data
    assert "timestamp" in data


def test_metrics_endpoint_exposes_prometheus_series(client):
    """GET /metrics should expose request, latency, CPU, and memory metrics."""
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.content_type

    body = response.data.decode("utf-8")
    assert "flask_http_requests_total" in body
    assert "flask_http_request_duration_seconds" in body
    assert "system_cpu_usage_percent" in body
    assert "system_memory_usage_percent" in body
    assert "app_uptime_seconds" in body


def test_api_status_returns_telemetry_and_events(client):
    """GET /api/status should return live metrics and seeded pipeline logs."""
    response = client.get("/api/status")
    assert response.status_code == 200

    payload = response.get_json()
    assert payload["status"] == "healthy"
    assert "cpu_percent" in payload["metrics"]
    assert "memory_percent" in payload["metrics"]
    assert isinstance(payload["events"], list)
    assert len(payload["events"]) >= 1


def test_add_event_validates_and_persists_in_memory(client):
    """POST /api/events should validate input and store new events."""
    bad_resp = client.post("/api/events", json={"stage": ""})
    assert bad_resp.status_code == 400

    create_resp = client.post(
        "/api/events",
        json={
            "stage": "Integration Test",
            "detail": "Verified in-memory event persistence",
            "status": "passed",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()
    assert created["stage"] == "Integration Test"

    status_resp = client.get("/api/status")
    events = status_resp.get_json()["events"]
    assert events[0]["stage"] == "Integration Test"
