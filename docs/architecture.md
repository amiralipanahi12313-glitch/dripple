# Dripple Architecture

## Overview

Dripple is built on Clean Architecture plus Microservices pattern
with Domain-Driven Design principles.

## Design Principles

1. Separation of Concerns
2. Loose Coupling
3. High Cohesion
4. Scalability via Kubernetes HPA
5. Resilience with circuit breakers and retries
6. Observability with metrics, logging, and tracing

## Architecture Layers (per service)

Each microservice follows Clean Architecture with 4 layers:

Layer 1 - Presentation
- Routers (FastAPI endpoints)
- Schemas (Pydantic models)
- Middleware (Auth, Rate Limit, Security Headers)

Layer 2 - Application
- Use Cases (business logic orchestration)
- DTOs (Input/Output data transfer objects)
- Interfaces (Repository contracts)

Layer 3 - Domain
- Entities (core business objects)
- Value Objects (immutable objects like Caption, Media, Location)
- Enums (PostType, etc.)

Layer 4 - Infrastructure
- Repositories (SQLAlchemy implementations)
- Cache (Redis adapters)
- Storage (MinIO adapter)
- Search (Elasticsearch adapter)

## Data Flow

### Read Flow (Query)

Client sends request to Cloudflare CDN.
CDN forwards to Nginx Ingress.
Nginx routes to Gateway.
Gateway authenticates JWT and forwards to Service.
Service checks Redis Cache.
If cache hit, returns immediately.
If cache miss, queries PostgreSQL, caches result, then returns.

### Write Flow (Command)

Client sends POST/PUT/DELETE to Nginx.
Nginx routes to Gateway.
Gateway authenticates and forwards to Service.
Service writes to PostgreSQL.
After successful write, Service publishes event to RabbitMQ.
Subscribers process events:
- Notification Service sends push notifications
- Analytics Service records metrics
- Search Service indexes in Elasticsearch

## Database Schema

Key tables and their purpose:

- users: User accounts (indexes: username, email)
- posts: Content posts (indexes: user_id, created_at DESC)
- comments: Post comments (indexes: post_id, user_id, parent_id)
- likes: Post likes (unique: user_id + post_id)
- comment_likes: Comment likes (unique: user_id + comment_id)
- followers: Follow relationships (unique: follower_id + following_id)
- blocks: User blocks (unique: blocker_id + blocked_id)
- messages: Chat messages (indexes: sender_id, receiver_id)
- conversations: Chat conversations (indexes: user1_id, user2_id)
- notifications: User notifications (indexes: user_id, is_read)
- notification_settings: Per-user settings (unique: user_id)
- hashtags: Trending hashtags (unique: name)
- post_hashtags: Post-hashtag associations (PK: post_id + hashtag_id)
- saved_posts: Bookmarks (unique: user_id + post_id)
- reports: Content reports (index: status)
- comment_reports: Comment reports
- refresh_tokens: JWT refresh tokens (unique: token)
- otp_codes: 2FA codes (index: user_id)
- user_sessions: Active sessions (unique: session_id)
- user_interactions: For AI recommendations (index: user_id)
- user_interests: For AI recommendations (index: user_id)
- admin_users: Admin accounts (unique: username)
- admin_actions: Audit log
- analytics_events: Event tracking (indexes: event_type, created_at)
- hourly_metrics: Aggregated hourly stats
- daily_metrics: Aggregated daily stats
- realtime_counters: Live counters

## Caching Strategy

| Cache Type | TTL | Storage |
|------------|-----|---------|
| User Profile | 1 hour | Redis |
| Feed (per user) | 5 minutes | Redis |
| Trending Posts | 2 minutes | Redis |
| Search Results | 30 seconds | Redis |
| Session Data | 24 hours | Redis |
| Rate Limit Counters | 1 minute | Redis |
| Online Users | Real-time | Redis |

## Message Queue Topics

| Topic | Publisher | Subscribers |
|-------|-----------|-------------|
| like_queue | Post Service | Notification, Analytics |
| comment_queue | Comment Service | Notification, Analytics |
| follow_queue | Follow Service | Notification |
| message_queue | Chat Service | Notification, WebSocket |
| email_queue | Auth Service | Email Worker |
| moderation_queue | AI Service | Admin Service |

## Scaling Strategy

| Service | Min Pods | Max Pods | Scale Metric |
|---------|----------|----------|--------------|
| Gateway | 3 | 20 | CPU at 70 percent |
| Post Service | 3 | 50 | CPU at 65 percent |
| Chat Service | 2 | 100 | Active Connections |
| Media Service | 2 | 10 | CPU at 60 percent |
| Search Service | 2 | 10 | Request Rate |
| Other Services | 2 | 10 | CPU at 70 percent |

## Deployment Architecture

Cloudflare CDN at the edge.
Kubernetes Cluster with Istio Service Mesh.
Nginx Ingress Controller for routing.
15 Service Deployments with HPA auto-scaling.
PostgreSQL, Redis, Elasticsearch, RabbitMQ, MinIO as StatefulSets.
Prometheus and Grafana for monitoring.
ELK Stack for logging.
