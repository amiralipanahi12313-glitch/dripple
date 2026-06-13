# Dripple Documentation

Dripple is a modern, enterprise-grade social media platform built with microservices architecture.

## Quick Links

- Architecture Overview: architecture.md
- API Reference (OpenAPI 3.1): api/openapi.yaml
- Auth Service API: api/auth-service.md
- Post Service API: api/post-service.md
- User Service API: api/user-service.md
- WebSocket API: api/websocket-service.md
- Development Guide: development.md
- Deployment Guide: deployment.md

## Architecture

Dripple uses a microservices architecture with 15 independent services behind an API Gateway.

## Tech Stack

| Component | Technology |
|-----------|------------|
| Gateway | FastAPI + JWT |
| Services | FastAPI (15 microservices) |
| Database | PostgreSQL 16 |
| Cache | Redis 7 |
| Search | Elasticsearch 8 |
| Storage | MinIO (S3-compatible) |
| Message Queue | RabbitMQ |
| WebSocket | Native FastAPI |
| Container | Docker + Kubernetes |
| CI/CD | GitHub Actions |
| Monitoring | Prometheus + Grafana + ELK |
| CDN | Cloudflare |

## Service Overview

| Service | Port | Responsibility |
|---------|------|----------------|
| gateway | 8000 | API Gateway, routing, auth |
| auth-service | 8001 | Registration, login, JWT, 2FA |
| user-service | 8002 | User profiles, settings |
| post-service | 8003 | Posts, stories, reels |
| comment-service | 8004 | Comments, nested replies |
| follow-service | 8005 | Follow/unfollow, blocks |
| media-service | 8006 | File upload, optimization |
| notification-service | 8007 | Push notifications, email |
| chat-service | 8008 | Messaging |
| websocket-service | 8009 | Real-time events |
| search-service | 8010 | Elasticsearch search |
| recommendation-service | 8011 | AI recommendations |
| ai-service | 8012 | Content moderation, spam |
| analytics-service | 8013 | Metrics, dashboards |
| admin-service | 8014 | Admin panel |

## Security

- Argon2 Password Hashing
- JWT with Refresh Token Rotation
- Two-Factor Authentication (TOTP)
- Rate Limiting (100 req/min)
- CSRF Protection
- XSS Prevention
- SQL Injection Prevention (ORM)
- Content Security Policy
- CORS Configuration
- Container Signing (Cosign)
- Vulnerability Scanning (Trivy)
- Secret Scanning (Gitleaks)

## Performance Targets

| Metric | Target |
|--------|--------|
| API Response Time | under 200ms (p95) |
| Search Response | under 50ms |
| WebSocket Latency | under 10ms |
| Feed Generation | under 100ms |
| Image Upload | under 2 seconds |
| Cache Hit Rate | over 95 percent |
| Uptime | 99.99 percent |
