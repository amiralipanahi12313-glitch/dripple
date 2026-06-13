# Deployment Guide

## Production Architecture

15 microservices on Kubernetes with:
- Auto-scaling via HPA
- Service Mesh with Istio
- Blue/Green and Canary Deployments
- Automated Rollbacks
- GitOps with ArgoCD

## Prerequisites

- Kubernetes 1.29 or higher
- Helm 3.x
- kubectl configured
- Container Registry access (GHCR)
- cert-manager for TLS
- Nginx Ingress Controller

## Deployment Steps

### Step 1: Create Namespace

kubectl apply -f k8s/namespace.yaml

### Step 2: Apply ConfigMaps and Secrets

kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml

### Step 3: Deploy Infrastructure

kubectl apply -f k8s/infrastructure/

### Step 4: Deploy Services

kubectl apply -f k8s/deployments/
kubectl apply -f k8s/services/

### Step 5: Setup Ingress

kubectl apply -f k8s/ingress.yaml

### Step 6: Setup Auto-scaling

kubectl apply -f k8s/hpa/

### Step 7: Verify Deployment

Check pods:
kubectl get pods -n dripple -o wide

Check services:
kubectl get services -n dripple

Check ingress:
kubectl get ingress -n dripple

Test health:
curl https://api.dripple.com/health

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| DATABASE_URL | PostgreSQL connection | Yes |
| REDIS_URL | Redis connection | Yes |
| ELASTICSEARCH_URL | Elasticsearch URL | Yes |
| RABBITMQ_URL | RabbitMQ URL | Yes |
| JWT_SECRET | JWT signing secret | Yes |
| GOOGLE_CLIENT_ID | Google OAuth | No |
| APPLE_CLIENT_ID | Apple OAuth | No |

## Scaling

Manual scale:
kubectl scale deployment post-service --replicas=10 -n dripple

## Monitoring

| Tool | URL |
|------|-----|
| Grafana | https://grafana.dripple.com |
| Prometheus | https://prometheus.dripple.com |
| Kibana | https://kibana.dripple.com |

## Rollback

Rollback specific service:
kubectl rollout undo deployment/post-service -n dripple

Rollback all:
kubectl rollout undo deployment -n dripple --all

Rollback to revision:
kubectl rollout history deployment/post-service -n dripple
kubectl rollout undo deployment/post-service --to-revision=3 -n dripple

## Backup and Restore

Database backup:
pg_dump -h postgres.dripple.com -U dripple -d dripple \
  --format=custom --file=backup_$(date +%Y%m%d).dump

Database restore:
pg_restore -h postgres.dripple.com -U dripple -d dripple \
  --clean --if-exists backup_20260613.dump

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Pods not starting | kubectl describe pod NAME |
| CrashLoopBackOff | kubectl logs POD_NAME --previous |
| Service not accessible | kubectl get endpoints |
| Database connection | kubectl port-forward svc/postgres 5432:5432 |
