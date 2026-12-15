from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.core.exceptions import ValidationError
from django.db import models
from django.dispatch import receiver
from django.utils import timezone
from django.utils.dates import MONTHS

class Service(models.Model):
    serviceID = models.AutoField(primary_key=True)
    serviceName = models.CharField(max_length=100)

    def __str__(self):
        return self.serviceName

class Department(models.Model):
    departmentID = models.AutoField(primary_key=True)
    departmentName = models.CharField(max_length=100)

    def __str__(self):
        return self.departmentName

class Sentiment(models.Model):
    sentimentID = models.AutoField(primary_key=True)
    sentimentName = models.CharField(max_length=100)

    def __str__(self):
        return self.sentimentName

class Program(models.Model):
    programID = models.AutoField(primary_key=True)
    programName = models.CharField(max_length=100)
    department = models.ForeignKey(Department, on_delete=models.PROTECT)

    def __str__(self):
        return self.programName

class Student(models.Model):
    studentID = models.CharField(max_length=10, primary_key=True)
    studentName = models.CharField(max_length=100)
    program = models.ForeignKey(Program, on_delete=models.PROTECT, null=True)
    email = models.EmailField(unique=True, null=True)

    def __str__(self):
        return self.studentName

class StudentFeedback(models.Model):
    feedbackID = models.AutoField(primary_key=True)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, to_field='studentID', null=True, blank=True)
    guest_id = models.CharField(max_length=50, null=True, blank=True)
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    sentiment = models.ForeignKey(Sentiment, on_delete=models.PROTECT, null=True, blank=True)
    comments = models.TextField()
    timestamp = models.DateTimeField(default=timezone.now)

    def __str__(self):
        student_name = self.student.studentName if self.student else "No Student"
        service_name = self.service.serviceName if self.service else "No Service"
        sentiment_name = self.sentiment.sentimentName if self.sentiment else "No Sentiment"
        return f"{student_name} - {service_name} - {sentiment_name}"

class StudentActivityLog(models.Model):
    ACTIVITY_CHOICES = [
        ('StudentLoggedIn', 'Student logged in'),
        ('StudentLoggedOut', 'Student logged out'),
        ('StudentProvidedFeedback', 'Student provided feedback'),
        ('ProfileUpdated', 'Profile updated'),
        ('PasswordChanged', 'Password changed'),
	    ('AccountCreated', 'Account created'),
    ]

    logID = models.AutoField(primary_key=True)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, to_field='studentID')
    activity_type = models.CharField(max_length=40, choices=ACTIVITY_CHOICES)
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Student Activity Log'
        verbose_name_plural = 'Student Activity Logs'

    def __str__(self):
        return f"Student {self.student} {str(self.activity_type).lower()} at {self.timestamp}"


def validate_unused_email(email, username):
    if (
        User.objects.filter(email__iexact=email).exclude(username=username).exists()
        or Student.objects.filter(email__iexact=email).exclude(studentID=username).exists()
    ):
        raise ValidationError("This email is already used by another account.")


def log_activity(user, activity_type):
    if user is None:
        return
    student = Student.objects.filter(studentID=user.username).first()
    if student:
        StudentActivityLog.objects.create(student=student, activity_type=activity_type)


@receiver(user_logged_in)
def log_login(sender, user, **kwargs):
    log_activity(user, "StudentLoggedIn")


@receiver(user_logged_out)
def log_logout(sender, user, **kwargs):
    log_activity(user, "StudentLoggedOut")


class Semester(models.Model):
    class Term(models.IntegerChoices):
        FIRST = 1, "1st Semester"
        SECOND = 2, "2nd Semester"

    term = models.PositiveSmallIntegerField(choices=Term.choices, unique=True)
    start_month = models.PositiveSmallIntegerField(choices=MONTHS)
    end_month = models.PositiveSmallIntegerField(choices=MONTHS)

    class Meta:
        ordering = ["term"]

    def __str__(self):
        return f"{self.get_term_display()} ({self.get_start_month_display()}\u2013{self.get_end_month_display()})"

    def months(self):
        if self.start_month <= self.end_month:
            return list(range(self.start_month, self.end_month + 1))
        return list(range(self.start_month, 13)) + list(range(1, self.end_month + 1))

    def clean(self):
        for other in Semester.objects.exclude(pk=self.pk):
            if set(self.months()) & set(other.months()):
                raise ValidationError(f"These months overlap the {other.get_term_display()}.")


SEMESTER_TERMS = {str(term) for term in Semester.Term.values}


def in_semester(queryset, term):
    semester = Semester.objects.filter(term=term).first()
    return queryset.filter(timestamp__month__in=semester.months()) if semester else queryset.none()
