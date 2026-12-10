from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='factfeedback',
            name='source_feedback_id',
            field=models.IntegerField(blank=True, null=True, unique=True),
        ),
    ]
