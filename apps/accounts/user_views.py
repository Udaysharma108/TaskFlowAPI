from django.contrib.auth import get_user_model
from django.db.models import Count
from rest_framework import generics, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from drf_spectacular.utils import extend_schema, extend_schema_view

from .permissions import IsAdminRole, IsManagerOrAbove, IsSelfOrAdmin
from .serializers import UserListSerializer, UserProfileSerializer, UserRoleUpdateSerializer

User = get_user_model()


@extend_schema_view(
    list=extend_schema(tags=["Users"], summary="List all users (Admin only)"),
    retrieve=extend_schema(tags=["Users"], summary="Retrieve a user"),
    partial_update=extend_schema(tags=["Users"], summary="Update user role or status (Admin)"),
    destroy=extend_schema(tags=["Users"], summary="Deactivate a user (Admin)"),
)
class UserViewSet(ModelViewSet):
    """
    Admin-managed user roster.

    - list / retrieve : Admin & Manager
    - partial_update  : Admin only (role / is_active)
    - destroy         : Admin only (soft-deactivates, does not delete)
    """

    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = (
            User.objects.annotate(tasks_assigned_count=Count("assigned_tasks"))
            .select_related()
            .order_by("first_name", "last_name")
        )
        # Managers see only their own department if set
        if self.request.user.is_manager and not self.request.user.is_admin:
            dept = self.request.user.department
            if dept:
                qs = qs.filter(department=dept)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return UserListSerializer
        if self.action == "partial_update":
            return UserRoleUpdateSerializer
        return UserProfileSerializer

    def get_permissions(self):
        if self.action in ("partial_update", "destroy"):
            return [IsAdminRole()]
        return [IsManagerOrAbove()]

    def destroy(self, request, *args, **kwargs):
        """Soft-delete: deactivate instead of hard-delete."""
        user = self.get_object()
        if user == request.user:
            return Response(
                {"success": False, "error": {"message": "You cannot deactivate your own account."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(
            {"success": True, "message": f"User {user.email} has been deactivated."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(tags=["Users"], summary="Get tasks assigned to this user")
    @action(detail=True, methods=["get"], url_path="tasks")
    def user_tasks(self, request, pk=None):
        from apps.tasks.serializers import TaskListSerializer

        user = self.get_object()
        tasks = user.assigned_tasks.select_related("project", "created_by").order_by("-created_at")
        serializer = TaskListSerializer(tasks, many=True, context={"request": request})
        return Response({"count": tasks.count(), "results": serializer.data})
