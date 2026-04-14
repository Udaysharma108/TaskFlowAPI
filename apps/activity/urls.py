from django.urls import path
from .views import ActivityLogListView, MyActivityView

urlpatterns = [
    path("",      ActivityLogListView.as_view(), name="activity-list"),
    path("mine/", MyActivityView.as_view(),      name="activity-mine"),
]
