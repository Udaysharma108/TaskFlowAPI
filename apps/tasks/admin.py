from django.contrib import admin
from .models import Task, TaskComment, TaskAttachment


class TaskCommentInline(admin.TabularInline):
    model  = TaskComment
    extra  = 0
    fields = ["author", "body", "created_at"]
    readonly_fields = ["created_at"]


class TaskAttachmentInline(admin.TabularInline):
    model  = TaskAttachment
    extra  = 0
    fields = ["filename", "file_size", "uploaded_by", "uploaded_at"]
    readonly_fields = ["uploaded_at"]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display   = ["title", "status", "priority", "project", "assigned_to", "deadline", "is_overdue", "created_at"]
    list_filter    = ["status", "priority", "project"]
    search_fields  = ["title", "assigned_to__email", "project__name"]
    ordering       = ["-priority", "deadline"]
    raw_id_fields  = ["assigned_to", "project", "created_by"]
    inlines        = [TaskCommentInline, TaskAttachmentInline]
    readonly_fields = ["created_at", "updated_at", "completed_at"]

    @admin.display(boolean=True, description="Overdue")
    def is_overdue(self, obj):
        return obj.is_overdue


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display  = ["task", "author", "edited", "created_at"]
    search_fields = ["body", "author__email"]
    ordering      = ["-created_at"]
