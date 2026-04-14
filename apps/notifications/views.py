"""
apps/notifications/views.py
────────────────────────────
In-app notification feed endpoints.
"""

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(generics.ListAPIView):
    """
    GET /api/notifications/
    Returns the authenticated user's notification feed.
    Supports ?is_read=false to show unread only.
    """

    serializer_class = NotificationSerializer

    def get_queryset(self):
        qs = Notification.objects.filter(recipient=self.request.user)
        is_read = self.request.query_params.get("is_read")
        if is_read is not None:
            qs = qs.filter(is_read=is_read.lower() == "true")
        return qs


class NotificationMarkReadView(APIView):
    """
    POST /api/notifications/mark-read/
    Bulk-marks notifications as read.
    Body: {"ids": [1, 2, 3]} or {} to mark all.
    """

    def post(self, request):
        ids = request.data.get("ids")
        qs  = Notification.objects.filter(recipient=request.user, is_read=False)
        if ids:
            qs = qs.filter(pk__in=ids)
        count = qs.update(is_read=True)
        return Response({"success": True, "marked_read": count})


class UnreadCountView(APIView):
    """
    GET /api/notifications/unread-count/
    Returns the count of unread notifications for badge display.
    """

    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({"unread_count": count})
