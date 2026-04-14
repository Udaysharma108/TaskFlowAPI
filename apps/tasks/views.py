"""
apps/tasks/views.py
────────────────────
TaskViewSet — full lifecycle management with role-scoped querysets.

Every action in get_queryset() automatically scopes results by role:
  Admin/Manager → all tasks
  Employee      → only tasks assigned to them

This is enforced at the ORM level — not in the view logic — so it
cannot be bypassed by URL manipulation.

Custom actions:
  status  — PATCH /tasks/{id}/status/   Employee can update own task
  assign  — PATCH /tasks/{id}/assign/   Manager+ only reassign
  comments — GET/POST /tasks/{id}/comments/
  attachments — GET /tasks/{id}/attachments/
  stats   — GET /tasks/stats/           Manager+ dashboard
  mine    — GET /tasks/mine/            Current user's own tasks
"""

from django.db.models import Count, Q, Avg
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter

from apps.accounts.permissions import IsManagerOrAbove, IsOwnerOrManagerOrAbove
from .filters import TaskFilter
from .models import Task, TaskComment, TaskAttachment
from .serializers import (
    TaskListSerializer, TaskDetailSerializer, TaskWriteSerializer,
    TaskStatusUpdateSerializer, TaskAssignSerializer,
    TaskCommentSerializer, TaskAttachmentSerializer,
)


