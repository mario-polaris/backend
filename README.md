# FileForge

Async file processing platform built with a microservices architecture. Upload files, process them through a configurable pipeline (metadata extraction, thumbnail generation, format conversion), and get notified via webhooks when processing completes.

## Architecture

```
                         ┌──────────────┐
            Client ────→ │  API Gateway  │ (:8000)
                         └──────┬───────┘
              ┌────────────┬────┼─────┬──────────────┬──────────────┐
              ▼            ▼    ▼     ▼              ▼              ▼
        ┌──────────┐ ┌────────┐ ┌──────────┐ ┌────────────┐ ┌──────────┐
        │Auth      │ │Upload  │ │Processing│ │Notification│ │Billing   │
        │(gRPC+HTTP│ │Service │ │Service   │ │Service     │ │& Usage   │
        │:8001/:50 │ │:8002   │ │:8003     │ │:8004       │ │:8005     │
        │051)      │ │        │ │          │ │            │ │          │
        └──────────┘ └───┬────┘ └────┬─────┘ └─────┬──────┘ └────┬─────┘
                          │          │              │             │
                          └────┬─────┘              │             │
                               ▼                    │             │
                         ┌──────────┐               │             │
                         │ RabbitMQ │───────────────┴─────────────┘
                         └──────────┘
               ┌──────────┐  ┌───────┐  ┌────────┐
               │PostgreSQL│  │ Redis │  │ MinIO  │
               └──────────┘  └───────┘  └────────┘
```

### Services

| Service | Description | Communication |
|---------|-------------|---------------|
| **API Gateway** | Single entry point. Routes requests, validates auth via gRPC, enforces rate limits, circuit breaker per downstream service. | HTTP in, gRPC to auth, HTTP to services |
| **Auth** | User registration/login, JWT access+refresh tokens with rotation, API key management, RBAC. Exposes a gRPC server for fast token validation by the gateway. | gRPC + HTTP |
| **Upload** | File upload with validation (type, size, magic bytes), MinIO object storage, presigned download URLs. Publishes `file.uploaded` events. | HTTP, RabbitMQ publish |
| **Processing** | Consumes `file.uploaded` events. Runs a 3-stage pipeline: metadata extraction, thumbnail generation (Pillow), WebP format conversion. Publishes `file.processed` / `file.failed`. | RabbitMQ consume/publish |
| **Notification** | Consumes processing results. Delivers webhooks with HMAC-SHA256 signed payloads. Exponential backoff retry with configurable max attempts. | RabbitMQ consume, HTTP out |
| **Billing & Usage** | Consumes upload and processing events to meter usage. Per-user quota enforcement (uploads/month, storage, processing). Usage reports by billing period. | RabbitMQ consume, HTTP |

### Infrastructure

- **PostgreSQL** — One database per service (database-per-service pattern)
- **Redis** — Rate limiting (sliding window) and caching
- **RabbitMQ** — Event-driven messaging with dead-letter queues
- **MinIO** — S3-compatible object storage (uploads + thumbnails buckets)
- **Jaeger** — Distributed tracing via OpenTelemetry

## Tech Stack

- Python 3.12, FastAPI, Pydantic v2
- SQLAlchemy 2.0 (async) + Alembic migrations
- gRPC (auth service ↔ gateway)
- aio-pika (async RabbitMQ)
- Pillow (image processing)
- Docker + Docker Compose

## Getting Started

### Prerequisites

- Docker and Docker Compose

### Run

```bash
cp .env.example .env
docker compose up --build
```

This starts all 6 services + infrastructure (~11 containers). Wait for health checks to pass, then the API is available at `http://localhost:8000`.

### Verify

```bash
# Health check
curl http://localhost:8000/health

# Register a user
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@example.com", "password": "securepass123"}'

# Login
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@example.com", "password": "securepass123"}'

# Upload a file (use the access_token from login)
curl -X POST http://localhost:8000/files/ \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@photo.jpg"

# Check processing status
curl http://localhost:8000/jobs/ \
  -H "Authorization: Bearer <access_token>"

# Check usage/quota
curl http://localhost:8000/usage/quota \
  -H "Authorization: Bearer <access_token>"
```

### Management UIs

| Tool | URL |
|------|-----|
| RabbitMQ Management | http://localhost:15672 (fileforge / fileforge_secret) |
| MinIO Console | http://localhost:9001 (fileforge / fileforge_secret) |
| Jaeger Tracing | http://localhost:16686 |

## Event Flow

```
User uploads file
  → Upload Service saves to MinIO, publishes "file.uploaded"
     → Processing Service picks it up, runs pipeline
     → Billing Service increments upload counter + storage used

Processing completes
  → Processing Service publishes "file.processed"
     → Notification Service delivers webhook to user's registered URL
     → Billing Service increments processing usage

Processing fails (after retries)
  → Processing Service publishes "file.failed"
     → Notification Service delivers failure webhook
     → Message goes to dead-letter queue for inspection
```

## Project Structure

```
.
├── docker-compose.yml
├── gateway/                   # API Gateway
│   ├── app/
│   │   ├── middleware/        # Auth (gRPC), rate limiter, circuit breaker
│   │   └── routes/            # Reverse proxy routing
│   └── Dockerfile
├── services/
│   ├── auth/                  # Auth Service (gRPC + REST)
│   │   ├── app/
│   │   │   ├── api/           # REST endpoints
│   │   │   ├── grpc_server/   # gRPC token validation server
│   │   │   ├── models/        # SQLAlchemy models
│   │   │   ├── schemas/       # Pydantic schemas
│   │   │   └── services/      # Business logic
│   │   ├── proto/             # Protobuf definitions
│   │   └── alembic/           # Database migrations
│   ├── upload/                # Upload Service
│   ├── processing/            # Processing Service
│   │   └── app/pipeline/      # Processing step implementations
│   ├── notification/          # Notification Service
│   └── billing/               # Billing & Usage Service
├── shared/                    # Shared library
│   ├── database.py            # Async SQLAlchemy setup
│   ├── events.py              # Event contracts
│   ├── messaging.py           # RabbitMQ helpers
│   ├── tracing.py             # OpenTelemetry setup
│   └── dependencies.py        # Common FastAPI deps
└── tests/                     # Cross-service tests
```

## Testing

```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run all tests
pytest -v

# Run tests for a specific service
pytest services/auth/tests/ -v
pytest services/upload/tests/ -v
```

## API Documentation

Each service auto-generates OpenAPI docs via FastAPI:

- Gateway: http://localhost:8000/docs
- Auth: http://localhost:8001/docs
- Upload: http://localhost:8002/docs
- Processing: http://localhost:8003/docs
- Notification: http://localhost:8004/docs
- Billing: http://localhost:8005/docs

## Design Decisions

**Why gRPC for auth?** The gateway validates every single request against the auth service. gRPC's binary protocol and persistent HTTP/2 connections make this significantly faster than REST for this high-frequency internal call.

**Why RabbitMQ over Kafka?** RabbitMQ is the right tool at this scale. The message patterns here are task queues and pub/sub with per-message acknowledgment — RabbitMQ handles this natively. Kafka is built for high-throughput log streaming which isn't needed here.

**Why database-per-service?** Each service owns its data and schema. No cross-service joins, no shared tables, no implicit coupling. Services communicate through events, not shared databases.

**Why monorepo?** Shared protobuf definitions, shared event contracts, and a single docker-compose make local development straightforward. In production each service would have its own CI pipeline and deployment.
