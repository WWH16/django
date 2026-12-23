from django.db import migrations


def delete_guest_users(apps, schema_editor):
    User = apps.get_model("auth", "User")
    User.objects.filter(username__regex=r"^guest_[0-9a-f]{8}$", password__startswith="!", is_staff=False).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('system', '0007_create_cache_table'),
    ]

    operations = [
        migrations.RunPython(delete_guest_users, migrations.RunPython.noop),
    ]
