"""
apps/notifications/models.py
─────────────────────────────
In-app notification system.

Triggered automatically when:
- A task is assigned to you
- A task you own is reassigned
- A comment is added to your task
- A project you are on changes status

Interview talking point:
"I built a lightweight notification system using Django signals.
 When a task is assigned, the signal fires automatically — the view
 doesn't need to know notifications exist. That's clean separation."
"""

from django.conf import settings
from django.db import models


class Notification(models.Model):

    class Type(models.TextChoices):
        TASK_ASSIGNED   = "task_assigned",    "Task Assigned"
        TASK_REASSIGNED = "task_reassigned",  "Task Reassigned"
        TASK_COMMENTED  = "task_commented",   "New Comment on Task"
        TASK_COMPLETED  = "task_completed",   "Task Completed"
        PROJECT_UPDATED = "project_updated",  "Project Updated"

    recipient  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        db_index=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_notifications",
    )
    notif_type  = models.CharField(max_length=30, choices=Type.choices, db_index=True)
    title       = models.CharField(max_length=255)
    body        = models.TextField(blank=True, default="")
    is_read     = models.BooleanField(default=False, db_index=True)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    # Generic link — store entity type + id for frontend routing
    entity_type = models.CharField(max_length=50, blank=True, default="")
    entity_id   = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table            = "notifications"
        ordering            = ["-created_at"]
        verbose_name        = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self) -> str:
        return f"[{self.notif_type}] → {self.recipient.email}"
