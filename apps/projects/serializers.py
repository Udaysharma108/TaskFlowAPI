from django.utils import timezone
from rest_framework import serializers
from .models import Project
from apps.accounts.serializers import UserListSerializer


class ProjectListSerializer(serializers.ModelSerializer):
    created_by = UserListSerializer(read_only=True)
    tasks_count = serializers.IntegerField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "name", "status", "start_date", "end_date",
            "created_by", "tasks_count", "is_overdue", "created_at",
        ]


class ProjectDetailSerializer(serializers.ModelSerializer):
    created_by = UserListSerializer(read_only=True)
    members = UserListSerializer(many=True, read_only=True)
    tasks_count = serializers.IntegerField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    tasks = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id", "name", "description", "status",
            "start_date", "end_date", "created_by", "members",
            "tasks_count", "is_overdue", "tasks",
            "created_at", "updated_at",
        ]

    def get_tasks(self, obj):
        from apps.tasks.serializers import TaskListSerializer
        tasks = obj.tasks.select_related("assigned_to", "created_by").order_by("-created_at")[:10]
        return TaskListSerializer(tasks, many=True, context=self.context).data


class ProjectWriteSerializer(serializers.ModelSerializer):
    member_ids = serializers.PrimaryKeyRelatedField(
        source="members",
        many=True,
        queryset=__import__("django.contrib.auth", fromlist=["get_user_model"]).get_user_model().objects.filter(is_active=True),
        required=False,
    )

    class Meta:
        model = Project
        fields = [
            "name", "description", "status",
            "start_date", "end_date", "member_ids",
        ]

    def validate(self, attrs):
        start = attrs.get("start_date") or (self.instance.start_date if self.instance else None)
        end = attrs.get("end_date") or (self.instance.end_date if self.instance else None)
        if start and end and end < start:
            raise serializers.ValidationError(
                {"end_date": "End date must be on or after the start date."}
            )
        return attrs

    def create(self, validated_data):
        members = validated_data.pop("members", [])
        project = Project.objects.create(**validated_data)
        if members:
            project.members.set(members)
        return project

    def update(self, instance, validated_data):
        members = validated_data.pop("members", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if members is not None:
            instance.members.set(members)
        return instance
