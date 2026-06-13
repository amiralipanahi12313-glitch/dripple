# Data Flow Diagram

## Read Flow (Query)

Client sends GET request.
Request passes through CDN and Nginx to Gateway.
Gateway authenticates JWT token.
Gateway forwards to appropriate Service.
Service checks Redis Cache.
If cache hit: Returns cached data immediately.
If cache miss: Queries PostgreSQL.
Result is cached in Redis for future requests.
Response returns to client.

Flow:
Client -> CDN -> Nginx -> Gateway -> Service -> Cache -> Database -> Response

## Write Flow (Command)

Client sends POST/PUT/DELETE request.
Request passes through Nginx to Gateway.
Gateway authenticates JWT token.
Gateway forwards to appropriate Service.
Service writes to PostgreSQL.
After successful write, Service publishes event to RabbitMQ.
Event subscribers process:
- Notification Service: Sends push notification to affected users
- Analytics Service: Records event for metrics
- Search Service: Indexes content in Elasticsearch

Flow:
Client -> Nginx -> Gateway -> Service -> PostgreSQL
                                    -> RabbitMQ
                                       -> Notification Service
                                       -> Analytics Service
                                       -> Search Service (Elasticsearch)

## WebSocket Flow

Client A connects to WebSocket Service.
Client B connects to WebSocket Service.
Client A sends message event.
WebSocket Service delivers to Client B if online.
WebSocket Service publishes to Redis Pub/Sub.
If Client B is on different pod, Redis Pub/Sub delivers.
Message also saved to PostgreSQL via Chat Service.

Flow:
Client A <-> WebSocket Service <-> Redis Pub/Sub <-> Client B
                                     -> PostgreSQL
