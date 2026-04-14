from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id",          models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("notif_type",  models.CharField(choices=[("task_assigned","Task Assigned"),("task_reassigned","Task Reassigned"),("task_commented","New Comment on Task"),("task_completed","Task Completed"),("project_updated","Project Updated")], db_index=True, max_length=30)),
                ("title",       models.CharField(max_length=255)),
                ("body",        models.TextField(blank=True, default="")),
                ("is_read",     models.BooleanField(db_index=True, default=False)),
                ("entity_type", models.CharField(blank=True, default="", max_length=50)),
                ("entity_id",   models.PositiveIntegerField(blank=True, null=True)),
                ("created_at",  models.DateTimeField(auto_now_add=True, db_index=True)),
                ("actor",       models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="sent_notifications", to=settings.AUTH_USER_MODEL)),
                ("recipient",   models.ForeignKey(db_index=True, on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "notifications", "ordering": ["-created_at"]},
        ),
    ]
