# Scalable Service API — v2.0
### Role-Based Team & Task Management System

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://python.org)
[![Django](https://img.shields.io/badge/Django-4.2-green)](https://djangoproject.com)
[![DRF](https://img.shields.io/badge/DRF-3.15-red)](https://django-rest-framework.org)
[![JWT](https://img.shields.io/badge/Auth-JWT-orange)]()
[![Redis](https://img.shields.io/badge/Cache-Redis-red)]()
[![Docker](https://img.shields.io/badge/Docker-ready-blue)]()
[![CI](https://img.shields.io/badge/CI-GitHub_Actions-black)]()
[![Tests](https://img.shields.io/badge/Tests-55%2B-brightgreen)]()
[![License](https://img.shields.io/badge/License-MIT-lightgrey)]()

A **production-grade RESTful API** demonstrating enterprise backend engineering across the full lifecycle — code, tests, containerisation, CI/CD, caching, and observability.

---

## Quickstart — Local (60 seconds)

```bash
git clone https://github.com/yourname/scalable-service.git
cd scalable-service

python -m venv venv && source venv/bin/activate
make setup          # install deps + run migrations
make seed           # load demo data (9 users, 3 projects, 20 tasks)
make run            # start server at :8000
```

Open **http://localhost:8000/api/docs/** → Authorize → demo.

---

## Quickstart — Docker (full stack)

```bash
cp .env.example .env
docker compose up --build          # web + postgres + redis
docker compose exec web python manage.py seed_demo_data
```

All three services start with health checks. The web container waits for PostgreSQL and Redis to be healthy before starting.

---

## Architecture

```
Client → nginx (prod) → gunicorn → Django
                              │
                    ┌─────────┼──────────┐
                    │         │          │
                PostgreSQL  Redis    ActivityLog
                (primary DB) (cache)  (audit trail)

Request lifecycle:
  → JWT Middleware        (authenticate)
  → RequestActivityMiddleware (attach request_id, audit writes)
  → Permission Class      (RBAC check)
  → ViewSet               (business logic)
  → Serializer            (validate + transform)
  → ORM                   (database query)
  → Cache (Redis)         (stats endpoints)
  → Signal                (notifications on task assignment)
```

### App structure

```
apps/
├── core/           Health check endpoint (/api/health/)
├── accounts/       Custom User, JWT auth, 5 permission classes
├── projects/       Project CRUD, member M2M, role-scoped querysets
├── tasks/          Task + Comment + Attachment, 10 custom actions
├── notifications/  Signal-driven notification feed
└── activity/       Immutable audit log via middleware

scalable_service/
├── settings.py     Redis cache config, JSON logging, JWT, throttling
├── exceptions.py   Custom handler — consistent JSON error envelopes
├── pagination.py   Custom class — adds total_pages to every response
├── middleware.py   request_id injection + audit logging
└── urls.py         /api/v1/ versioned routing + /api/health/

tests/
├── conftest.py     Global fixtures + env setup
├── test_api.py     55+ pytest tests
└── load/
    └── locustfile.py  Locust load test (Manager + Employee flows)

.github/
└── workflows/
    └── ci.yml      3-stage CI: lint → test → docker build
```

---

## API Reference — All endpoints at `/api/v1/`

### Health (no auth required)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health/` | DB + cache liveness probe |

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register/` | Create account |
| POST | `/api/v1/auth/login/` | JWT tokens + user info |
| POST | `/api/v1/auth/logout/` | Blacklist refresh token |
| POST | `/api/v1/auth/token/refresh/` | Rotate access token |
| GET/PATCH | `/api/v1/auth/me/` | Own profile |
| POST | `/api/v1/auth/change-password/` | Authenticated password change |

### Users
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| GET | `/api/v1/users/` | Manager+ | List with task count annotation |
| GET | `/api/v1/users/{id}/` | Manager+ | Profile detail |
| PATCH | `/api/v1/users/{id}/` | Admin | Role / status update |
| DELETE | `/api/v1/users/{id}/` | Admin | Soft-deactivate |
| GET | `/api/v1/users/{id}/tasks/` | Manager+ | User's assigned tasks |

### Projects
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| GET | `/api/v1/projects/` | Auth (scoped) | List (Employees: members only) |
| POST | `/api/v1/projects/` | Manager+ | Create |
| GET | `/api/v1/projects/{id}/` | Member+ | Detail with tasks preview |
| PATCH | `/api/v1/projects/{id}/` | Manager+ | Partial update |
| DELETE | `/api/v1/projects/{id}/` | Admin | Delete (guards orphan tasks) |
| POST | `/api/v1/projects/{id}/members/add/` | Manager+ | Add member |
| POST | `/api/v1/projects/{id}/members/remove/` | Manager+ | Remove member |

### Tasks
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| GET | `/api/v1/tasks/` | Auth (scoped) | List with filters |
| POST | `/api/v1/tasks/` | Manager+ | Create |
| GET | `/api/v1/tasks/mine/` | Auth | Own tasks shortcut |
| GET | `/api/v1/tasks/stats/` | Manager+ | Dashboard (**Redis-cached**) |
| GET | `/api/v1/tasks/{id}/` | Owner+ | Detail + comments + attachments |
| PATCH | `/api/v1/tasks/{id}/` | Manager+ | Update |
| DELETE | `/api/v1/tasks/{id}/` | Manager+ | Delete |
| PATCH | `/api/v1/tasks/{id}/status/` | Owner/Manager | Status update + log hours |
| PATCH | `/api/v1/tasks/{id}/assign/` | Manager+ | Reassign |
| GET/POST | `/api/v1/tasks/{id}/comments/` | Auth | List / add |
| PATCH/DELETE | `/api/v1/tasks/{id}/comments/{id}/` | Author/Manager | Edit / delete |
| GET/POST | `/api/v1/tasks/{id}/attachments/` | Auth | List / upload |

### Notifications
| Endpoint | Description |
|----------|-------------|
| GET `/api/v1/notifications/` | Own feed (`?is_read=false`) |
| GET `/api/v1/notifications/unread-count/` | Badge count |
| POST `/api/v1/notifications/mark-read/` | Mark by IDs or all |

### Activity (Audit Log)
| Endpoint | Access | Description |
|----------|--------|-------------|
| GET `/api/v1/activity/` | Admin | Full trail (`?method= ?path= ?user=`) |
| GET `/api/v1/activity/mine/` | Auth | Own activity |

---

## Task Filtering

```bash
GET /api/v1/tasks/?status=in_progress&priority=critical
GET /api/v1/tasks/?assignee=3&project=1
GET /api/v1/tasks/?is_overdue=true
GET /api/v1/tasks/?unassigned=true
GET /api/v1/tasks/?deadline_before=2026-12-31T00:00:00Z
GET /api/v1/tasks/?search=authentication&ordering=-created_at
GET /api/v1/tasks/stats/?project=1         # cached in Redis
```

---

## Redis Caching

The stats endpoint runs expensive ORM aggregations (COUNT, AVG across all tasks). Without caching this would hit the database on every dashboard refresh.

```python
# In tasks/views.py — cache key is project-scoped
cache_key = f"task_stats:project={project_id or 'all'}"
cached = cache.get(cache_key)
if cached:
    return Response({**cached, "cached": True})
# ... compute from DB ...
cache.set(cache_key, result, timeout=60)   # 60-second TTL
```

The response includes `"cached": true/false` so you can observe cache hits live in Postman.

**Graceful degradation:** if Redis is unavailable, `IGNORE_EXCEPTIONS=True` in the cache config means the view falls through to a live DB query — the API never returns 500 due to a cache failure.

---

## CI/CD Pipeline

Three stages run on every push and pull request:

```
Push to GitHub
     │
     ├── [1] Lint ──── black --check ── isort --check ── flake8
     │                   └── fails fast, no wasted compute
     │
     ├── [2] Test ──── pytest 55+ tests ── coverage ≥70%
     │                   └── SQLite in CI (no external DB needed)
     │
     └── [3] Docker ── build image ── verify /api/health/ responds
                         └── uses GitHub Actions layer cache (faster builds)
```

---

## Docker

```bash
# Development (hot reload via volume mount)
docker compose up --build

# Seed demo data
docker compose exec web python manage.py seed_demo_data

# Run tests inside container
docker compose exec web pytest tests/ -v

# Load test (requires local server running)
make load-test          # headless, 50 users, 60s
make load-test-ui       # open http://localhost:8089 to configure
```

---

## Load Testing

```bash
# Headless (CI-friendly)
locust -f tests/load/locustfile.py --host=http://localhost:8000 \
       --headless -u 50 -r 10 --run-time 60s

# With web UI
locust -f tests/load/locustfile.py --host=http://localhost:8000
# Open http://localhost:8089
```

Simulates realistic traffic from two user roles:
- **ManagerUser** — stats dashboard, filtered task lists, project views
- **EmployeeUser** — own tasks, status updates, notification feed

---

## Testing

```bash
make test                                    # all 55+ tests
make coverage                                # with HTML report
pytest tests/test_api.py::TestRBAC -v       # specific class
pytest tests/test_api.py::TestStatistics -v  # cache tests
pytest tests/test_api.py::TestHealthCheck -v # health probe
```

---

## Demo Credentials (after `make seed`)

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@company.com | Admin@1234 |
| Manager | priya@company.com | Manager@1234 |
| Manager | arjun@company.com | Manager@1234 |
| Employee | ananya@company.com | Employee@1234 |
| Employee | dev@company.com | Employee@1234 |

---

## Interview Demo Script (30 seconds)

```
1. GET  /api/health/                            → components: db ok, cache ok
2. POST /api/v1/auth/login/ (manager)           → copy access token
3. GET  /api/v1/tasks/stats/                    → cached:false (first call)
4. GET  /api/v1/tasks/stats/                    → cached:true  (Redis hit!)
5. GET  /api/v1/tasks/?status=pending&priority=critical
6. POST /api/v1/tasks/                          → 201 Created
7. PATCH /api/v1/tasks/{id}/assign/             → reassign to employee
8. Switch to employee token
9. GET  /api/v1/tasks/                          → only sees own tasks (RBAC)
10. GET /api/v1/notifications/                  → sees Task Assigned notification
11. GET /api/v1/users/                          → 403 Forbidden
```

Step 4 (cached:true) is the live Redis demo — showing a 300ms → <5ms improvement.

---

## Design Decisions

**API versioning (`/api/v1/`)** — prefix on day one means future `/api/v2/` doesn't break existing consumers.

**Multi-stage Docker** — builder stage compiles deps, runtime stage has no gcc/pip. Smaller, more secure final image.

**Redis with graceful degradation** — `IGNORE_EXCEPTIONS=True` means if Redis goes down, the API falls through to DB queries and keeps serving. It never returns 500 due to cache failure.

**request_id per request** — middleware generates a UUID, injects it into the Python logging context. Every log line from that request carries the same ID — essential for debugging in production.

**Signal-driven notifications** — `TaskViewSet` doesn't import `Notification`. The signal observer reacts to `post_save` independently. Adding a new notification type requires zero changes to existing business logic.

**`/api/health/` with no auth** — load balancers and Kubernetes probes cannot send credentials. Health check is intentionally public, checks DB + cache, returns 503 on failure so the orchestrator knows to restart the container.

---

## Interview Summary

> "I built this to demonstrate the full backend engineering lifecycle, not just API code. The Django API itself covers JWT auth with token blacklisting, custom ViewSet-based RBAC, serializer-level validation, signal-driven notifications, and an audit middleware — but I also containerised it with a multi-stage Dockerfile, added a three-stage GitHub Actions CI pipeline that enforces code quality on every push, integrated Redis caching with graceful fallback on the expensive stats endpoint, and implemented a health check endpoint that Kubernetes can probe. The Postman collection has 40+ requests with automated test assertions. I can demo any of this live right now."

---

*MIT License — built for learning, structured for production.*
