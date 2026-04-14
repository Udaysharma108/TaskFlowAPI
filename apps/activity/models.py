"""
apps/activity/models.py
────────────────────────
ActivityLog — immutable audit trail of every write action.

Interview talking point:
"Every POST/PATCH/DELETE is automatically recorded with user,
 endpoint, method, and status. This gives compliance teams a
 full audit trail without touching business logic."
"""

from django.conf import settings
from django.db import models


class ActivityLog(models.Model):
    """Immutable audit record. Never update — only create and read."""

    user        = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="activity_logs",
    )
    method       = models.CharField(max_length=10)
    path         = models.CharField(max_length=500)
    status_code  = models.PositiveSmallIntegerField()
    body_summary = models.TextField(blank=True, default="")
    timestamp    = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table            = "activity_logs"
        ordering            = ["-timestamp"]
        verbose_name        = "Activity Log"
        verbose_name_plural = "Activity Logs"

    def __str__(self) -> str:
        user = self.user.email if self.user else "anonymous"
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {user} {self.method} {self.path} → {self.status_code}"
