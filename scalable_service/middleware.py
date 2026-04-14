"""
scalable_service/middleware.py
───────────────────────────────
RequestActivityMiddleware — two responsibilities in one pass:

  1. REQUEST ID: generates a UUID per request, attaches it to the
     thread-local log context so every log line from that request
     carries the same ID. This enables distributed tracing — you can
     grep logs by request_id to reconstruct the full request lifecycle.

  2. AUDIT LOG: every authenticated write (POST/PUT/PATCH/DELETE) that
     succeeds is recorded in ActivityLog with user, method, path, status.

Interview talking point:
"I added a middleware that assigns a unique request_id to every request
 and injects it into the logging context. In production, this lets you
 filter all log lines for a single failing request across the entire
 application — a standard practice for debugging distributed systems.
 The same middleware also writes to an immutable audit log so compliance
 teams have a full trail of who changed what."
"""

import json
import uuid
import logging

logger = logging.getLogger(__name__)

SKIP_PATHS   = {"/admin/", "/api/schema/", "/api/docs/", "/api/redoc/", "/static/", "/media/", "/api/health/"}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class RequestActivityMiddleware:
    """Attaches request_id to logs + records authenticated writes to ActivityLog."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # ── 1. Assign request_id ─────────────────────────────────
        request_id = str(uuid.uuid4())
        request.request_id = request_id

        # Inject into logging so every logger.info/error in this
        # request automatically includes request_id in the JSON output
        old_factory = logging.getLogRecordFactory()

        def record_factory(*args, **kwargs):
            record = old_factory(*args, **kwargs)
            record.request_id = request_id
            return record

        logging.setLogRecordFactory(record_factory)

        # ── 2. Process the request ────────────────────────────────
        response = self.get_response(request)

        # ── 3. Restore log factory ────────────────────────────────
        logging.setLogRecordFactory(old_factory)

        # ── 4. Add request_id to response header (useful for debugging) ──
        response["X-Request-ID"] = request_id

        # ── 5. Audit log for authenticated writes ─────────────────
        if (
            request.method in WRITE_METHODS
            and hasattr(request, "user")
            and request.user.is_authenticated
            and not any(request.path.startswith(p) for p in SKIP_PATHS)
            and 200 <= response.status_code < 300
        ):
            try:
                self._write_audit_log(request, response, request_id)
            except Exception:
                logger.exception("ActivityMiddleware: audit log failed silently")

        return response

    def _write_audit_log(self, request, response, request_id):
        from apps.activity.models import ActivityLog

        body_summary = ""
        if hasattr(request, "data"):
            try:
                body_summary = json.dumps(request.data)[:200]
            except Exception:
                pass

        ActivityLog.objects.create(
            user=request.user,
            method=request.method,
            path=request.path[:500],
            status_code=response.status_code,
            body_summary=body_summary,
        )

        logger.info(
            "audit write",
            extra={
                "user":        request.user.email,
                "method":      request.method,
                "path":        request.path,
                "status_code": response.status_code,
                "request_id":  request_id,
            },
        )
