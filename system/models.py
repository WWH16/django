from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db import models
from django.dispatch import receiver
from django.utils import timezone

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
    department = models.ForeignKey(Department, on_delete=models.CASCADE)

    def __str__(self):
        return self.programName

class Student(models.Model):
    studentID = models.CharField(max_length=10, primary_key=True)
    studentName = models.CharField(max_length=100)
    program = models.ForeignKey(Program, on_delete=models.CASCADE, null=True)
    email = models.EmailField(unique=True, null=True)

    def __str__(self):
        return self.studentName

class StudentFeedback(models.Model):
    feedbackID = models.AutoField(primary_key=True)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, to_field='studentID', null=True, blank=True)
    guest_id = models.CharField(max_length=50, null=True, blank=True)
    service = models.ForeignKey(Service, on_delete=models.CASCADE)
    sentiment = models.ForeignKey(Sentiment, on_delete=models.CASCADE, null=True, blank=True)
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


SEMESTER_MONTHS = {"1": (8, 12), "2": (1, 5)}


def in_semester(queryset, semester):
    start, end = SEMESTER_MONTHS[semester]
    return queryset.filter(timestamp__month__gte=start, timestamp__month__lte=end)
