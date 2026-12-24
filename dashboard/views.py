from pathlib import Path

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView, redirect_to_login
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.utils.timezone import localtime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_celery_results.models import TaskResult
from unfold.widgets import UnfoldAdminSelectWidget

from system.models import Semester, Student, StudentActivityLog, StudentFeedback, log_activity, within_limit
from warehouse.models import WORDCLOUD_PATH, DimService, FactFeedback

from .forms import FeedbackForm, ProfileForm


FEEDBACK_PER_HOUR = 20


def student_required(view):
    return never_cache(login_required(view, login_url="login_student"))


@student_required
def my_feedback(request):
    feedback = StudentFeedback.objects.filter(student__user=request.user).order_by('-timestamp', '-pk')
    return render(request, 'studentDashboard/my_feedback.html', {
        'page': Paginator(feedback.select_related('service'), 20).get_page(request.GET.get('page')),
        'latest': feedback.first(),
    })

@student_required
def profile(request):
    student = Student.objects.filter(user=request.user).first()
    return render(request, 'studentDashboard/profile.html', {
        'student': student,
        'user_email': request.user.email or getattr(student, 'email', ''),
        'feedback_count': student.studentfeedback_set.count() if student else 0,
    })


@never_cache
def give_feedback(request):
    guest_id = None if request.user.is_authenticated else request.session.get("guest_id")
    if not (request.user.is_authenticated or guest_id):
        return redirect_to_login(request.get_full_path(), "login_student")
    student = None if guest_id else Student.objects.filter(user=request.user).first()
    form = FeedbackForm(request.POST or None)

    if form.errors:
        messages.error(request, "Please choose a service and write feedback of up to 2,000 characters.")
    elif form.is_bound and not within_limit(f"feedback-count:{request.user.pk or guest_id}", FEEDBACK_PER_HOUR):
        messages.error(request, "You have sent a lot of feedback. Please try again in an hour.")
    elif form.is_bound:
        anonymous = form.cleaned_data["anonymous"]
        feedback = form.save(commit=False)
        feedback.student = None if anonymous else student
        feedback.guest_id = guest_id
        feedback.save()
        if feedback.student:
            StudentActivityLog.objects.create(student=student, activity_type=StudentActivityLog.Activity.GAVE_FEEDBACK)
        messages.success(request, "Thank you for your feedback!")
        return redirect("give_feedback")

    return render(request, "studentDashboard/feedback_form.html", {"form": form})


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
            Student.objects.filter(user=user).update(**{columns[f]: getattr(user, f) for f in form.changed_data})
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
    service_names = DimService.objects.order_by("service_name").values_list("service_name", flat=True).distinct()
    years = FactFeedback.objects.datetimes("timestamp", "year", order="DESC")

    context = {
        **admin.site.each_context(request),
        "title": "OSAS Services Dashboard",
        "osas_wordcloud_url": wc_url,
        "year_select": UnfoldAdminSelectWidget(
            {"aria-label": "Year"}, [("", "All Time"), *((d.year, d.year) for d in years)]
        ).render("year", ""),
        "semester_select": UnfoldAdminSelectWidget(
            {"aria-label": "Semester"}, [("", "All Semesters"), *((s.term, s) for s in Semester.objects.all())]
        ).render("semester", ""),
        "last_processed": localtime(last_task.date_done) if last_task else None,
        "service_names": [name or "Unknown" for name in service_names],
    }

    return TemplateResponse(request, 'admin/osas_services.html', context)


class ChangePasswordView(PasswordChangeView):
    template_name = "studentDashboard/change_password.html"
    success_url = reverse_lazy("profile")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, StudentActivityLog.Activity.PASSWORD_CHANGED)
        messages.success(self.request, "Your password was changed successfully.")
        return response

    def form_invalid(self, form):
        for errors in form.errors.values():
            for error in errors:
                messages.error(self.request, error)
        return super().form_invalid(form)
