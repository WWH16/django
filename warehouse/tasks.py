from functools import cache
from pathlib import Path

import matplotlib
from celery import shared_task
from celery.utils.log import get_task_logger
from django.conf import settings
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Value
from django.db.models.functions import Coalesce
from joblib import load
from wordcloud import WordCloud

from system.models import Service, Student, StudentFeedback
from warehouse.models import WORDCLOUD_PATH, DimSentiment, DimService, DimStudent, FactFeedback

logger = get_task_logger(__name__)

MODEL_PATH = Path(settings.BASE_DIR, "warehouse", "model", "sentiment_pipeline.pkl")

SENTIMENT_LABELS = {
    1: "Positive",
    2: "Neutral",
    3: "Negative"
}


@cache
def sentiment_pipeline():
    pipeline = load(MODEL_PATH)
    logger.info("SVM + TFIDF pipeline loaded from %s", MODEL_PATH)
    return pipeline


def sync_students_task():
    rows = Student.objects.values(
        "program_id",
        student_id=F("studentID"),
        student_name=F("studentName"),
        program_name=F("program__programName"),
        department_id=F("program__department__departmentID"),
        department_name=F("program__department__departmentName"),
    )
    students = DimStudent.objects.bulk_create(
        [DimStudent(**row) for row in rows],
        update_conflicts=True,
        unique_fields=["student_id"],
        update_fields=["student_name", "program_id", "program_name", "department_id", "department_name"],
    )
    return f"Synced {len(students)} students."


def sync_services():
    DimService.objects.bulk_create(
        [DimService(source_service_id=s.pk, service_name=s.serviceName) for s in Service.objects.all()],
        update_conflicts=True,
        unique_fields=["source_service_id"],
        update_fields=["service_name"],
    )
    return DimService.objects.exclude(source_service_id=None).in_bulk(field_name="source_service_id")


def remove_outdated_facts():
    unchanged = StudentFeedback.objects.annotate(student_key=Coalesce("student_id", Value(""))).filter(
        pk=OuterRef("source_feedback_id"),
        service_id=OuterRef("service__source_service_id"),
        student_key=Coalesce(OuterRef("student_id"), Value("")),
        comments=OuterRef("comments"),
        timestamp=OuterRef("timestamp"),
    )
    return FactFeedback.objects.exclude(source_feedback_id=None).exclude(Exists(unchanged)).delete()[0]


@transaction.atomic
def run_feedback_to_warehouse_task():
    services = sync_services()
    removed = remove_outdated_facts()
    loaded = FactFeedback.objects.filter(source_feedback_id=OuterRef("pk"))
    new_feedbacks = list(StudentFeedback.objects.filter(~Exists(loaded)))
    if not new_feedbacks:
        return removed

    predictions = sentiment_pipeline().predict([fb.comments for fb in new_feedbacks])
    labels = [SENTIMENT_LABELS.get(prediction, "Unknown") for prediction in predictions]
    DimSentiment.objects.bulk_create([DimSentiment(label=label) for label in set(labels)], ignore_conflicts=True)
    sentiments = DimSentiment.objects.in_bulk(set(labels), field_name="label")
    students = {s.student_id: s for s in DimStudent.objects.all()}
    facts = [
        FactFeedback(
            source_feedback_id=fb.pk,
            student=students.get(fb.student_id),
            service=services.get(fb.service_id),
            sentiment=sentiments[label],
            timestamp=fb.timestamp,
            comments=fb.comments,
            comment_length=len(fb.comments),
        )
        for fb, label in zip(new_feedbacks, labels)
    ]

    FactFeedback.objects.bulk_create(facts, ignore_conflicts=True)
    return removed + len(facts)


@shared_task
def Process_all_Data(*args, **kwargs):
    logger.info(sync_students_task())
    changes = run_feedback_to_warehouse_task()
    logger.info("Applied %s feedback changes to the warehouse.", changes)

    if changes:
        generate_feedback_wordcloud_task.delay()
        logger.info("WordCloud generation task dispatched.")

    return "Sync + feedback + wordclouds processed."


def word_color(word, font_size, **kwargs):
    """The same picture is shown in light and dark mode, so these colors are readable on both."""
    return "#3b82f6" if font_size >= 36 else "#6b7c94"


@shared_task
def generate_feedback_wordcloud_task():
    comments = list(StudentFeedback.objects.exclude(comments="").values_list("comments", flat=True))
    if not comments:
        return "No feedback to generate WordCloud."
    text = " ".join(sentiment_pipeline().named_steps["preprocess"].transform(comments))
    path = Path(settings.MEDIA_ROOT, WORDCLOUD_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    WordCloud(
        width=800,
        height=400,
        scale=2,
        mode="RGBA",
        background_color=None,
        color_func=word_color,
        font_path=str(Path(matplotlib.get_data_path(), "fonts/ttf/DejaVuSans-Bold.ttf")),
        prefer_horizontal=1,
        min_font_size=16,
        max_font_size=64,
        margin=8,
    ).generate(text).to_file(path)
    logger.info("WordCloud saved at %s", path)
    return str(path)
