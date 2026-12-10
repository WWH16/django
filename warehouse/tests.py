from importlib import import_module
from unittest import mock

from django.apps import apps
from django.test import TestCase
from django.utils import timezone

from system.models import Service, StudentFeedback
from warehouse import tasks
from warehouse.models import FactFeedback

link_existing_facts = import_module("warehouse.migrations.0003_link_existing_facts").link_existing_facts


class StubPipeline:
    def predict(self, comments):
        return [1] * len(comments)


class LoadFeedbackTests(TestCase):
    def test_identical_feedback_rows_each_get_one_fact(self):
        service = Service.objects.create(serviceName="Library")
        when = timezone.now()
        feedback = [StudentFeedback.objects.create(service=service, comments="Great", timestamp=when) for _ in range(2)]

        with mock.patch.object(tasks, "sentiment_pipeline", return_value=StubPipeline()):
            self.assertEqual(tasks.run_feedback_to_warehouse_task(), 2)
            self.assertEqual(tasks.run_feedback_to_warehouse_task(), 0)

        self.assertCountEqual(
            FactFeedback.objects.values_list("source_feedback_id", flat=True), [fb.pk for fb in feedback]
        )


class LinkExistingFactsTests(TestCase):
    def test_each_feedback_links_to_at_most_one_fact(self):
        service = Service.objects.create(serviceName="Clinic")
        when = timezone.now()
        feedback = [StudentFeedback.objects.create(service=service, comments="Slow", timestamp=when) for _ in range(2)]
        for _ in range(3):
            FactFeedback.objects.create(comments="Slow", timestamp=when)
        FactFeedback.objects.create(comments="Other", timestamp=when)

        link_existing_facts(apps, None)
        link_existing_facts(apps, None)

        linked = FactFeedback.objects.exclude(source_feedback_id=None)
        self.assertCountEqual(linked.values_list("source_feedback_id", flat=True), [fb.pk for fb in feedback])
        self.assertEqual(FactFeedback.objects.filter(source_feedback_id=None).count(), 2)
