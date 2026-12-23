import uuid

from django.contrib import messages
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.views import LoginView, PasswordResetConfirmView
from django.db import transaction
from django.shortcuts import redirect, render

from system.models import Student, StudentActivityLog, log_activity, within_limit
from .forms import RegisterForm, StudentLoginForm


class StudentLoginView(LoginView):
    template_name = "accounts/login_student.html"
    form_class = StudentLoginForm
    next_page = "give_feedback"
    redirect_authenticated_user = True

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
            student.user = user
            student.save(update_fields=["program", "email", "user"])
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
    if request.user.is_authenticated or "guest_id" not in request.session:
        if not within_limit("guest-count", GUESTS_PER_HOUR):
            messages.error(request, "Too many guests right now. Please log in or try again later.")
            return redirect("select")
        auth_logout(request)
        request.session["guest_id"] = f"guest_{uuid.uuid4().hex[:8]}"
        messages.success(request, "You are now in Guest Mode.", extra_tags="Guest Mode")
    return redirect("give_feedback")
