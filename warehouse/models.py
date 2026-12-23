from django.db import models

WORDCLOUD_PATH = "wordclouds/feedback_wordcloud.png"

class DimStudent(models.Model):
    student_id = models.CharField(max_length=50, primary_key=True)
    student_name = models.CharField(max_length=100, blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)
    program_name = models.CharField(max_length=100, blank=True, null=True)  
    department_id = models.IntegerField(blank=True, null=True)
    department_name = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        db_table = 'warehouse"."dim_student'

    def __str__(self):
        return self.student_name or self.student_id


class DimService(models.Model):
    service_id = models.AutoField(primary_key=True)
    source_service_id = models.IntegerField(unique=True, null=True, blank=True)
    service_name = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        db_table = 'warehouse"."dim_service'

    def __str__(self):
        return self.service_name


class DimSentiment(models.Model):
    sentiment_id = models.AutoField(primary_key=True)
    label = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        db_table = 'warehouse"."dim_sentiment'
        constraints = [models.UniqueConstraint(fields=["label"], name="dim_sentiment_label_unique")]

    def __str__(self):
        return self.label


class FactFeedback(models.Model):
    feedback_id = models.AutoField(primary_key=True)
    source_feedback_id = models.IntegerField(unique=True, null=True, blank=True)
    student = models.ForeignKey(DimStudent, on_delete=models.SET_NULL, null=True, db_column='student_id')
    service = models.ForeignKey(DimService, on_delete=models.SET_NULL, null=True, db_column='service_id')
    sentiment = models.ForeignKey(DimSentiment, on_delete=models.SET_NULL, null=True, db_column='sentiment_id')
    timestamp = models.DateTimeField()
    comment_length = models.IntegerField(blank=True, null=True)
    comments = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'warehouse"."fact_feedback'

    def __str__(self):
        return str(self.feedback_id)