from functools import cache
from pathlib import Path

from celery import shared_task
from celery.utils.log import get_task_logger
from django.conf import settings
from django.db.models import Exists, F, OuterRef
from joblib import load
from wordcloud import WordCloud

from system.models import Student, StudentFeedback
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
    rows = Student.objects.exclude(studentID__in=DimStudent.objects.values("student_id")).values(
        "program_id",
        student_id=F("studentID"),
        student_name=F("studentName"),
        program_name=F("program__programName"),
        department_id=F("program__department__departmentID"),
        department_name=F("program__department__departmentName"),
    )
    created = DimStudent.objects.bulk_create((DimStudent(**row) for row in rows), ignore_conflicts=True)
    return f"Synced {len(created)} new students."


def run_feedback_to_warehouse_task():
    loaded = FactFeedback.objects.filter(source_feedback_id=OuterRef("pk"))
    new_feedbacks = list(StudentFeedback.objects.filter(~Exists(loaded)).select_related("service"))
    if not new_feedbacks:
        return 0

    predictions = sentiment_pipeline().predict([fb.comments for fb in new_feedbacks])
    students = {s.student_id: s for s in DimStudent.objects.all()}
    sentiments = {}
    services = {}
    facts = []
    for fb, prediction in zip(new_feedbacks, predictions):
        label = SENTIMENT_LABELS.get(prediction, "Unknown")
        if label not in sentiments:
            sentiments[label] = DimSentiment.objects.get_or_create(label=label)[0]
        name = fb.service.serviceName
        if name not in services:
            services[name] = DimService.objects.get_or_create(service_name=name)[0]
        facts.append(FactFeedback(
            source_feedback_id=fb.pk,
            student=students.get(fb.student_id),
            service=services[name],
            sentiment=sentiments[label],
            timestamp=fb.timestamp,
            comments=fb.comments,
            comment_length=len(fb.comments),
        ))

    FactFeedback.objects.bulk_create(facts, ignore_conflicts=True)
    return len(facts)


@shared_task
def Process_all_Data(*args, **kwargs):
    logger.info(sync_students_task())
    processed = run_feedback_to_warehouse_task()
    logger.info("Processed %s feedback entries into warehouse.", processed)

    if processed:
        generate_feedback_wordcloud_task.delay()
        logger.info("WordCloud generation task dispatched.")

    return "Sync + feedback + wordclouds processed."


@shared_task
def generate_feedback_wordcloud_task():
    comments = list(StudentFeedback.objects.exclude(comments="").values_list("comments", flat=True))
    if not comments:
        return "No feedback to generate WordCloud."
    text = " ".join(sentiment_pipeline().named_steps["preprocess"].transform(comments))
    path = Path(settings.MEDIA_ROOT, WORDCLOUD_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    WordCloud(width=800, height=400, background_color="white", colormap="Greens").generate(text).to_file(path)
    logger.info("WordCloud saved at %s", path)
    return str(path)
