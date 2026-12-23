from django import forms
from django.contrib.auth.models import User

from system.models import Service, StudentFeedback, validate_unused_email


class CommentField(forms.CharField):
    def to_python(self, value):
        return super().to_python(value).replace("\r\n", "\n")


class FeedbackForm(forms.ModelForm):
    service = forms.ModelChoiceField(
        queryset=Service.objects.order_by("serviceName"),
        empty_label="Select a service",
        widget=forms.Select(attrs={"class": "form-select feedback-input"}),
    )
    comments = CommentField(max_length=2000, widget=forms.Textarea(attrs={
        "class": "form-control feedback-input feedback-textarea",
        "rows": 4,
        "placeholder": "Describe your experience, what went well, and what can be improved.",
    }))
    anonymous = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))

    class Meta:
        model = StudentFeedback
        fields = ["service", "comments"]


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ["first_name", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if "email" in self.changed_data:
            validate_unused_email(email, self.instance.username)
        return email
