from django import forms
from django.contrib.auth.models import User

from system.models import StudentFeedback, validate_unused_email


class CommentField(forms.CharField):
    def to_python(self, value):
        return super().to_python(value).replace("\r\n", "\n")


class FeedbackForm(forms.ModelForm):
    comments = CommentField(max_length=2000)
    anonymous = forms.BooleanField(required=False)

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
