from rest_framework import serializers
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, default="System")

    class Meta:
        model  = Notification
        fields = [
            "id", "notif_type", "title", "body",
            "is_read", "actor_name", "entity_type", "entity_id", "created_at",
        ]
        read_only_fields = ["id", "notif_type", "title", "body", "actor_name", "entity_type", "entity_id", "created_at"]
