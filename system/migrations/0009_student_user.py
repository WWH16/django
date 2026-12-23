import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import OuterRef, Subquery


def link_students_to_users(apps, schema_editor):
    Student = apps.get_model("system", "Student")
    User = apps.get_model("auth", "User")
    Student.objects.update(user=Subquery(User.objects.filter(username=OuterRef("studentID")).values("pk")[:1]))


class Migration(migrations.Migration):

    dependencies = [
        ('system', '0008_delete_guest_users'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='student',
            name='user',
            field=models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(link_students_to_users, migrations.RunPython.noop),
    ]
