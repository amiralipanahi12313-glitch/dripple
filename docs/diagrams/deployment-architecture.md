# Deployment Architecture

## CI/CD Pipeline

Git Push triggers workflow.
Workflow runs Test Suite (unit, integration, e2e).
If tests pass, Lint Check runs (Black, Flake8, MyPy, Bandit).
If lint passes, Build Images for all 15 services.
Images pushed to GHCR (GitHub Container Registry).
Vulnerability Scan with Trivy.
SBOM Generation with Syft.
Deploy to Staging environment.
Smoke Tests verify staging deployment.
If smoke tests pass, Canary Deploy to Production (10 percent traffic).
Monitor canary for 5 minutes.
If error rate is acceptable, Full Deploy to Production (100 percent).
If deployment fails, Auto Rollback triggers.
Notifications sent to Slack and Discord.

## Kubernetes Cluster

Cluster contains single namespace: dripple.

Within namespace:
- 15 Deployments (one per microservice)
- 15 Services (ClusterIP for internal communication)
- ConfigMaps (non-sensitive configuration)
- Secrets (sensitive data, encrypted)
- HPA definitions (auto-scaling policies)
- Ingress (Nginx with TLS)

Infrastructure runs as StatefulSets:
- PostgreSQL (3 replicas)
- Redis (3 replicas)
- Elasticsearch (3 replicas)
- RabbitMQ (3 replicas)
- MinIO (single instance with persistent volume)

Monitoring stack:
- Prometheus for metrics collection
- Grafana for dashboards
- Elasticsearch for log storage
- Kibana for log visualization

## Environments

| Environment | URL | Purpose |
|-------------|-----|---------|
| Development | localhost | Local development |
| Staging | staging-api.dripple.com | Pre-production testing |
| Production | api.dripple.com | Live production |
