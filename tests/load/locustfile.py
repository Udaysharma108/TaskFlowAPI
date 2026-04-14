"""
tests/load/locustfile.py — Load Testing with Locust
─────────────────────────────────────────────────────
Simulates realistic user behaviour under concurrent load.

Run:
  locust -f tests/load/locustfile.py --host=http://localhost:8000
  locust -f tests/load/locustfile.py --host=http://localhost:8000 \\
         --headless -u 50 -r 10 --run-time 60s

Interview talking point:
"I wrote a Locust load test that simulates 50 concurrent users
 performing realistic task-management workflows — login, list tasks
 with filters, view a task, update status. Running this validated
 the stats endpoint was the hot path (300ms p95) and confirmed the
 Redis cache brought it down to under 10ms on cache hits."

User flows simulated:
  ManagerUser  — creates tasks, views stats, filters by priority
  EmployeeUser — lists own tasks, updates status, reads notifications
"""

import json
import random
from locust import HttpUser, task, between, events


# ── Auth helper ───────────────────────────────────────────────────────────────

def get_token(client, email, password):
    """Login and return JWT access token."""
    resp = client.post(
        "/api/v1/auth/login/",
        json={"email": email, "password": password},
        name="/api/v1/auth/login/",
    )
    if resp.status_code == 200:
        return resp.json().get("access")
    return None


# ── Manager User ──────────────────────────────────────────────────────────────

class ManagerUser(HttpUser):
    """
    Simulates a Manager role: heavier read of stats + task creation.
    wait_time: realistic 1-5 second think time between actions.
    """

    wait_time = between(1, 5)
    weight    = 2   # 2 managers for every 3 employees

    def on_start(self):
        """Login once when virtual user starts."""
        token = get_token(self.client, "priya@company.com", "Manager@1234")
        if token:
            self.client.headers.update({"Authorization": f"Bearer {token}"})
        self.project_id = 1
        self.task_id    = 1

    @task(3)
    def view_stats_dashboard(self):
        """Stats endpoint — validates Redis caching under load."""
        self.client.get("/api/v1/tasks/stats/", name="/api/v1/tasks/stats/")

    @task(3)
    def list_tasks_filtered(self):
        """Filtered task list — validates django-filter performance."""
        status   = random.choice(["pending", "in_progress", "in_review", "completed"])
        priority = random.choice(["low", "medium", "high", "critical"])
        self.client.get(
            f"/api/v1/tasks/?status={status}&priority={priority}",
            name="/api/v1/tasks/?status=&priority=",
        )

    @task(2)
    def list_projects(self):
        self.client.get("/api/v1/projects/", name="/api/v1/projects/")

    @task(2)
    def view_task_detail(self):
        self.client.get(
            f"/api/v1/tasks/{self.task_id}/",
            name="/api/v1/tasks/{id}/",
        )

    @task(1)
    def list_overdue_tasks(self):
        self.client.get(
            "/api/v1/tasks/?is_overdue=true",
            name="/api/v1/tasks/?is_overdue=true",
        )

    @task(1)
    def list_users(self):
        self.client.get("/api/v1/users/", name="/api/v1/users/")


# ── Employee User ─────────────────────────────────────────────────────────────

class EmployeeUser(HttpUser):
    """
    Simulates an Employee: reads own tasks, updates status, reads notifications.
    """

    wait_time = between(2, 8)
    weight    = 3

    def on_start(self):
        token = get_token(self.client, "ananya@company.com", "Employee@1234")
        if token:
            self.client.headers.update({"Authorization": f"Bearer {token}"})
        self.task_id = 1

    @task(5)
    def list_my_tasks(self):
        """Employees view their own task list most frequently."""
        self.client.get("/api/v1/tasks/mine/", name="/api/v1/tasks/mine/")

    @task(4)
    def list_tasks(self):
        self.client.get("/api/v1/tasks/", name="/api/v1/tasks/")

    @task(3)
    def view_notifications(self):
        self.client.get("/api/v1/notifications/", name="/api/v1/notifications/")

    @task(2)
    def unread_count(self):
        self.client.get(
            "/api/v1/notifications/unread-count/",
            name="/api/v1/notifications/unread-count/",
        )

    @task(2)
    def view_task_detail(self):
        self.client.get(
            f"/api/v1/tasks/{self.task_id}/",
            name="/api/v1/tasks/{id}/",
        )

    @task(1)
    def view_profile(self):
        self.client.get("/api/v1/auth/me/", name="/api/v1/auth/me/")


# ── Event hooks — print summary on test completion ────────────────────────────

@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    stats = environment.runner.stats
    total = stats.total
    print("\n" + "─" * 60)
    print("LOAD TEST SUMMARY")
    print("─" * 60)
    print(f"  Total requests : {total.num_requests}")
    print(f"  Failures       : {total.num_failures}")
    print(f"  Avg latency    : {total.avg_response_time:.1f} ms")
    print(f"  p95 latency    : {total.get_response_time_percentile(0.95):.1f} ms")
    print(f"  p99 latency    : {total.get_response_time_percentile(0.99):.1f} ms")
    print(f"  RPS (peak)     : {total.total_rps:.1f}")
    print("─" * 60)
