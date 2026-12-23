import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, PasswordResetConfirmView
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from system.models import Student, StudentActivityLog, log_activity
from .forms import RegisterForm, StudentLoginForm


class StudentLoginView(LoginView):
    template_name = "accounts/login_student.html"
    form_class = StudentLoginForm
    next_page = "give_feedback"

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated and not user.is_staff and not user.username.startswith("guest_"):
            return redirect("give_feedback")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        user = form.get_user()
        self.request.session.set_expiry(60 * 60 * 24 * 30 if form.cleaned_data["remember_me"] else 0)
        messages.success(self.request, f"Welcome, {user.first_name or user.username}!", extra_tags="login")
        return response


def register_view(request):
    form = RegisterForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            user = form.save()
            student, _ = Student.objects.get_or_create(
                studentID=user.username, defaults={"studentName": user.first_name}
            )
            student.program = student.program or form.cleaned_data["program"]
            student.email = student.email or user.email
            student.save(update_fields=["program", "email"])
            StudentActivityLog.objects.create(student=student, activity_type=StudentActivityLog.Activity.ACCOUNT_CREATED)
        messages.success(request, "Student account created successfully! You can now login.")
        return redirect("login_student")
    return render(request, "accounts/register.html", {"form": form})


class ResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/email/password_reset_confirm.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(form.user, StudentActivityLog.Activity.PASSWORD_CHANGED)
        return response


GUESTS_PER_HOUR = 500


def guest_login(request):
    if request.method != "POST":
        return redirect("select")
    if request.user.username.startswith("guest_"):
        return redirect("give_feedback")
    guests = User.objects.filter(username__startswith="guest_")
    if guests.filter(date_joined__gte=timezone.now() - timedelta(hours=1)).count() >= GUESTS_PER_HOUR:
        messages.error(request, "Too many guests right now. Please log in or try again later.")
        return redirect("select")
    expired = timezone.now() - timedelta(seconds=settings.SESSION_COOKIE_AGE)
    guests.filter(is_staff=False, date_joined__lt=expired).exclude(
        username__in=Student.objects.values("studentID")
    ).delete()
    guest_user = User.objects.create_user(
        username=f"guest_{uuid.uuid4().hex[:8]}",
        password=None,
    )
    auth_login(request, guest_user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, "You are now in Guest Mode.", extra_tags="Guest Mode")
    return redirect("give_feedback")
