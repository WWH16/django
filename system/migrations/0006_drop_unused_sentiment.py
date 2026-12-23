from django.db import migrations


def refuse_if_used(apps, schema_editor):
    StudentFeedback = apps.get_model("system", "StudentFeedback")
    if StudentFeedback.objects.exclude(sentiment=None).exists():
        raise RuntimeError("Some feedback rows still have a sentiment. Export them before running this migration.")


class Migration(migrations.Migration):

    dependencies = [
        ('system', '0005_protect_records_in_use'),
    ]

    operations = [
        migrations.RunPython(refuse_if_used, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='studentfeedback',
            name='sentiment',
        ),
        migrations.DeleteModel(
            name='Sentiment',
        ),
    ]
