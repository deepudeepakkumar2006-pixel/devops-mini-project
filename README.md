# End-to-End DevOps CI/CD Pipeline Mini-Project

A lightweight, production-style Python (Flask) web application demonstrating automated code quality checks, unit/integration testing, multi-stage Docker containerization, GitHub Actions CI/CD, and Prometheus observability with zero external database dependencies.

## Architecture Diagram

```text
+-------------------+       git push        +----------------------------------------+
|  Developer Laptop | --------------------> |          GitHub Actions CI/CD          |
| (PowerShell/Linux)|                       | 1. Checkout                            |
+-------------------+                       | 2. Lint (flake8)                       |
                                            | 3. Test (pytest)                       |
                                            | 4. Docker Build & Push                 |
                                            | 5. Deploy (Render Hook / SSH)          |
                                            +-------------------+--------------------+
                                                                |
                                                  Docker Push   v
                                            +----------------------------------------+
                                            |              Docker Hub                |
                                            | <user>/devops-mini-project:latest      |
                                            +-------------------+--------------------+
                                                                |
                                                   Deploy/Pull  v
+------------------------------------------------------------------------------------+
|                          Docker Compose Runtime (devops-net)                       |
|                                                                                    |
|   +------------------------------------+      scrape /metrics (15s)    +---------+ |
|   | Flask + Gunicorn Container (:5000) | <---------------------------- |Prometheus |
|   |  GET /         -> Status Dashboard |                               |  (:9090)  |
|   |  GET /health   -> HTTP 200 JSON    |                               +---------+ |
|   |  GET /metrics  -> Prometheus Text  |                                           |
|   |  POST /api/events -> In-Memory Log |                                           |
|   +------------------------------------+                                           |
+------------------------------------------------------------------------------------+
```

## Folder Structure

```text
devops-mini-project/
├── app/
│   ├── __init__.py
│   ├── main.py
│   └── templates/
│       └── index.html
├── tests/
│   └── test_app.py
├── monitoring/
│   └── prometheus.yml
├── .github/
│   └── workflows/
│       └── ci-cd.yml
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Quick Start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Lint and Test
flake8 app tests
pytest -v

# Run locally
python -m app.main
```

## Quick Start (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

flake8 app tests
pytest -v
python3 -m app.main
```

## Run with Docker Compose (Flask + Prometheus)

```powershell
docker compose up --build -d
docker compose ps
```

- **Status Dashboard:** http://localhost:5000
- **Health Check:** http://localhost:5000/health
- **Prometheus Metrics:** http://localhost:5000/metrics
- **Prometheus UI & Targets:** http://localhost:9090/targets

Stop and clean up:

```powershell
docker compose down
```

## GitHub Actions Secrets Configuration

In your GitHub repository, navigate to **Settings -> Secrets and variables -> Actions** and add:

| Secret Name | Purpose |
| :--- | :--- |
| `DOCKERHUB_USERNAME` | Your Docker Hub username |
| `DOCKERHUB_TOKEN` | Docker Hub Personal Access Token (Read & Write) |
| `RENDER_DEPLOY_HOOK_URL` | *(Optional)* Render Web Service Deploy Hook URL |
