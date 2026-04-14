from django.contrib import admin
from .models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["name", "status", "created_by", "start_date", "end_date", "tasks_count", "created_at"]
    list_filter = ["status"]
    search_fields = ["name", "description"]
    filter_horizontal = ["members"]
    readonly_fields = ["created_at", "updated_at"]

    def tasks_count(self, obj):
        return obj.tasks.count()
    tasks_count.short_description = "Tasks"
