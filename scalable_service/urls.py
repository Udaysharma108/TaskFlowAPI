"""
scalable_service/urls.py
─────────────────────────
Root URL configuration — all API routes versioned under /api/v1/.

API versioning rationale:
  Prefixing with /api/v1/ means we can introduce /api/v2/ in future
  without breaking existing consumers. This is industry-standard
  practice for any API that serves external clients.

  Interview talking point:
  "I versioned the API from day one so breaking changes in v2 never
   affect clients still on v1 — they continue to work until migrated."

Endpoints:
  /api/v1/auth/          — JWT auth
  /api/v1/users/         — User management
  /api/v1/projects/      — Projects
  /api/v1/tasks/         — Tasks + comments + stats
  /api/v1/notifications/ — Notification feed
  /api/v1/activity/      — Audit log
  /api/health/           — Health check (no version — load balancers need stable URL)
  /api/docs/             — Swagger UI
  /api/redoc/            — ReDoc
  /api/schema/           — Raw OpenAPI JSON
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

from apps.core.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),

    # ── Health — no version prefix (load balancers probe this) ────
    path("api/health/", HealthCheckView.as_view(), name="health-check"),

    # ── API v1 ────────────────────────────────────────────────────
    path("api/v1/auth/",          include("apps.accounts.urls")),
    path("api/v1/users/",         include("apps.accounts.user_urls")),
    path("api/v1/projects/",      include("apps.projects.urls")),
    path("api/v1/tasks/",         include("apps.tasks.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/activity/",      include("apps.activity.urls")),

    # ── OpenAPI / Docs ────────────────────────────────────────────
    path("api/schema/", SpectacularAPIView.as_view(),                      name="schema"),
    path("api/docs/",   SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/",  SpectacularRedocView.as_view(url_name="schema"),   name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
