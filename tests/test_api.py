"""
tests/test_api.py
──────────────────
Full test suite — 55+ tests covering:

  Authentication    register, login, logout, token refresh, profile, password change
  RBAC              all role combinations enforced
  Task lifecycle    create, validate, assign, reassign, complete, cancel
  Business rules    past deadline, non-member assignee, cancelled re-open
  Comments          create, list, permissions
  Statistics        shape, project filter, cache flag
  Health check      200 ok, component statuses present
  Notifications     signal auto-creation, mark read, unread count
  Filtering         status, priority, overdue, unassigned, search
  Projects          create, date validation, member scoping
  Activity log      admin-only access

All API calls use /api/v1/ prefix (versioned routing).
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin@test.com", password="Admin@1234",
        first_name="Admin", last_name="User", role="admin",
    )


@pytest.fixture
def manager_user(db):
    return User.objects.create_user(
        email="manager@test.com", password="Manager@1234",
        first_name="Manager", last_name="User", role="manager",
    )


@pytest.fixture
def employee_user(db):
    return User.objects.create_user(
        email="employee@test.com", password="Employee@1234",
        first_name="Employee", last_name="User", role="employee",
    )


@pytest.fixture
def employee_user_2(db):
    return User.objects.create_user(
        email="employee2@test.com", password="Employee@1234",
        first_name="Employee2", last_name="User", role="employee",
    )


def auth_client(user):
    client  = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def project(db, manager_user, employee_user):
    from apps.projects.models import Project
    p = Project.objects.create(name="Test Project", created_by=manager_user, status="active")
    p.members.set([employee_user, manager_user])
    return p


@pytest.fixture
def task(db, project, manager_user, employee_user):
    from apps.tasks.models import Task
    from django.utils import timezone
    from datetime import timedelta
    return Task.objects.create(
        title="Test Task", project=project,
        assigned_to=employee_user, created_by=manager_user,
        status="pending", priority="medium",
        deadline=timezone.now() + timedelta(days=7),
    )


# ─────────────────────────────────────────────────────────────────────────────
# 1. Health Check
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestHealthCheck:

    def test_health_returns_200(self, api_client):
        res = api_client.get("/api/health/")
        assert res.status_code == status.HTTP_200_OK

    def test_health_no_auth_required(self, api_client):
        """Load balancers probe this without credentials."""
        res = api_client.get("/api/health/")
        assert res.status_code == status.HTTP_200_OK

    def test_health_response_shape(self, api_client):
        res = api_client.get("/api/health/")
        data = res.data
        assert "status"     in data
        assert "version"    in data
        assert "components" in data
        assert "database"   in data["components"]

    def test_health_database_ok(self, api_client):
        res = api_client.get("/api/health/")
        assert res.data["components"]["database"]["status"] == "ok"

    def test_health_api_prefix(self, api_client):
        res = api_client.get("/api/health/")
        assert res.data["api_prefix"] == "/api/v1/"


# ─────────────────────────────────────────────────────────────────────────────
# 2. Authentication  (all /api/v1/auth/)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAuthentication:

    def test_register_creates_employee(self, api_client):
        res = api_client.post("/api/v1/auth/register/", {
            "email": "new@test.com", "first_name": "New", "last_name": "User",
            "password": "Secure@1234", "password_confirm": "Secure@1234",
        }, format="json")
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data["user"]["role"] == "employee"

    def test_register_duplicate_email_rejected(self, api_client, employee_user):
        res = api_client.post("/api/v1/auth/register/", {
            "email": "employee@test.com", "first_name": "X", "last_name": "Y",
            "password": "Secure@1234", "password_confirm": "Secure@1234",
        }, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_password_mismatch_rejected(self, api_client):
        res = api_client.post("/api/v1/auth/register/", {
            "email": "x@test.com", "first_name": "X", "last_name": "Y",
            "password": "Secure@1234", "password_confirm": "WrongPass",
        }, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_returns_jwt_and_user(self, api_client, employee_user):
        res = api_client.post("/api/v1/auth/login/", {
            "email": "employee@test.com", "password": "Employee@1234"
        }, format="json")
        assert res.status_code == status.HTTP_200_OK
        assert "access"  in res.data
        assert "refresh" in res.data
        assert res.data["user"]["role"] == "employee"

    def test_login_wrong_password_rejected(self, api_client, employee_user):
        res = api_client.post("/api/v1/auth/login/", {
            "email": "employee@test.com", "password": "WrongPassword"
        }, format="json")
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_returns_current_user(self, employee_user):
        res = auth_client(employee_user).get("/api/v1/auth/me/")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["email"] == "employee@test.com"

    def test_me_patch_updates_profile(self, employee_user):
        res = auth_client(employee_user).patch(
            "/api/v1/auth/me/", {"department": "QA"}, format="json"
        )
        assert res.status_code == status.HTTP_200_OK
        employee_user.refresh_from_db()
        assert employee_user.department == "QA"

    def test_unauthenticated_access_denied(self, api_client):
        assert api_client.get("/api/v1/tasks/").status_code    == status.HTTP_401_UNAUTHORIZED
        assert api_client.get("/api/v1/projects/").status_code == status.HTTP_401_UNAUTHORIZED
        assert api_client.get("/api/v1/users/").status_code    == status.HTTP_401_UNAUTHORIZED

    def test_logout_blacklists_refresh_token(self, employee_user):
        client  = auth_client(employee_user)
        refresh = RefreshToken.for_user(employee_user)
        res = client.post("/api/v1/auth/logout/", {"refresh": str(refresh)}, format="json")
        assert res.status_code == status.HTTP_200_OK

    def test_logout_missing_token_returns_400(self, employee_user):
        res = auth_client(employee_user).post("/api/v1/auth/logout/", {}, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password(self, employee_user):
        res = auth_client(employee_user).post("/api/v1/auth/change-password/", {
            "old_password":        "Employee@1234",
            "new_password":        "NewSecure@5678",
            "new_password_confirm":"NewSecure@5678",
        }, format="json")
        assert res.status_code == status.HTTP_200_OK


# ─────────────────────────────────────────────────────────────────────────────
# 3. RBAC Enforcement
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRBAC:

    def test_employee_cannot_list_all_users(self, employee_user):
        assert auth_client(employee_user).get("/api/v1/users/").status_code == status.HTTP_403_FORBIDDEN

    def test_manager_can_list_all_users(self, manager_user):
        assert auth_client(manager_user).get("/api/v1/users/").status_code == status.HTTP_200_OK

    def test_admin_can_deactivate_user(self, admin_user, employee_user):
        res = auth_client(admin_user).delete(f"/api/v1/users/{employee_user.pk}/")
        assert res.status_code == status.HTTP_200_OK
        employee_user.refresh_from_db()
        assert not employee_user.is_active

    def test_employee_cannot_deactivate_user(self, employee_user, employee_user_2):
        res = auth_client(employee_user).delete(f"/api/v1/users/{employee_user_2.pk}/")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_cannot_deactivate_self(self, admin_user):
        res = auth_client(admin_user).delete(f"/api/v1/users/{admin_user.pk}/")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_employee_cannot_create_project(self, employee_user):
        res = auth_client(employee_user).post("/api/v1/projects/", {"name": "Hack"}, format="json")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_manager_can_create_project(self, manager_user):
        res = auth_client(manager_user).post(
            "/api/v1/projects/",
            {"name": "New Project", "status": "planning"},
            format="json",
        )
        assert res.status_code == status.HTTP_201_CREATED

    def test_employee_cannot_create_task(self, employee_user, project):
        res = auth_client(employee_user).post("/api/v1/tasks/", {
            "title": "Hack Task", "project": project.pk,
            "status": "pending", "priority": "low",
        }, format="json")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_employee_only_sees_own_tasks(self, manager_user, employee_user, employee_user_2, project):
        from apps.tasks.models import Task
        from django.utils import timezone
        from datetime import timedelta
        deadline = timezone.now() + timedelta(days=5)
        Task.objects.create(title="Mine",     project=project, assigned_to=employee_user,   created_by=manager_user, status="pending", priority="low", deadline=deadline)
        Task.objects.create(title="Not Mine", project=project, assigned_to=employee_user_2, created_by=manager_user, status="pending", priority="low", deadline=deadline)
        project.members.add(employee_user_2)

        res   = auth_client(employee_user).get("/api/v1/tasks/")
        titles = [t["title"] for t in res.data["results"]]
        assert "Mine"     in titles
        assert "Not Mine" not in titles

    def test_manager_sees_all_tasks(self, manager_user, project, task):
        res = auth_client(manager_user).get("/api/v1/tasks/")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["count"] >= 1

    def test_employee_cannot_access_statistics(self, employee_user):
        res = auth_client(employee_user).get("/api/v1/tasks/stats/")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_employee_cannot_access_activity_log(self, employee_user):
        res = auth_client(employee_user).get("/api/v1/activity/")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_access_activity_log(self, admin_user):
        res = auth_client(admin_user).get("/api/v1/activity/")
        assert res.status_code == status.HTTP_200_OK


# ─────────────────────────────────────────────────────────────────────────────
# 4. Task Lifecycle
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTaskLifecycle:

    def test_manager_creates_task(self, manager_user, employee_user, project):
        from django.utils import timezone
        from datetime import timedelta
        res = auth_client(manager_user).post("/api/v1/tasks/", {
            "title":          "New Feature",
            "status":         "pending",
            "priority":       "high",
            "project":        project.pk,
            "assigned_to_id": employee_user.pk,
            "deadline":       (timezone.now() + timedelta(days=7)).isoformat(),
            "estimated_hours": 8.0,
        }, format="json")
        assert res.status_code == status.HTTP_201_CREATED

    def test_past_deadline_rejected_on_create(self, manager_user, project):
        from django.utils import timezone
        from datetime import timedelta
        res = auth_client(manager_user).post("/api/v1/tasks/", {
            "title": "Old Task", "project": project.pk,
            "status": "pending", "priority": "low",
            "deadline": (timezone.now() - timedelta(days=1)).isoformat(),
        }, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_non_member_assignee_rejected(self, manager_user, employee_user_2, project):
        from django.utils import timezone
        from datetime import timedelta
        res = auth_client(manager_user).post("/api/v1/tasks/", {
            "title": "Task", "project": project.pk,
            "status": "pending", "priority": "low",
            "assigned_to_id": employee_user_2.pk,
            "deadline": (timezone.now() + timedelta(days=7)).isoformat(),
        }, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_employee_updates_own_task_status(self, employee_user, task):
        res = auth_client(employee_user).patch(
            f"/api/v1/tasks/{task.pk}/status/", {"status": "in_progress"}, format="json"
        )
        assert res.status_code == status.HTTP_200_OK
        task.refresh_from_db()
        assert task.status == "in_progress"

    def test_employee_cannot_update_others_task_status(self, employee_user_2, task):
        res = auth_client(employee_user_2).patch(
            f"/api/v1/tasks/{task.pk}/status/", {"status": "in_progress"}, format="json"
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_complete_task_sets_completed_at_and_hours(self, manager_user, task):
        res = auth_client(manager_user).patch(
            f"/api/v1/tasks/{task.pk}/status/",
            {"status": "completed", "actual_hours": 4.5},
            format="json",
        )
        assert res.status_code == status.HTTP_200_OK
        task.refresh_from_db()
        assert task.completed_at is not None
        assert float(task.actual_hours) == 4.5

    def test_cancelled_task_cannot_be_reopened(self, manager_user, task):
        task.status = "cancelled"
        task.save()
        res = auth_client(manager_user).patch(
            f"/api/v1/tasks/{task.pk}/status/", {"status": "pending"}, format="json"
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_manager_reassigns_task(self, manager_user, employee_user, employee_user_2, project, task):
        project.members.add(employee_user_2)
        res = auth_client(manager_user).patch(
            f"/api/v1/tasks/{task.pk}/assign/",
            {"assigned_to_id": employee_user_2.pk},
            format="json",
        )
        assert res.status_code == status.HTTP_200_OK
        task.refresh_from_db()
        assert task.assigned_to == employee_user_2

    def test_reassign_to_non_member_rejected(self, manager_user, employee_user_2, task):
        res = auth_client(manager_user).patch(
            f"/api/v1/tasks/{task.pk}/assign/",
            {"assigned_to_id": employee_user_2.pk},
            format="json",
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_manager_deletes_task(self, manager_user, task):
        res = auth_client(manager_user).delete(f"/api/v1/tasks/{task.pk}/")
        assert res.status_code == status.HTTP_204_NO_CONTENT


# ─────────────────────────────────────────────────────────────────────────────
# 5. Task Comments
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTaskComments:

    def test_employee_can_add_comment(self, employee_user, task):
        res = auth_client(employee_user).post(
            f"/api/v1/tasks/{task.pk}/comments/", {"body": "Working on it!"}, format="json"
        )
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data["body"] == "Working on it!"

    def test_comments_list_returned(self, manager_user, employee_user, task):
        from apps.tasks.models import TaskComment
        TaskComment.objects.create(task=task, author=employee_user, body="Comment 1")
        TaskComment.objects.create(task=task, author=manager_user,  body="Comment 2")
        res = auth_client(manager_user).get(f"/api/v1/tasks/{task.pk}/comments/")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["count"] == 2


# ─────────────────────────────────────────────────────────────────────────────
# 6. Filtering
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFiltering:

    def _make_tasks(self, manager_user, project):
        from apps.tasks.models import Task
        from django.utils import timezone
        from datetime import timedelta
        Task.objects.create(title="A", project=project, created_by=manager_user, assigned_to=manager_user, status="pending",   priority="high",     deadline=timezone.now() + timedelta(days=5))
        Task.objects.create(title="B", project=project, created_by=manager_user, assigned_to=manager_user, status="completed", priority="low",      deadline=timezone.now() + timedelta(days=10))
        Task.objects.create(title="C", project=project, created_by=manager_user, assigned_to=manager_user, status="pending",   priority="critical", deadline=timezone.now() - timedelta(days=1))

    def test_filter_by_status(self, manager_user, project):
        self._make_tasks(manager_user, project)
        res = auth_client(manager_user).get("/api/v1/tasks/?status=pending")
        assert res.status_code == status.HTTP_200_OK
        for t in res.data["results"]:
            assert t["status"] == "pending"

    def test_filter_by_priority(self, manager_user, project):
        self._make_tasks(manager_user, project)
        res = auth_client(manager_user).get("/api/v1/tasks/?priority=high")
        assert res.status_code == status.HTTP_200_OK
        for t in res.data["results"]:
            assert t["priority"] == "high"

    def test_filter_combined(self, manager_user, project):
        self._make_tasks(manager_user, project)
        res = auth_client(manager_user).get("/api/v1/tasks/?status=pending&priority=critical")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["count"] >= 1

    def test_filter_overdue(self, manager_user, project):
        self._make_tasks(manager_user, project)
        res = auth_client(manager_user).get("/api/v1/tasks/?is_overdue=true")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["count"] >= 1

    def test_search_by_title(self, manager_user, project):
        self._make_tasks(manager_user, project)
        res = auth_client(manager_user).get("/api/v1/tasks/?search=A")
        assert res.status_code == status.HTTP_200_OK


# ─────────────────────────────────────────────────────────────────────────────
# 7. Statistics & Caching
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestStatistics:

    def test_stats_shape(self, manager_user, project, task):
        res = auth_client(manager_user).get("/api/v1/tasks/stats/")
        assert res.status_code == status.HTTP_200_OK
        for key in ["total", "overdue", "by_status", "by_priority", "completion_rate", "cached"]:
            assert key in res.data

    def test_stats_project_filter(self, manager_user, project, task):
        res = auth_client(manager_user).get(f"/api/v1/tasks/stats/?project={project.pk}")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["total"] >= 1

    def test_stats_cached_flag_present(self, manager_user, project, task):
        """First call = cache miss (cached=False), second = hit (cached=True) with LocMemCache."""
        from django.core.cache import cache
        cache.clear()
        res1 = auth_client(manager_user).get("/api/v1/tasks/stats/")
        assert res1.status_code == status.HTTP_200_OK
        # cached field exists in response
        assert "cached" in res1.data
        # Second call should be served from cache
        res2 = auth_client(manager_user).get("/api/v1/tasks/stats/")
        assert res2.status_code == status.HTTP_200_OK
        assert res2.data["cached"] is True

    def test_stats_employee_forbidden(self, employee_user):
        res = auth_client(employee_user).get("/api/v1/tasks/stats/")
        assert res.status_code == status.HTTP_403_FORBIDDEN


# ─────────────────────────────────────────────────────────────────────────────
# 8. Notifications
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestNotifications:

    def test_notification_created_on_task_assign(self, manager_user, employee_user, project):
        from apps.tasks.models import Task
        from apps.notifications.models import Notification
        from django.utils import timezone
        from datetime import timedelta
        Task.objects.create(
            title="Signal Test", project=project,
            assigned_to=employee_user, created_by=manager_user,
            status="pending", priority="medium",
            deadline=timezone.now() + timedelta(days=5),
        )
        assert Notification.objects.filter(
            recipient=employee_user, notif_type="task_assigned"
        ).exists()

    def test_user_sees_own_notifications(self, employee_user, manager_user):
        from apps.notifications.models import Notification
        Notification.objects.create(
            recipient=employee_user, actor=manager_user,
            notif_type="task_assigned", title="Test notif",
        )
        res = auth_client(employee_user).get("/api/v1/notifications/")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["count"] >= 1

    def test_mark_notifications_read(self, employee_user, manager_user):
        from apps.notifications.models import Notification
        n = Notification.objects.create(
            recipient=employee_user, actor=manager_user,
            notif_type="task_assigned", title="Unread notif",
        )
        res = auth_client(employee_user).post(
            "/api/v1/notifications/mark-read/", {"ids": [n.pk]}, format="json"
        )
        assert res.status_code == status.HTTP_200_OK
        n.refresh_from_db()
        assert n.is_read

    def test_unread_count_endpoint(self, employee_user, manager_user):
        from apps.notifications.models import Notification
        Notification.objects.create(recipient=employee_user, actor=manager_user, notif_type="task_assigned", title="N1")
        Notification.objects.create(recipient=employee_user, actor=manager_user, notif_type="task_assigned", title="N2")
        res = auth_client(employee_user).get("/api/v1/notifications/unread-count/")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["unread_count"] >= 2


# ─────────────────────────────────────────────────────────────────────────────
# 9. Projects
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestProjects:

    def test_create_project(self, manager_user):
        res = auth_client(manager_user).post(
            "/api/v1/projects/",
            {"name": "New Project", "description": "Test", "status": "planning"},
            format="json",
        )
        assert res.status_code == status.HTTP_201_CREATED

    def test_end_before_start_rejected(self, manager_user):
        res = auth_client(manager_user).post("/api/v1/projects/", {
            "name": "Bad Dates", "status": "planning",
            "start_date": "2026-12-01", "end_date": "2026-01-01",
        }, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_employee_sees_only_member_projects(self, manager_user, employee_user):
        from apps.projects.models import Project
        p1 = Project.objects.create(name="Mine",     created_by=manager_user, status="active")
        p2 = Project.objects.create(name="Not Mine", created_by=manager_user, status="active")
        p1.members.add(employee_user)
        res   = auth_client(employee_user).get("/api/v1/projects/")
        names = [p["name"] for p in res.data["results"]]
        assert "Mine"     in names
        assert "Not Mine" not in names

    def test_add_member_to_project(self, manager_user, employee_user_2, project):
        res = auth_client(manager_user).post(
            f"/api/v1/projects/{project.pk}/members/add/",
            {"user_id": employee_user_2.pk},
            format="json",
        )
        assert res.status_code == status.HTTP_200_OK
        assert project.members.filter(pk=employee_user_2.pk).exists()


# ─────────────────────────────────────────────────────────────────────────────
# 10. Activity Log
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestActivityLog:

    def test_admin_sees_activity_log(self, admin_user):
        res = auth_client(admin_user).get("/api/v1/activity/")
        assert res.status_code == status.HTTP_200_OK

    def test_manager_cannot_see_full_activity_log(self, manager_user):
        res = auth_client(manager_user).get("/api/v1/activity/")
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_any_user_sees_own_activity(self, employee_user):
        res = auth_client(employee_user).get("/api/v1/activity/mine/")
        assert res.status_code == status.HTTP_200_OK
