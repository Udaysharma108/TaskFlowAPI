"""
apps/activity/views.py
───────────────────────
Read-only audit log. Admin-only access.
"""

from rest_framework import generics
from drf_spectacular.utils import extend_schema
from apps.accounts.permissions import IsAdminRole
from .models import ActivityLog
from .serializers import ActivityLogSerializer


class ActivityLogListView(generics.ListAPIView):
    """
    GET /api/activity/
    Returns the full audit trail. Admin only.
    Supports ?method= ?path= filtering and ordering by timestamp.
    """

    serializer_class   = ActivityLogSerializer
    permission_classes = [IsAdminRole]
    ordering           = ["-timestamp"]

    def get_queryset(self):
        qs = ActivityLog.objects.select_related("user").all()
        method = self.request.query_params.get("method")
        path   = self.request.query_params.get("path")
        user   = self.request.query_params.get("user")
        if method:
            qs = qs.filter(method=method.upper())
        if path:
            qs = qs.filter(path__icontains=path)
        if user:
            qs = qs.filter(user__email__icontains=user)
        return qs


@extend_schema(tags=["Activity"])
class MyActivityView(generics.ListAPIView):
    """
    GET /api/activity/mine/
    Returns the current user's own activity. Any authenticated user.
    """

    serializer_class = ActivityLogSerializer

    def get_queryset(self):
        return ActivityLog.objects.filter(user=self.request.user).order_by("-timestamp")
