# Development Guide

## Prerequisites

- Python 3.12 or higher
- Docker and Docker Compose 2.x
- PostgreSQL 16
- Redis 7
- Elasticsearch 8
- RabbitMQ 3.x

## Quick Start

### Step 1: Clone Repository

git clone https://github.com/dripple/backend.git
cd backend

### Step 2: Start Infrastructure

docker compose up -d postgres redis elasticsearch rabbitmq minio

### Step 3: Setup Virtual Environment

python -m venv venv
source venv/bin/activate

### Step 4: Install Dependencies

pip install -r gateway/requirements.txt

for dir in services/*/; do
    if [ -f "$dir/requirements.txt" ]; then
        pip install -r "$dir/requirements.txt"
    fi
done

### Step 5: Initialize Database

psql -h localhost -U dripple -d dripple -f database/postgres/init.sql

### Step 6: Run Services

Terminal 1 - Gateway:
cd gateway && uvicorn main:app --reload --port 8000

Terminal 2 - Auth Service:
cd services/auth-service && uvicorn main:app --reload --port 8001

Terminal 3 - Post Service:
cd services/post-service && uvicorn main:app --reload --port 8003

Terminal 4 - User Service:
cd services/user-service && uvicorn main:app --reload --port 8002

Continue for other services as needed.

### Step 7: Run Tests

Unit tests:
pytest tests/unit/ -v --cov

Integration tests:
pytest tests/integration/ -v

All tests with coverage:
pytest tests/ -v --cov --cov-report=html

## Project Structure

dripple/
  gateway/              API Gateway
    main.py
    requirements.txt
    Dockerfile
  services/             15 Microservices
    auth-service/
    user-service/
    post-service/
      app/
        domain/         Entities, Value Objects
        application/    Use Cases, DTOs
        infrastructure/ Repositories, Cache
        presentation/   Routers, Schemas
      tests/
    comment-service/
    follow-service/
    media-service/
    notification-service/
    chat-service/
    websocket-service/
    search-service/
    recommendation-service/
    ai-service/
    analytics-service/
    admin-service/
  database/             Database schemas
  k8s/                  Kubernetes manifests
  docs/                 Documentation
  tests/                Integration and E2E tests

## Code Style

Format code:
black gateway/ services/

Sort imports:
isort gateway/ services/

Lint:
flake8 gateway/ services/ --max-line-length=120

Type check:
mypy gateway/ services/ --ignore-missing-imports

## Git Workflow

1. Create branch:
   git checkout -b feature/amazing-feature

2. Make changes and write tests

3. Format and lint:
   black . && flake8 .

4. Run tests:
   pytest

5. Commit:
   git commit -m "feat: add amazing feature"

6. Push:
   git push origin feature/amazing-feature

7. Create Pull Request to develop branch

8. Code review (at least 1 approval required)

9. Merge: Squash and merge to develop

10. Release: Merge develop to main

## Commit Convention

| Prefix | Description | Example |
|--------|-------------|---------|
| feat: | New feature | feat: add 2FA |
| fix: | Bug fix | fix: resolve pagination |
| docs: | Documentation | docs: update API |
| refactor: | Code change | refactor: extract service |
| test: | Tests | test: add integration tests |
| chore: | Maintenance | chore: update deps |
| security: | Security fix | security: fix XSS |
| perf: | Performance | perf: optimize query |

## Debugging

### VS Code Launch Configuration

Create .vscode/launch.json:

{
    "name": "Gateway",
    "type": "debugpy",
    "request": "launch",
    "module": "uvicorn",
    "args": ["main:app", "--reload", "--port", "8000"],
    "jinja": true,
    "cwd": "${workspaceFolder}/gateway"
}

### Database

Connect to PostgreSQL:
psql -h localhost -U dripple -d dripple

Useful queries:
\\d users
SELECT COUNT(*) FROM posts;
SELECT * FROM posts ORDER BY created_at DESC LIMIT 10;

### Redis

redis-cli
KEYS *
GET user:1
FLUSHDB

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Port already in use | lsof -i :8000 then kill -9 PID |
| Database connection refused | Check docker compose ps |
| Module not found | pip install -r requirements.txt |
| Tests failing | Check database is running |
