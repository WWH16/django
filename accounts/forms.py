from itertools import groupby

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, UserCreationForm, UsernameField
from django.core.cache import cache
from django_recaptcha.fields import ReCaptchaField
from django_recaptcha.widgets import ReCaptchaV3

from system.models import Program, validate_unused_email


class StudentLoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Invalid student ID or password.",
    }
    username = UsernameField(label="Student ID", widget=forms.TextInput(attrs={"autofocus": True}))
    remember_me = forms.BooleanField(required=False)
    captcha = ReCaptchaField(widget=ReCaptchaV3)

    def clean(self):
        if self.has_error("captcha"):
            return self.cleaned_data
        return super().clean()

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.is_staff:
            raise self.get_invalid_login_error()


class StudentPasswordResetForm(PasswordResetForm):
    captcha = ReCaptchaField(widget=ReCaptchaV3)

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email, **kwargs):
        if cache.add(f"password-reset:{to_email.lower()}", True, 15 * 60):
            super().send_mail(subject_template_name, email_template_name, context, from_email, to_email, **kwargs)


class RegisterForm(UserCreationForm):
    username = UsernameField(max_length=8, label="Student ID")
    first_name = forms.CharField(max_length=150, label="Full Name")
    email = forms.EmailField()
    program = forms.ModelChoiceField(queryset=Program.objects.all())
    captcha = ReCaptchaField(widget=ReCaptchaV3)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "first_name", "email")

    def clean_username(self):
        if self.cleaned_data["username"].lower().startswith("guest_"):
            raise forms.ValidationError("Student IDs cannot start with guest_.")
        return super().clean_username()

    def clean_email(self):
        email = self.cleaned_data["email"]
        validate_unused_email(email, self.cleaned_data.get("username"))
        return email

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        programs = Program.objects.select_related("department").order_by("department__departmentName", "programName")
        self.fields["program"].choices = [
            ("", "Select Program"),
            *(
                (department, [(program.pk, program.programName) for program in group])
                for department, group in groupby(programs, lambda program: program.department.departmentName)
            ),
        ]
