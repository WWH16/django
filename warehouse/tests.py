from importlib import import_module
from tempfile import TemporaryDirectory
from unittest import mock

from django.apps import apps
from django.test import TestCase
from django.utils import timezone
from PIL import Image

from system.models import Service, Student, StudentFeedback
from warehouse import tasks
from warehouse.models import DimService, DimStudent, FactFeedback

link_existing_facts = import_module("warehouse.migrations.0003_link_existing_facts").link_existing_facts


class StubPipeline:
    def predict(self, comments):
        return [1] * len(comments)


class LoadFeedbackTests(TestCase):
    def setUp(self):
        patcher = mock.patch.object(tasks, "sentiment_pipeline", return_value=StubPipeline())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_identical_feedback_rows_each_get_one_fact(self):
        service = Service.objects.create(serviceName="Library")
        when = timezone.now()
        feedback = [StudentFeedback.objects.create(service=service, comments="Great", timestamp=when) for _ in range(2)]

        self.assertEqual(tasks.run_feedback_to_warehouse_task(), 2)
        self.assertEqual(tasks.run_feedback_to_warehouse_task(), 0)

        self.assertCountEqual(
            FactFeedback.objects.values_list("source_feedback_id", flat=True), [fb.pk for fb in feedback]
        )

    def test_edited_and_deleted_feedback_reach_the_warehouse(self):
        library, clinic = (Service.objects.create(serviceName=name) for name in ("Library", "Clinic"))
        edited, moved, deleted, untouched = (
            StudentFeedback.objects.create(service=library, comments=text)
            for text in ("Edited", "Moved", "Deleted", "Untouched")
        )
        manual = FactFeedback.objects.create(comments="Added by hand", timestamp=timezone.now())
        tasks.run_feedback_to_warehouse_task()
        untouched_fact = FactFeedback.objects.get(source_feedback_id=untouched.pk)

        StudentFeedback.objects.filter(pk=edited.pk).update(comments="New text")
        StudentFeedback.objects.filter(pk=moved.pk).update(service=clinic)
        deleted.delete()
        self.assertGreater(tasks.run_feedback_to_warehouse_task(), 0)
        self.assertEqual(tasks.run_feedback_to_warehouse_task(), 0)

        self.assertCountEqual(
            FactFeedback.objects.exclude(pk=manual.pk).values_list("comments", "comment_length", "service__service_name"),
            [("New text", 8, "Library"), ("Moved", 5, "Clinic"), ("Untouched", 9, "Library")],
        )
        self.assertTrue(FactFeedback.objects.filter(pk=manual.pk).exists())
        self.assertTrue(FactFeedback.objects.filter(pk=untouched_fact.pk).exists())

    def test_renamed_service_stays_one_service(self):
        service = Service.objects.create(serviceName="Library")
        StudentFeedback.objects.create(service=service, comments="Before")
        tasks.run_feedback_to_warehouse_task()
        Service.objects.update(serviceName="Main Library")
        StudentFeedback.objects.create(service=service, comments="After")
        tasks.run_feedback_to_warehouse_task()

        self.assertEqual(DimService.objects.get().service_name, "Main Library")
        self.assertEqual(FactFeedback.objects.filter(service__service_name="Main Library").count(), 2)

    def test_student_changes_reach_the_warehouse(self):
        student = Student.objects.create(studentID="22-0001", studentName="Ana")
        tasks.sync_students_task()
        Student.objects.filter(pk=student.pk).update(studentName="Ana Cruz")
        tasks.sync_students_task()
        self.assertEqual(DimStudent.objects.get().student_name, "Ana Cruz")


class WordCloudTests(TestCase):
    def test_picture_suits_the_page_in_light_and_dark_mode(self):
        StudentFeedback.objects.create(service=Service.objects.create(serviceName="Library"), comments="quiet library")
        pipeline = mock.Mock(named_steps={"preprocess": mock.Mock(transform=list)})

        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            with mock.patch.object(tasks, "sentiment_pipeline", return_value=pipeline):
                path = tasks.generate_feedback_wordcloud_task()
            with Image.open(path) as picture:
                width, height = picture.size
                transparency = picture.convert("RGBA").getchannel("A")

        self.assertEqual(width, 2 * height, "the page keeps a 2:1 space for the picture")
        self.assertEqual(transparency.getextrema(), (0, 255), "only the words may cover the card")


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
