"""Flask web service with dashboard, health check, and Prometheus metrics."""

from datetime import datetime, timezone
import os
import platform
import time

from flask import Flask, Response, g, jsonify, render_template, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
import psutil

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
SERVICE_NAME = "devops-mini-project"


def create_app():
    """Application factory creating an isolated Flask + Prometheus instance."""
    app = Flask(__name__, template_folder="templates")

    start_time = time.time()
    registry = CollectorRegistry()

    request_count = Counter(
        "flask_http_requests_total",
        "Total HTTP requests served by the Flask application",
        ["method", "endpoint", "http_status"],
        registry=registry,
    )
    request_latency = Histogram(
        "flask_http_request_duration_seconds",
        "HTTP request processing latency in seconds",
        ["method", "endpoint"],
        registry=registry,
    )
    cpu_usage_gauge = Gauge(
        "system_cpu_usage_percent",
        "Current system CPU utilization percentage",
        registry=registry,
    )
    memory_usage_gauge = Gauge(
        "system_memory_usage_percent",
        "Current system memory utilization percentage",
        registry=registry,
    )
    memory_used_bytes_gauge = Gauge(
        "system_memory_used_bytes",
        "Current system memory used in bytes",
        registry=registry,
    )
    uptime_gauge = Gauge(
        "app_uptime_seconds",
        "Application uptime in seconds",
        registry=registry,
    )

    # Self-contained in-memory state (no external database required)
    state = {
        "total_requests": 0,
        "events": [
            {
                "id": 1,
                "stage": "CI Lint & Test",
                "status": "passed",
                "detail": "flake8 and pytest suite passed cleanly",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            {
                "id": 2,
                "stage": "Container Build",
                "status": "passed",
                "detail": "Python 3.11-slim image built with healthcheck",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            {
                "id": 3,
                "stage": "Monitoring Hook",
                "status": "active",
                "detail": "Prometheus scraping /metrics every 15s",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        ],
    }

    def collect_system_snapshot():
        """Gather live CPU, memory, and uptime statistics using psutil."""
        cpu_percent = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        uptime_seconds = round(time.time() - start_time, 2)

        cpu_usage_gauge.set(cpu_percent)
        memory_usage_gauge.set(memory.percent)
        memory_used_bytes_gauge.set(memory.used)
        uptime_gauge.set(uptime_seconds)

        return {
            "cpu_percent": round(cpu_percent, 1),
            "memory_percent": round(memory.percent, 1),
            "memory_used_mb": round(memory.used / (1024 * 1024), 1),
            "memory_total_mb": round(memory.total / (1024 * 1024), 1),
            "uptime_seconds": uptime_seconds,
        }

    @app.before_request
    def start_timer():
        g.request_start_time = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        elapsed = time.perf_counter() - getattr(
            g, "request_start_time", time.perf_counter()
        )
        endpoint = request.endpoint or "unknown"

        if endpoint != "metrics":
            state["total_requests"] += 1

        request_count.labels(
            method=request.method,
            endpoint=endpoint,
            http_status=str(response.status_code),
        ).inc()
        request_latency.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(elapsed)
        return response

    @app.route("/")
    def index():
        """Render the HTML status and observability dashboard."""
        snapshot = collect_system_snapshot()
        metadata = {
            "service": SERVICE_NAME,
            "version": os.getenv("APP_VERSION", APP_VERSION),
            "environment": os.getenv("APP_ENV", "production"),
            "build_number": os.getenv("BUILD_NUMBER", "local-dev"),
            "git_commit": os.getenv("GIT_COMMIT", "HEAD")[:8],
            "hostname": platform.node(),
            "python_version": platform.python_version(),
        }
        return render_template(
            "index.html",
            meta=metadata,
            stats=snapshot,
            total_requests=state["total_requests"],
            events=state["events"],
        )

    @app.route("/health")
    def health():
        """Lightweight liveness/readiness JSON probe returning HTTP 200."""
        uptime_seconds = round(time.time() - start_time, 2)
        payload = {
            "status": "healthy",
            "service": SERVICE_NAME,
            "version": os.getenv("APP_VERSION", APP_VERSION),
            "uptime_seconds": uptime_seconds,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return jsonify(payload), 200

    @app.route("/metrics")
    def metrics():
        """Expose Prometheus metrics in standard text exposition format."""
        collect_system_snapshot()
        return Response(
            generate_latest(registry),
            mimetype=CONTENT_TYPE_LATEST,
        )

    @app.route("/api/status")
    def api_status():
        """JSON status endpoint backing live dashboard polling."""
        snapshot = collect_system_snapshot()
        return jsonify(
            {
                "status": "healthy",
                "service": SERVICE_NAME,
                "version": os.getenv("APP_VERSION", APP_VERSION),
                "environment": os.getenv("APP_ENV", "production"),
                "build_number": os.getenv("BUILD_NUMBER", "local-dev"),
                "git_commit": os.getenv("GIT_COMMIT", "HEAD")[:8],
                "total_requests": state["total_requests"],
                "metrics": snapshot,
                "events": state["events"],
            }
        )

    @app.route("/api/events", methods=["POST"])
    def add_event():
        """Record an in-memory pipeline event for testing and live demos."""
        body = request.get_json(silent=True) or {}
        stage = str(body.get("stage", "")).strip()
        detail = str(body.get("detail", "")).strip()
        status = str(body.get("status", "passed")).strip().lower()

        if not stage or not detail:
            return (
                jsonify({"error": "Both 'stage' and 'detail' are required."}),
                400,
            )

        if status not in {"passed", "active", "warning", "failed"}:
            status = "passed"

        event = {
            "id": len(state["events"]) + 1,
            "stage": stage,
            "status": status,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        state["events"].insert(0, event)
        state["events"] = state["events"][:20]
        return jsonify(event), 201

    return app


app = create_app()


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    debug_mode = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug_mode)
