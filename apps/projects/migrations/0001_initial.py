import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Project",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(db_index=True, max_length=255)),
                ("description", models.TextField(blank=True)),
                ("status", models.CharField(
                    choices=[
                        ("planning", "Planning"), ("active", "Active"),
                        ("on_hold", "On Hold"), ("completed", "Completed"), ("cancelled", "Cancelled"),
                    ],
                    db_index=True, default="planning", max_length=20,
                )),
                ("start_date", models.DateField(blank=True, null=True)),
                ("end_date", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="created_projects", to=settings.AUTH_USER_MODEL,
                )),
                ("members", models.ManyToManyField(
                    blank=True, related_name="projects", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"verbose_name": "Project", "verbose_name_plural": "Projects", "ordering": ["-created_at"]},
        ),
    ]
