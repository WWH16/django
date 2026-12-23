from django.db import migrations


def merge_duplicate_labels(apps, schema_editor):
    DimSentiment = apps.get_model("warehouse", "DimSentiment")
    FactFeedback = apps.get_model("warehouse", "FactFeedback")
    kept = {}
    for sentiment in DimSentiment.objects.exclude(label=None).order_by("pk"):
        if sentiment.label in kept:
            FactFeedback.objects.filter(sentiment=sentiment).update(sentiment=kept[sentiment.label])
            sentiment.delete()
        else:
            kept[sentiment.label] = sentiment


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0004_dimservice_source_service_id'),
    ]

    operations = [
        migrations.RunPython(merge_duplicate_labels, migrations.RunPython.noop),
    ]
