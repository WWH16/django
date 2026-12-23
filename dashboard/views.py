from pathlib import Path

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.response import TemplateResponse
from django.utils.timezone import localtime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_celery_results.models import TaskResult

from system.models import Semester, Service, Student, StudentActivityLog, StudentFeedback, log_activity
from warehouse.models import WORDCLOUD_PATH, FactFeedback

from .forms import FeedbackForm, ProfileForm


FEEDBACK_PER_HOUR = 20


def within_feedback_limit(user):
    key = f"feedback-count:{user.pk}"
    cache.add(key, 0, 60 * 60)
    return cache.incr(key) <= FEEDBACK_PER_HOUR


def student_required(view):
    return never_cache(login_required(view, login_url="login_student"))


@student_required
def my_feedback(request):
    feedback = StudentFeedback.objects.filter(student=request.user.username).order_by('-timestamp', '-pk')
    return render(request, 'studentDashboard/my_feedback.html', {
        'page': Paginator(feedback.select_related('service'), 20).get_page(request.GET.get('page')),
        'latest': feedback.first(),
    })

@student_required
def profile(request):
    student = Student.objects.filter(studentID=request.user.username).first()
    return render(request, 'studentDashboard/profile.html', {
        'student': student,
        'user_email': request.user.email or getattr(student, 'email', ''),
        'feedback_count': student.studentfeedback_set.count() if student else 0,
    })


@student_required
def give_feedback(request):
    is_guest = request.user.username.startswith("guest_")
    student = None if is_guest else Student.objects.filter(studentID=request.user.username).first()
    form = FeedbackForm(request.POST or None)

    if form.errors:
        messages.error(request, "Please choose a service and write feedback of up to 2,000 characters.")
    elif form.is_bound and not within_feedback_limit(request.user):
        messages.error(request, "You have sent a lot of feedback. Please try again in an hour.")
    elif form.is_bound:
        anonymous = form.cleaned_data["anonymous"]
        feedback = form.save(commit=False)
        feedback.student = None if anonymous else student
        feedback.guest_id = request.user.username if is_guest else None
        feedback.save()
        if feedback.student:
            StudentActivityLog.objects.create(student=student, activity_type=StudentActivityLog.Activity.GAVE_FEEDBACK)
        messages.success(request, "Thank you for your feedback!")
        return redirect("give_feedback")

    return render(request, "studentDashboard/feedback_form.html", {
        "form": form,
        "services": Service.objects.order_by("serviceName"),
    })


@login_required
@require_POST
def edit_student_profile(request):
    form = ProfileForm(request.POST, instance=request.user)
    if not form.is_valid():
        messages.error(request, " ".join(error for errors in form.errors.values() for error in errors))
    elif not form.has_changed():
        messages.info(request, "No changes to update.")
    else:
        with transaction.atomic():
            user = form.save()
            columns = {"first_name": "studentName", "email": "email"}
            Student.objects.filter(studentID=user.username).update(**{columns[f]: getattr(user, f) for f in form.changed_data})
        log_activity(user, StudentActivityLog.Activity.PROFILE_UPDATED)
        messages.success(request, "Profile updated.")
    return redirect("profile")


@staff_member_required
def admin_osas_services(request):
    wordcloud = Path(settings.MEDIA_ROOT, WORDCLOUD_PATH)
    wc_url = f"{settings.MEDIA_URL}{WORDCLOUD_PATH}?v={int(wordcloud.stat().st_mtime)}" if wordcloud.exists() else None

    last_task = TaskResult.objects.filter(
        task_name__icontains='Process_all_Data',
        status='SUCCESS'
    ).order_by('-date_done').first()

    context = {
        **admin.site.each_context(request),
        "title": "OSAS Services Dashboard",
        "osas_wordcloud_url": wc_url,
        "feedback_years": FactFeedback.objects.datetimes("timestamp", "year", order="DESC"),
        "semesters": Semester.objects.all(),
        "last_processed": localtime(last_task.date_done) if last_task else None,
    }

    return TemplateResponse(request, 'admin/osas_services.html', context)


@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            log_activity(user, StudentActivityLog.Activity.PASSWORD_CHANGED)
            messages.success(request, 'Your password was changed successfully.')
            return redirect('profile')
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)

    return render(request, 'studentDashboard/change_password.html')
