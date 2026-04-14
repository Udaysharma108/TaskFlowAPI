from django.contrib import admin
from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display  = ["timestamp", "user", "method", "path", "status_code"]
    list_filter   = ["method", "status_code"]
    search_fields = ["user__email", "path"]
    ordering      = ["-timestamp"]
    readonly_fields = ["user", "method", "path", "status_code", "body_summary", "timestamp"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
