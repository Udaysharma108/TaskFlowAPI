from django.db.models import Count
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from apps.accounts.permissions import IsManagerOrAbove, IsAdminRole
from .filters import ProjectFilter
from .models import Project
from .serializers import ProjectListSerializer, ProjectDetailSerializer, ProjectWriteSerializer


@extend_schema_view(
    list=extend_schema(tags=["Projects"], summary="List all projects"),
    retrieve=extend_schema(tags=["Projects"], summary="Retrieve project detail"),
    create=extend_schema(tags=["Projects"], summary="Create a project (Manager+)"),
    partial_update=extend_schema(tags=["Projects"], summary="Update a project (Manager+)"),
    destroy=extend_schema(tags=["Projects"], summary="Delete a project (Admin)"),
)
class ProjectViewSet(viewsets.ModelViewSet):
    """
    Permissions:
    - list / retrieve : Any authenticated user
    - create / update : Manager or Admin
    - destroy         : Admin only
    """

    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_class = ProjectFilter
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at", "end_date"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = Project.objects.annotate(tasks_count=Count("tasks")).select_related("created_by")
        user = self.request.user
        # Employees only see projects they are members of
        if user.is_employee:
            qs = qs.filter(members=user)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "partial_update", "update"):
            return ProjectWriteSerializer
        if self.action == "retrieve":
            return ProjectDetailSerializer
        return ProjectListSerializer

    def get_permissions(self):
        if self.action == "destroy":
            return [IsAdminRole()]
        if self.action in ("create", "partial_update", "update"):
            return [IsManagerOrAbove()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        project = self.get_object()
        task_count = project.tasks.count()
        if task_count > 0:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": (
                            f"Cannot delete project '{project.name}' — it has {task_count} task(s). "
                            "Reassign or delete all tasks first."
                        )
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        project.delete()
        return Response(
            {"success": True, "message": f"Project '{project.name}' deleted."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(tags=["Projects"], summary="Add a member to this project")
    @action(detail=True, methods=["post"], url_path="members/add", permission_classes=[IsManagerOrAbove])
    def add_member(self, request, pk=None):
        project = self.get_object()
        user_id = request.data.get("user_id")
        if not user_id:
            return Response(
                {"success": False, "error": {"message": "user_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from django.contrib.auth import get_user_model
        User = get_user_model()
        try:
            user = User.objects.get(pk=user_id, is_active=True)
        except User.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "User not found or inactive."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        project.members.add(user)
        return Response(
            {"success": True, "message": f"{user.full_name} added to {project.name}."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(tags=["Projects"], summary="Remove a member from this project")
    @action(detail=True, methods=["post"], url_path="members/remove", permission_classes=[IsManagerOrAbove])
    def remove_member(self, request, pk=None):
        project = self.get_object()
        user_id = request.data.get("user_id")
        if not user_id:
            return Response(
                {"success": False, "error": {"message": "user_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from django.contrib.auth import get_user_model
        User = get_user_model()
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "User not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        project.members.remove(user)
        return Response(
            {"success": True, "message": f"{user.full_name} removed from {project.name}."},
            status=status.HTTP_200_OK,
        )
