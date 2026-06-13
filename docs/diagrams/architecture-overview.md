# Architecture Overview Diagram

## System Architecture

Cloudflare CDN
  |
Kubernetes Cluster
  |
  Istio Service Mesh (Traffic Management, mTLS, Circuit Breaking)
  |
  Nginx Ingress Controller
  |
  Gateway Pods (FastAPI, HPA: 3 to 20)
  |
  15 Microservice Deployments:
    Auth Service (8001)
    User Service (8002)
    Post Service (8003)
    Comment Service (8004)
    Follow Service (8005)
    Media Service (8006)
    Notification Service (8007)
    Chat Service (8008)
    WebSocket Service (8009)
    Search Service (8010)
    Recommendation Service (8011)
    AI Service (8012)
    Analytics Service (8013)
    Admin Service (8014)
  |
  Data Layer:
    PostgreSQL 16 (3 replicas)
    Redis 7 (3 replicas)
    Elasticsearch 8 (3 replicas)
    RabbitMQ 3.x (3 replicas)
    MinIO (S3-compatible)
  |
  Monitoring:
    Prometheus + Grafana
    ELK Stack (Elasticsearch, Logstash, Kibana)

## Network Flow

External traffic arrives at Cloudflare CDN.
Cloudflare handles DDoS protection, SSL termination, and caching.
Traffic forwarded to Kubernetes Nginx Ingress.
Nginx routes to Gateway Service based on path.
Gateway authenticates JWT and proxies to appropriate microservice.
Microservice processes request and returns response.
Response flows back through Gateway, Nginx, CDN to client.
