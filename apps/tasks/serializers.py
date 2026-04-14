"""
apps/tasks/serializers.py
──────────────────────────
Three-tier serializer design:
  TaskListSerializer    — lightweight, for list views (no N+1)
  TaskDetailSerializer  — full nested objects, for retrieve
  TaskWriteSerializer   — validates writes, used by create/update
  TaskStatusUpdateSerializer — minimal, for employee status updates
  TaskAssignSerializer  — dedicated reassign, validates project membership
  TaskCommentSerializer — comment CRUD
  TaskAttachmentSerializer — file upload metadata

Interview talking point:
"The assignee validation in TaskWriteSerializer ensures you cannot
 assign a task to someone outside the project's member list. This
 prevents a class of data-integrity bugs that no DB constraint catches."
"""

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer
from .models import Task, TaskComment, TaskAttachment

User = get_user_model()


class TaskAttachmentSerializer(serializers.ModelSerializer):
    uploaded_by = UserListSerializer(read_only=True)

    class Meta:
        model  = TaskAttachment
        fields = ["id", "filename", "file_size", "uploaded_by", "uploaded_at"]
        read_only_fields = ["id", "uploaded_by", "uploaded_at"]


class TaskCommentSerializer(serializers.ModelSerializer):
    author   = UserListSerializer(read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model  = TaskComment
        fields = ["id", "author", "body", "edited", "can_edit", "created_at", "updated_at"]
        read_only_fields = ["id", "author", "edited", "created_at", "updated_at"]

    def get_can_edit(self, obj) -> bool:
        request = self.context.get("request")
        if not request:
            return False
        return obj.author == request.user or request.user.is_manager


class TaskListSerializer(serializers.ModelSerializer):
    """Compact — safe for list views without N+1 risk."""

    assigned_to  = UserListSerializer(read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    is_overdue   = serializers.BooleanField(read_only=True)
    comment_count = serializers.IntegerField(source="comments.count", read_only=True)

    class Meta:
        model  = Task
        fields = [
            "id", "title", "status", "priority", "deadline", "is_overdue",
            "project", "project_name", "assigned_to", "comment_count", "created_at",
        ]


class TaskDetailSerializer(serializers.ModelSerializer):
    """Full nested representation for single-task retrieve."""

    assigned_to  = UserListSerializer(read_only=True)
    created_by   = UserListSerializer(read_only=True)
    is_overdue   = serializers.BooleanField(read_only=True)
    comments     = TaskCommentSerializer(many=True, read_only=True)
    attachments  = TaskAttachmentSerializer(many=True, read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model  = Task
        fields = [
            "id", "title", "description", "status", "priority",
            "deadline", "completed_at", "is_overdue",
            "estimated_hours", "actual_hours",
            "project", "project_name",
            "assigned_to", "created_by",
            "comments", "attachments",
            "created_at", "updated_at",
        ]


class TaskWriteSerializer(serializers.ModelSerializer):
    """Validates and creates/updates tasks. Business rules enforced here."""

    assigned_to_id = serializers.PrimaryKeyRelatedField(
        source="assigned_to",
        queryset=User.objects.filter(is_active=True),
        required=False,
        allow_null=True,
        help_text="ID of the active user to assign. Must be a project member.",
    )

    class Meta:
        model  = Task
        fields = [
            "title", "description", "status", "priority",
            "deadline", "project", "assigned_to_id",
            "estimated_hours",
        ]

    def validate_deadline(self, value):
        """Deadline must be future on creation; allow edits to existing past deadlines."""
        if value and self.instance is None and value <= timezone.now():
            raise serializers.ValidationError("Deadline must be a future date and time.")
        return value

    def validate_status(self, value):
        """Block re-opening cancelled tasks."""
        if self.instance and self.instance.status == Task.Status.CANCELLED and value != Task.Status.CANCELLED:
            raise serializers.ValidationError(
                "Cancelled tasks cannot be re-opened. Create a new task instead."
            )
        return value

    def validate(self, attrs):
        project  = attrs.get("project") or (self.instance.project if self.instance else None)
        assignee = attrs.get("assigned_to")
        if assignee and project and not assignee.is_manager:
            if not project.members.filter(pk=assignee.pk).exists():
                raise serializers.ValidationError(
                    {"assigned_to_id": (
                        f"'{assignee.full_name}' is not a member of '{project.name}'. "
                        "Add them to the project first."
                    )}
                )
        return attrs


class TaskStatusUpdateSerializer(serializers.Serializer):
    """Employees update only status. Cannot change assignee, priority, etc."""

    status       = serializers.ChoiceField(choices=Task.Status.choices)
    actual_hours = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, allow_null=True)

    def validate_status(self, value):
        if self.instance and self.instance.status == Task.Status.CANCELLED:
            raise serializers.ValidationError("Cancelled tasks cannot be re-opened.")
        return value

    def update(self, instance, validated_data):
        new_status = validated_data["status"]
        if new_status == Task.Status.COMPLETED:
            instance.mark_complete(actual_hours=validated_data.get("actual_hours"))
        else:
            instance.status = new_status
            instance.completed_at = None
            instance.save(update_fields=["status", "completed_at", "updated_at"])
        return instance


class TaskAssignSerializer(serializers.Serializer):
    """Dedicated reassign. Validates project membership before allowing."""

    assigned_to_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True),
        allow_null=True,
        help_text="User ID to reassign, or null to unassign.",
    )

    def update(self, instance, validated_data):
        new_assignee = validated_data["assigned_to_id"]
        if new_assignee and not new_assignee.is_manager:
            if not instance.project.members.filter(pk=new_assignee.pk).exists():
                raise serializers.ValidationError(
                    {"assigned_to_id": f"'{new_assignee.full_name}' is not a member of '{instance.project.name}'."}
                )
        instance.assigned_to = new_assignee
        instance.save(update_fields=["assigned_to", "updated_at"])
        return instance
