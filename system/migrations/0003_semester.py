from django.db import migrations, models


def add_default_semesters(apps, schema_editor):
    Semester = apps.get_model("system", "Semester")
    Semester.objects.bulk_create([
        Semester(term=1, start_month=8, end_month=12),
        Semester(term=2, start_month=1, end_month=5),
    ])


class Migration(migrations.Migration):

    dependencies = [
        ('system', '0002_remove_student_password'),
    ]

    operations = [
        migrations.CreateModel(
            name='Semester',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('term', models.PositiveSmallIntegerField(choices=[(1, '1st Semester'), (2, '2nd Semester')], unique=True)),
                ('start_month', models.PositiveSmallIntegerField(choices=[(1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'), (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'), (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')])),
                ('end_month', models.PositiveSmallIntegerField(choices=[(1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'), (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'), (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')])),
            ],
            options={
                'ordering': ['term'],
            },
        ),
        migrations.RunPython(add_default_semesters, migrations.RunPython.noop),
    ]
