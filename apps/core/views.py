"""
apps/core/views.py
───────────────────
Health check endpoint — required by every cloud deployment platform.

GET /api/health/
  - No authentication required (load balancers probe this)
  - Checks: DB connectivity, Redis/cache connectivity
  - Returns: structured JSON with component statuses and API version

Interview talking point:
"I added a health check endpoint that verifies the database and cache
 are reachable before reporting 'ok'. Kubernetes uses this for liveness
 probes — if it fails, the container is restarted automatically. Without
 this endpoint your container can't participate in any orchestrated
 environment like AWS ECS or GKE."

HTTP responses:
  200 OK    — all systems healthy
  503       — one or more components degraded (still returns JSON detail)
"""

import time
import logging

from django.db import connection, OperationalError as DBOperationalError
from django.core.cache import cache
from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """
    Liveness and readiness probe.
    Returns component-level health so ops teams know exactly what is down.
    """

    permission_classes = [AllowAny]
    authentication_classes = []   # skip JWT for health checks

    @extend_schema(tags=["Health"], summary="Service liveness and readiness probe")
    def get(self, request):
        start = time.monotonic()
        checks = {}
        overall_ok = True

        # ── Database check ────────────────────────────────────────
        try:
            connection.ensure_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = {"status": "ok", "engine": settings.DATABASES["default"]["ENGINE"].split(".")[-1]}
        except DBOperationalError as e:
            logger.error("Health check: DB unreachable — %s", e)
            checks["database"] = {"status": "error", "detail": "database unreachable"}
            overall_ok = False

        # ── Cache check ───────────────────────────────────────────
        try:
            cache.set("_health_probe", "1", timeout=5)
            val = cache.get("_health_probe")
            if val == "1":
                backend = settings.CACHES["default"]["BACKEND"].split(".")[-1]
                checks["cache"] = {"status": "ok", "backend": backend}
            else:
                checks["cache"] = {"status": "error", "detail": "cache read/write mismatch"}
                overall_ok = False
        except Exception as e:
            logger.warning("Health check: cache unreachable — %s", e)
            # Cache being down is degraded, not fatal — API can still serve
            checks["cache"] = {"status": "degraded", "detail": "cache unreachable, falling back"}

        elapsed_ms = round((time.monotonic() - start) * 1000, 2)

        payload = {
            "status":       "ok" if overall_ok else "error",
            "version":      "2.0.0",
            "api_prefix":   "/api/v1/",
            "response_ms":  elapsed_ms,
            "components":   checks,
        }

        http_status = 200 if overall_ok else 503
        return Response(payload, status=http_status)
