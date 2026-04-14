"""
apps/tasks/models.py
─────────────────────
Task, TaskComment, TaskAttachment — the core business entities.

Design decisions:
- Status/Priority as inner TextChoices (Django 3.0+ best practice)
- Composite DB indexes on (status, priority) and (project, assigned_to)
- is_overdue as a model property — serializable without extra queries
- mark_complete() encapsulates the "completion" transition atomically
- TaskComment enables threaded discussion per task
- TaskAttachment stores file metadata for evidence / deliverable uploads

Interview talking point:
"I separated read serializers from write serializers — TaskListSerializer
 is lightweight for lists, TaskDetailSerializer nests full objects for
 retrieve, and TaskWriteSerializer handles validation on writes. This
 keeps each serializer's surface area minimal and testable."
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Task(models.Model):

    class Status(models.TextChoices):
        PENDING     = "pending",     "Pending"
        IN_PROGRESS = "in_progress", "In Progress"
        IN_REVIEW   = "in_review",   "In Review"
        COMPLETED   = "completed",   "Completed"
        CANCELLED   = "cancelled",   "Cancelled"

    class Priority(models.TextChoices):
        LOW      = "low",      "Low"
        MEDIUM   = "medium",   "Medium"
        HIGH     = "high",     "High"
        CRITICAL = "critical", "Critical"

    # ── Core fields ───────────────────────────────────────────────
    title       = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    priority    = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM, db_index=True)
    deadline    = models.DateTimeField(null=True, blank=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    estimated_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True,
        help_text="Estimated effort in hours.")
    actual_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True,
        help_text="Actual hours logged on completion.")

    # ── Relations ─────────────────────────────────────────────────
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="tasks", db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="assigned_tasks", db_index=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="created_tasks"
    )

    # ── Timestamps ────────────────────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = "Task"
        verbose_name_plural = "Tasks"
        ordering            = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "priority"],       name="task_status_priority_idx"),
            models.Index(fields=["project", "assigned_to"],   name="task_project_assignee_idx"),
            models.Index(fields=["assigned_to", "status"],    name="task_assignee_status_idx"),
            models.Index(fields=["deadline"],                  name="task_deadline_idx"),
        ]

    def __str__(self) -> str:
        return f"[{self.priority.upper()}] {self.title} ({self.status})"

    @property
    def is_overdue(self) -> bool:
        if self.deadline and self.status not in (self.Status.COMPLETED, self.Status.CANCELLED):
            return self.deadline < timezone.now()
        return False

    def mark_complete(self, actual_hours=None):
        """Atomically transitions task to COMPLETED and records timestamp."""
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        if actual_hours is not None:
            self.actual_hours = actual_hours
        self.save(update_fields=["status", "completed_at", "actual_hours", "updated_at"])


class TaskComment(models.Model):
    """Threaded discussion thread on a task. Any project member can comment."""

    task    = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="task_comments")
    body    = models.TextField()
    edited  = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Task Comment"

    def __str__(self) -> str:
        return f"Comment by {self.author.full_name} on #{self.task_id}"


class TaskAttachment(models.Model):
    """
    File attachment on a task — stores metadata + upload path.
    Use for screenshots, design files, deliverables.
    """

    task        = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="uploads")
    file        = models.FileField(upload_to="task_attachments/%Y/%m/")
    filename    = models.CharField(max_length=255)
    file_size   = models.PositiveIntegerField(help_text="Size in bytes")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Task Attachment"

    def __str__(self) -> str:
        return f"{self.filename} on Task #{self.task_id}"
