from collections import defaultdict

from django.db import migrations


def link_existing_facts(apps, schema_editor):
    FactFeedback = apps.get_model("warehouse", "FactFeedback")
    StudentFeedback = apps.get_model("system", "StudentFeedback")
    linked = FactFeedback.objects.exclude(source_feedback_id=None).values("source_feedback_id")
    unlinked = defaultdict(list)
    for pk, comments, timestamp in StudentFeedback.objects.exclude(pk__in=linked).order_by("pk").values_list("pk", "comments", "timestamp"):
        unlinked[comments, timestamp].append(pk)
    facts = []
    for fact in FactFeedback.objects.filter(source_feedback_id=None).order_by("pk"):
        matches = unlinked.get((fact.comments, fact.timestamp))
        if matches:
            fact.source_feedback_id = matches.pop(0)
            facts.append(fact)
    FactFeedback.objects.bulk_update(facts, ["source_feedback_id"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("system", "0001_initial"),
        ("warehouse", "0002_factfeedback_source_feedback_id"),
    ]

    operations = [
        migrations.RunPython(link_existing_facts, migrations.RunPython.noop),
    ]