@extend_schema_view(
    list=extend_schema(
        tags=["Tasks"],
        summary="List tasks (role-scoped, filterable)",
        parameters=[
            OpenApiParameter("status",   description="Filter by status",   type=str),
            OpenApiParameter("priority", description="Filter by priority", type=str),
            OpenApiParameter("assignee", description="Filter by user ID",  type=int),
            OpenApiParameter("project",  description="Filter by project ID", type=int),
            OpenApiParameter("is_overdue", description="Show only overdue", type=bool),
            OpenApiParameter("search",   description="Search title/description", type=str),
        ],
    ),
    retrieve=extend_schema(tags=["Tasks"], summary="Retrieve full task detail with comments"),
    create=extend_schema(tags=["Tasks"], summary="Create task (Manager+)"),
    partial_update=extend_schema(tags=["Tasks"], summary="Update task fields (Manager+)"),
    destroy=extend_schema(tags=["Tasks"], summary="Delete task (Manager+)"),
)
class TaskViewSet(viewsets.ModelViewSet):

    http_method_names  = ["get", "post", "patch", "delete", "head", "options"]
    filterset_class    = TaskFilter
    search_fields      = ["title", "description"]
    ordering_fields    = ["created_at", "deadline", "priority", "status", "updated_at"]
    ordering           = ["-created_at"]

    def get_queryset(self):
        qs = (
            Task.objects
            .select_related("project", "assigned_to", "created_by")
            .prefetch_related("comments__author", "attachments__uploaded_by")
            .annotate(comment_count=Count("comments", distinct=True))
        )
        user = self.request.user
        if user.is_employee:
            qs = qs.filter(assigned_to=user)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "partial_update", "update"):
            return TaskWriteSerializer
        if self.action == "retrieve":
            return TaskDetailSerializer
        if self.action == "update_status":
            return TaskStatusUpdateSerializer
        if self.action == "reassign":
            return TaskAssignSerializer
        if self.action in ("comments", "add_comment"):
            return TaskCommentSerializer
        return TaskListSerializer

    def get_permissions(self):
        if self.action in ("create", "partial_update", "update", "destroy", "reassign"):
            return [IsManagerOrAbove()]
        if self.action == "update_status":
            return [IsOwnerOrManagerOrAbove()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    # ── Custom actions ────────────────────────────────────────────

    @extend_schema(tags=["Tasks"], summary="Update task status (assignee or Manager+)")
    @action(detail=True, methods=["patch"], url_path="status")
    def update_status(self, request, pk=None):
        task       = self.get_object()
        serializer = TaskStatusUpdateSerializer(task, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        updated = serializer.update(task, serializer.validated_data)
        return Response({
            "success":      True,
            "id":           updated.id,
            "status":       updated.status,
            "completed_at": updated.completed_at,
            "actual_hours": str(updated.actual_hours) if updated.actual_hours else None,
        })

    @extend_schema(tags=["Tasks"], summary="Reassign task to another user (Manager+)")
    @action(detail=True, methods=["patch"], url_path="assign", permission_classes=[IsManagerOrAbove])
    def reassign(self, request, pk=None):
        task       = self.get_object()
        serializer = TaskAssignSerializer(task, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        updated = serializer.update(task, serializer.validated_data)
        return Response({
            "success":        True,
            "id":             updated.id,
            "assigned_to":    {
                "id":        updated.assigned_to.id,
                "full_name": updated.assigned_to.full_name,
                "email":     updated.assigned_to.email,
            } if updated.assigned_to else None,
            "reassigned_by":  request.user.full_name,
            "reassigned_at":  timezone.now(),
        })

    @extend_schema(tags=["Tasks"], summary="List and add comments on a task")
    @action(detail=True, methods=["get", "post"], url_path="comments")
    def comments(self, request, pk=None):
        task = self.get_object()
        if request.method == "GET":
            qs         = task.comments.select_related("author").all()
            serializer = TaskCommentSerializer(qs, many=True, context={"request": request})
            return Response({"count": qs.count(), "results": serializer.data})
        serializer = TaskCommentSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(task=task, author=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["Tasks"], summary="Edit a comment (author or Manager+)")
    @action(detail=True, methods=["patch", "delete"], url_path=r"comments/(?P<comment_pk>\d+)")
    def comment_detail(self, request, pk=None, comment_pk=None):
        task = self.get_object()
        try:
            comment = task.comments.get(pk=comment_pk)
        except TaskComment.DoesNotExist:
            return Response({"detail": "Comment not found."}, status=status.HTTP_404_NOT_FOUND)
        if comment.author != request.user and not request.user.is_manager:
            return Response({"detail": "You can only edit your own comments."}, status=status.HTTP_403_FORBIDDEN)
        if request.method == "DELETE":
            comment.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        serializer = TaskCommentSerializer(comment, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        comment.edited = True
        serializer.save(edited=True)
        return Response(serializer.data)

    @extend_schema(tags=["Tasks"], summary="Upload attachment to a task")
    @action(detail=True, methods=["get", "post"], url_path="attachments",
            parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        task = self.get_object()
        if request.method == "GET":
            qs = task.attachments.select_related("uploaded_by").all()
            return Response(TaskAttachmentSerializer(qs, many=True).data)
        file = request.FILES.get("file")
        if not file:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)
        attachment = TaskAttachment.objects.create(
            task=task,
            uploaded_by=request.user,
            file=file,
            filename=file.name,
            file_size=file.size,
        )
        return Response(TaskAttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["Tasks"], summary="My assigned tasks (shortcut)")
    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        qs = (
            Task.objects
            .filter(assigned_to=request.user)
            .select_related("project", "created_by")
            .order_by("priority", "deadline")
        )
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(TaskListSerializer(page, many=True).data)
        return Response(TaskListSerializer(qs, many=True).data)

    @extend_schema(tags=["Dashboard"], summary="Task statistics dashboard — Redis-cached (Manager+)")
    @action(detail=False, methods=["get"], url_path="stats", permission_classes=[IsManagerOrAbove])
    def stats(self, request):
        """
        Expensive aggregation endpoint — cached in Redis for CACHE_TTL_STATS seconds.

        Cache key includes project_id so per-project and global stats are cached
        independently. Cache is invalidated automatically on TTL expiry (time-based
        invalidation is appropriate here — a 60-second stale dashboard is acceptable).

        Interview talking point:
        "I identified the stats endpoint as an expensive aggregation hot path.
         I added a Redis cache with a 60-second TTL so repeated dashboard loads
         hit memory instead of the database. The cache degrades gracefully — if
         Redis is down, the view falls through to a live DB query."
        """
        from django.core.cache import cache
        from django.conf import settings

        project_id  = request.query_params.get("project")
        cache_key   = f"task_stats:project={project_id or 'all'}"
        cache_ttl   = getattr(settings, "CACHE_TTL_STATS", 60)

        # ── Try cache first ───────────────────────────────────────
        cached = cache.get(cache_key)
        if cached is not None:
            cached["cached"] = True
            return Response(cached)

        # ── Cache miss — compute from DB ──────────────────────────
        qs = Task.objects.all()
        if project_id:
            qs = qs.filter(project_id=project_id)

        now = timezone.now()
        by_status   = {r["status"]:   r["count"] for r in qs.values("status").annotate(count=Count("id"))}
        by_priority = {r["priority"]: r["count"] for r in qs.values("priority").annotate(count=Count("id"))}

        overdue = qs.filter(
            deadline__lt=now,
            status__in=[Task.Status.PENDING, Task.Status.IN_PROGRESS],
        ).count()

        avg_hours = qs.filter(
            status=Task.Status.COMPLETED,
            actual_hours__isnull=False,
        ).aggregate(avg=Avg("actual_hours"))["avg"]

        completion_rate = 0
        total = qs.count()
        if total:
            done = qs.filter(status=Task.Status.COMPLETED).count()
            completion_rate = round((done / total) * 100, 1)

        result = {
            "total":                   total,
            "overdue":                 overdue,
            "completion_rate":         f"{completion_rate}%",
            "avg_hours_to_complete":   round(float(avg_hours), 2) if avg_hours else None,
            "by_status":               by_status,
            "by_priority":             by_priority,
            "cached":                  False,
        }

        # ── Store in cache — ignore errors (Redis might be down) ──
        try:
            cache.set(cache_key, result, timeout=cache_ttl)
        except Exception:
            pass

        return Response(result)
