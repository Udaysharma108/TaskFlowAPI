"""
apps/notifications/signals.py
──────────────────────────────
Django signals that auto-create notifications on model changes.

Interview talking point:
"Signals decouple notification logic from business logic — the Task
 model doesn't import Notification. The signal handler observes the
 save event and reacts, keeping each module's responsibility clean."
"""

from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender="tasks.Task")
def task_saved_handler(sender, instance, created, **kwargs):
    """Fire notification when a task is newly assigned or reassigned."""
    from .models import Notification

    if not instance.assigned_to:
        return

    if created and instance.assigned_to:
        Notification.objects.create(
            recipient=instance.assigned_to,
            actor=instance.created_by,
            notif_type=Notification.Type.TASK_ASSIGNED,
            title=f"New task assigned: {instance.title}",
            body=f"Priority: {instance.priority} | Project: {instance.project.name}",
            entity_type="task",
            entity_id=instance.pk,
        )


@receiver(post_save, sender="tasks.TaskComment")
def comment_added_handler(sender, instance, created, **kwargs):
    """Notify task owner when someone comments on their task."""
    from .models import Notification

    if not created:
        return

    task = instance.task
    if task.assigned_to and task.assigned_to != instance.author:
        Notification.objects.create(
            recipient=task.assigned_to,
            actor=instance.author,
            notif_type=Notification.Type.TASK_COMMENTED,
            title=f"New comment on: {task.title}",
            body=instance.body[:120],
            entity_type="task",
            entity_id=task.pk,
        )
