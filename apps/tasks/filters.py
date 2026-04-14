"""
apps/tasks/filters.py
──────────────────────
django-filter FilterSet for Tasks.

Supported URL parameters:
  ?status=pending
  ?priority=high
  ?assignee=3
  ?project=1
  ?is_overdue=true
  ?deadline_before=2025-12-31T00:00:00Z
  ?deadline_after=2025-01-01T00:00:00Z
  ?created_after=2025-06-01T00:00:00Z
  ?search=login   (via SearchFilter — searches title + description)

Interview talking point:
"django-filter lets me expose complex AND/OR queries through URL
 parameters without writing raw SQL — the frontend can compose any
 filter combination and I get clean, database-agnostic queries."
"""

import django_filters
from django.utils import timezone
from .models import Task


class TaskFilter(django_filters.FilterSet):
    status   = django_filters.ChoiceFilter(choices=Task.Status.choices)
    priority = django_filters.ChoiceFilter(choices=Task.Priority.choices)
    assignee = django_filters.NumberFilter(field_name="assigned_to__id", label="Assignee user ID")
    project  = django_filters.NumberFilter(field_name="project__id",     label="Project ID")
    title    = django_filters.CharFilter(lookup_expr="icontains",        label="Title contains")

    deadline_before = django_filters.DateTimeFilter(field_name="deadline",    lookup_expr="lte")
    deadline_after  = django_filters.DateTimeFilter(field_name="deadline",    lookup_expr="gte")
    created_after   = django_filters.DateTimeFilter(field_name="created_at",  lookup_expr="gte")
    updated_after   = django_filters.DateTimeFilter(field_name="updated_at",  lookup_expr="gte")

    is_overdue = django_filters.BooleanFilter(method="filter_overdue", label="Overdue tasks only")
    unassigned = django_filters.BooleanFilter(method="filter_unassigned", label="Unassigned tasks only")

    class Meta:
        model  = Task
        fields = ["status", "priority", "assignee", "project"]

    def filter_overdue(self, queryset, name, value):
        if value:
            return queryset.filter(
                deadline__lt=timezone.now(),
                status__in=[Task.Status.PENDING, Task.Status.IN_PROGRESS],
            )
        return queryset

    def filter_unassigned(self, queryset, name, value):
        if value:
            return queryset.filter(assigned_to__isnull=True)
        return queryset
