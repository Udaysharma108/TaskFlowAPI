"""
Management command: seed_demo_data
Usage: python manage.py seed_demo_data
       make seed

Creates a complete, realistic demo dataset:
  - 1 Admin, 2 Managers, 6 Employees
  - 3 Projects with members
  - 20 Tasks across all statuses and priorities
  - Task Comments on several tasks
  - Notifications auto-generated via signals

Demo credentials:
  Admin:    admin@company.com    / Admin@1234
  Manager:  priya@company.com    / Manager@1234
  Manager:  arjun@company.com    / Manager@1234
  Employee: ananya@company.com   / Employee@1234
  (+ 5 more employees)

Docs: http://localhost:8000/api/docs/
  Swagger: http://localhost:8000/api/docs/
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta


class Command(BaseCommand):
    help = "Seed the database with realistic demo data."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Clear existing data before seeding")

    def handle(self, *args, **options):
        from django.contrib.auth import get_user_model
        from apps.projects.models import Project, ProjectStatus
        from apps.tasks.models import Task, TaskComment

        User = get_user_model()

        if options["clear"]:
            self.stdout.write("Clearing existing data...")
            Task.objects.all().delete()
            Project.objects.all().delete()
            User.objects.filter(email__endswith="@company.com").delete()

        self.stdout.write(self.style.MIGRATE_HEADING("🌱 Seeding demo data..."))

        # ── Users ─────────────────────────────────────────────────────────
        admin = User.objects.create_user(
            email="admin@company.com", password="Admin@1234",
            first_name="Rahul", last_name="Sharma",
            role="admin", department="IT",
            bio="System administrator. Full access to all resources.",
        )

        mgr1 = User.objects.create_user(
            email="priya@company.com", password="Manager@1234",
            first_name="Priya", last_name="Mehta",
            role="manager", department="Engineering",
        )

        mgr2 = User.objects.create_user(
            email="arjun@company.com", password="Manager@1234",
            first_name="Arjun", last_name="Patel",
            role="manager", department="Product",
        )

        emp_data = [
            ("ananya@company.com", "Ananya", "Singh",   "Engineering"),
            ("rohan@company.com",  "Rohan",  "Gupta",   "Engineering"),
            ("sneha@company.com",  "Sneha",  "Reddy",   "Product"),
            ("vikram@company.com", "Vikram", "Nair",    "Product"),
            ("kavya@company.com",  "Kavya",  "Pillai",  "QA"),
            ("dev@company.com",    "Dev",    "Krishnan", "DevOps"),
        ]
        employees = []
        for email, fn, ln, dept in emp_data:
            employees.append(User.objects.create_user(
                email=email, password="Employee@1234",
                first_name=fn, last_name=ln,
                role="employee", department=dept,
            ))

        self.stdout.write(f"  ✓ {User.objects.filter(email__endswith='@company.com').count()} users created")

        # ── Projects ──────────────────────────────────────────────────────
        erp = Project.objects.create(
            name="ERP Phase 2",
            description="Complete rewrite of the legacy ERP monolith to a microservices architecture using Django and React.",
            status=ProjectStatus.ACTIVE,
            start_date=timezone.now().date(),
            end_date=(timezone.now() + timedelta(days=90)).date(),
            created_by=mgr1,
        )
        erp.members.set([mgr1, employees[0], employees[1], employees[4]])

        mobile = Project.objects.create(
            name="Mobile App Rewrite",
            description="Full React Native rewrite of the mobile client with offline mode and push notifications.",
            status=ProjectStatus.PLANNING,
            start_date=(timezone.now() + timedelta(days=14)).date(),
            end_date=(timezone.now() + timedelta(days=180)).date(),
            created_by=mgr2,
        )
        mobile.members.set([mgr2, employees[2], employees[3]])

        infra = Project.objects.create(
            name="Infrastructure Overhaul",
            description="Migrate on-premise services to AWS. IaC with Terraform, CI/CD with GitHub Actions.",
            status=ProjectStatus.ACTIVE,
            start_date=timezone.now().date(),
            end_date=(timezone.now() + timedelta(days=120)).date(),
            created_by=admin,
        )
        infra.members.set([admin, mgr1, employees[0], employees[5]])

        self.stdout.write(f"  ✓ {Project.objects.count()} projects created")

        # ── Tasks ──────────────────────────────────────────────────────────
        tasks_data = [
            # ERP Tasks
            ("Design microservices architecture",    "ERD + service boundaries",              "completed",   "critical", erp,    employees[0], -15, 8.0,  7.5),
            ("Setup CI/CD with GitHub Actions",      "Configure pipelines for all services.", "completed",   "high",     erp,    employees[0], -8,  4.0,  4.5),
            ("Implement JWT authentication module",  "SimpleJWT with blacklist support.",     "in_progress", "critical", erp,    employees[1], 7,   6.0,  None),
            ("Write API unit tests",                 "Target ≥80% coverage.",                 "in_progress", "high",     erp,    employees[1], 10,  8.0,  None),
            ("Deploy to staging environment",        "Docker + Nginx + PostgreSQL.",          "pending",     "medium",   erp,    employees[0], 14,  3.0,  None),
            ("Security audit and pen testing",       "OWASP Top 10 check.",                   "pending",     "critical", erp,    employees[4], 21,  5.0,  None),
            ("API documentation with Spectacular",   "Full OpenAPI 3.0 spec.",                "in_review",   "medium",   erp,    employees[1], 5,   2.0,  None),
            # Mobile Tasks
            ("Figma prototype review",               "Review all 42 screens.",                "in_review",   "high",     mobile, employees[2], 5,   3.0,  None),
            ("React Native project bootstrap",       "Init Expo + navigation.",               "pending",     "high",     mobile, employees[3], 20,  2.0,  None),
            ("Push notification integration",        "Firebase Cloud Messaging.",             "pending",     "critical", mobile, employees[2], 30,  6.0,  None),
            ("Offline data sync strategy",           "SQLite + sync queue.",                  "pending",     "high",     mobile, employees[3], 45,  8.0,  None),
            ("App store submission prep",            "Screenshots, description, ratings.",    "pending",     "low",      mobile, employees[2], 90,  4.0,  None),
            # Infra Tasks
            ("AWS VPC and subnet configuration",     "Multi-AZ setup.",                       "in_progress", "critical", infra,  employees[5], 10,  6.0,  None),
            ("Terraform modules for EC2/RDS",        "Reusable IaC modules.",                 "in_progress", "high",     infra,  employees[0], 15,  8.0,  None),
            ("SSL wildcard cert setup",              "ACM + Route53.",                        "pending",     "high",     infra,  employees[5], 6,   2.0,  None),
            ("Load testing with k6",                 "500 concurrent users target.",          "pending",     "medium",   infra,  mgr1,         30,  5.0,  None),
            ("Disaster recovery runbook",            "RTO < 1hr, RPO < 15min.",               "pending",     "high",     infra,  employees[0], 25,  4.0,  None),
            ("CloudWatch alerting setup",            "CPU, memory, error rate alerts.",       "pending",     "medium",   infra,  employees[5], 18,  3.0,  None),
            ("Database backup automation",           "Daily snapshots to S3.",                "completed",   "critical", infra,  employees[5], -3,  2.0,  2.0),
            ("Network security group audit",         "Least privilege ingress/egress.",       "in_review",   "high",     infra,  admin,        7,   3.0,  None),
        ]

        created_tasks = []
        for title, desc, st, priority, project, assignee, days, est, actual in tasks_data:
            t = Task.objects.create(
                title=title, description=desc,
                status=st, priority=priority,
                project=project, assigned_to=assignee,
                created_by=project.created_by,
                deadline=timezone.now() + timedelta(days=days),
                estimated_hours=est,
                actual_hours=actual,
                completed_at=timezone.now() + timedelta(days=days - 1) if st == "completed" else None,
            )
            created_tasks.append(t)

        self.stdout.write(f"  ✓ {Task.objects.count()} tasks created")

        # ── Comments ──────────────────────────────────────────────────────
        comments_data = [
            (created_tasks[2], mgr1,        "Good progress! Make sure to add refresh token rotation."),
            (created_tasks[2], employees[1], "Already implemented — added blacklisting on logout too."),
            (created_tasks[3], employees[4], "Can I help with the QA test cases for the auth module?"),
            (created_tasks[3], mgr1,        "Yes please! Focus on edge cases — expired tokens, wrong roles."),
            (created_tasks[7], mgr2,        "Screens look great. Approve the onboarding flow, needs rework on settings."),
            (created_tasks[12], employees[5], "VPC is up. Moving to subnet CIDR allocation next."),
            (created_tasks[12], admin,        "Make sure us-east-1a and 1b both have private + public subnets."),
        ]
        for task, author, body in comments_data:
            TaskComment.objects.create(task=task, author=author, body=body)

        self.stdout.write(f"  ✓ {TaskComment.objects.count()} comments created")

        self.stdout.write(self.style.SUCCESS(
            "\n\u2705 Demo data seeded!\n"
            "Admin:    admin@company.com   / Admin@1234\n"
            "Manager:  priya@company.com   / Manager@1234\n"
            "Employee: ananya@company.com  / Employee@1234\n"
            "\nAPI Docs: http://localhost:8000/api/docs/\n"
            "API v1:   http://localhost:8000/api/v1/\n"
            "Health:   http://localhost:8000/api/health/\n"
        ))
