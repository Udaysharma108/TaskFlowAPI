from rest_framework import serializers
from .models import ActivityLog


class ActivityLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default="system")
    user_name  = serializers.CharField(source="user.full_name", read_only=True, default="System")

    class Meta:
        model  = ActivityLog
        fields = ["id", "user_email", "user_name", "method", "path", "status_code", "timestamp"]
