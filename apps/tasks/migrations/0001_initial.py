from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("projects", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Task",
            fields=[
                ("id",              models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("title",           models.CharField(db_index=True, max_length=255)),
                ("description",     models.TextField(blank=True)),
                ("status",          models.CharField(choices=[("pending","Pending"),("in_progress","In Progress"),("in_review","In Review"),("completed","Completed"),("cancelled","Cancelled")], db_index=True, default="pending", max_length=20)),
                ("priority",        models.CharField(choices=[("low","Low"),("medium","Medium"),("high","High"),("critical","Critical")], db_index=True, default="medium", max_length=20)),
                ("deadline",        models.DateTimeField(blank=True, db_index=True, null=True)),
                ("completed_at",    models.DateTimeField(blank=True, null=True)),
                ("estimated_hours", models.DecimalField(blank=True, decimal_places=2, max_digits=6, null=True)),
                ("actual_hours",    models.DecimalField(blank=True, decimal_places=2, max_digits=6, null=True)),
                ("created_at",      models.DateTimeField(auto_now_add=True)),
                ("updated_at",      models.DateTimeField(auto_now=True)),
                ("project",         models.ForeignKey(db_index=True, on_delete=django.db.models.deletion.CASCADE, related_name="tasks", to="projects.project")),
                ("assigned_to",     models.ForeignKey(blank=True, db_index=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="assigned_tasks", to=settings.AUTH_USER_MODEL)),
                ("created_by",      models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_tasks", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Task", "verbose_name_plural": "Tasks", "db_table": "tasks", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="TaskComment",
            fields=[
                ("id",         models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("body",       models.TextField()),
                ("edited",     models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("task",       models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="tasks.task")),
                ("author",     models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="task_comments", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Task Comment", "ordering": ["created_at"]},
        ),
        migrations.CreateModel(
            name="TaskAttachment",
            fields=[
                ("id",          models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("file",        models.FileField(upload_to="task_attachments/%Y/%m/")),
                ("filename",    models.CharField(max_length=255)),
                ("file_size",   models.PositiveIntegerField()),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("task",        models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attachments", to="tasks.task")),
                ("uploaded_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="uploads", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Task Attachment", "ordering": ["-uploaded_at"]},
        ),
        migrations.AddIndex(
            model_name="task",
            index=models.Index(fields=["status", "priority"], name="task_status_priority_idx"),
        ),
        migrations.AddIndex(
            model_name="task",
            index=models.Index(fields=["project", "assigned_to"], name="task_project_assignee_idx"),
        ),
        migrations.AddIndex(
            model_name="task",
            index=models.Index(fields=["assigned_to", "status"], name="task_assignee_status_idx"),
        ),
    ]
