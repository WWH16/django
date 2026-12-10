from django import forms
from django.contrib.auth.models import User

from system.models import Student, StudentFeedback


class FeedbackForm(forms.ModelForm):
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
        if Student.objects.filter(email__iexact=email).exclude(studentID=self.instance.username).exists():
            raise forms.ValidationError("This email is already used by another student.")
        return email
