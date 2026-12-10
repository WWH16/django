from celery import shared_task
from system.models import Student, StudentFeedback
from warehouse.models import DimStudent, FactFeedback, DimService, DimSentiment
from django.db import transaction
from django.conf import settings
import datetime
import os
from joblib import load
from wordcloud import WordCloud

# -------------------------
# 0️⃣ Load local SVM + TFIDF pipeline
# Its "preprocess" step (warehouse.text_preprocessor.TextPreprocessor, stopwords included) cleans the text.
# -------------------------
MODEL_PATH = os.path.join(settings.BASE_DIR, "warehouse", "model", "sentiment_pipeline.pkl")
svm_pipeline = load(MODEL_PATH)
print(f"SVM + TFIDF pipeline loaded from {MODEL_PATH}")

# Map model predictions to labels
SENTIMENT_LABELS = {
    1: "Positive",
    2: "Neutral",
    3: "Negative"
}

def get_sentiment_label(text):
    """Predict sentiment using the local SVM pipeline."""
    try:
        pred = svm_pipeline.predict([text])[0]
        return SENTIMENT_LABELS.get(pred, "Unknown")
    except Exception as e:
        print(f"Error predicting sentiment for '{text[:50]}...': {e}")
        return "Unknown"


# -------------------------
# 1️⃣ Sync new students
# -------------------------
def sync_students_task():
    existing_ids = set(DimStudent.objects.values_list('student_id', flat=True))
    new_students = Student.objects.exclude(studentID__in=existing_ids)

    dim_students = []
    for s in new_students:
        dim_students.append(
            DimStudent(
                student_id=s.studentID,
                student_name=s.studentName,
                program_id=s.program.programID if s.program else None,
                program_name=s.program.programName if s.program else None,
                department_id=s.program.department.departmentID if s.program and s.program.department else None,
                department_name=s.program.department.departmentName if s.program and s.program.department else None,
            )
        )

    if dim_students:
        with transaction.atomic():
            DimStudent.objects.bulk_create(dim_students)

    return f"Synced {len(dim_students)} new students."

# -------------------------
# 2️⃣ Process Student Feedback
# -------------------------
def run_feedback_to_warehouse_task():
    processed_comments = set(FactFeedback.objects.values_list('comments', flat=True))
    new_feedbacks = StudentFeedback.objects.exclude(comments__in=processed_comments)

    if not new_feedbacks.exists():
        return "No new feedback to process."

    feedback_objs = []
    dim_sentiments_cache = {}
    dim_services_cache = {}
    dim_students_cache = {s.student_id: s for s in DimStudent.objects.all()}

    for fb in new_feedbacks:
        sentiment_label = get_sentiment_label(fb.comments)
        if sentiment_label not in dim_sentiments_cache:
            dim_sentiments_cache[sentiment_label] = DimSentiment.objects.get_or_create(label=sentiment_label)[0]

        service_name = fb.service.serviceName
        if service_name not in dim_services_cache:
            dim_services_cache[service_name] = DimService.objects.get_or_create(service_name=service_name)[0]

        feedback_objs.append(
            FactFeedback(
                student=dim_students_cache.get(fb.student.studentID) if fb.student else None,
                service=dim_services_cache[service_name],
                sentiment=dim_sentiments_cache[sentiment_label],
                timestamp=fb.timestamp,
                comments=fb.comments,
                comment_length=len(fb.comments)
            )
        )

    with transaction.atomic():
        FactFeedback.objects.bulk_create(feedback_objs)

    return f"Processed {len(feedback_objs)} feedback entries into warehouse."

# -------------------------
# 3️⃣ Chain tasks
# -------------------------
@shared_task
def Process_all_Data(*args, **kwargs):
    student_result = sync_students_task()
    print(student_result)

    feedback_result = run_feedback_to_warehouse_task()
    print(feedback_result)

    # Regenerate the WordCloud only when there is new feedback
    if "No new feedback" not in feedback_result:
        generate_feedback_wordcloud_task.delay()
        print("WordCloud generation task dispatched.")
    else:
        print("No new feedback. Skipping WordCloud generation.")

    return "Sync + feedback + wordclouds processed."


# -------------------------
# 4️⃣ WordCloud tasks
# -------------------------
def generate_wordcloud(text_list, filename):
    if not text_list:
        return None
    text = " ".join(text_list)
    wordcloud = WordCloud(width=800, height=400, background_color="white", colormap="Greens").generate(text)
    output_dir = os.path.join(settings.MEDIA_ROOT, "wordclouds")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, filename)
    wordcloud.to_file(output_path)
    print(f"WordCloud saved at {output_path}")
    return os.path.join(settings.MEDIA_URL, "wordclouds", filename).replace("\\", "/")

@shared_task
def generate_feedback_wordcloud_task():
    all_comments = [fb.comments for fb in StudentFeedback.objects.all() if fb.comments]
    if not all_comments:
        return "No feedback to generate WordCloud."
    cleaned_comments = svm_pipeline.named_steps["preprocess"].transform(all_comments)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"feedback_wordcloud_{timestamp}.png"
    return generate_wordcloud(cleaned_comments, filename)
