from django.db import migrations


def clear_anonymous_student_ids(apps, schema_editor):
    StudentFeedback = apps.get_model("system", "StudentFeedback")
    StudentFeedback.objects.exclude(guest_id=None).exclude(guest_id__regex=r"^guest_[0-9a-f]{8}$").update(guest_id=None)


class Migration(migrations.Migration):

    dependencies = [
        ('system', '0003_semester'),
    ]

    operations = [
        migrations.RunPython(clear_anonymous_student_ids, migrations.RunPython.noop),
    ]
