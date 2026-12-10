from django.urls import path
from . import views

urlpatterns = [
    path('osas-sentiment-dashboard/', views.osas_sentiment_dashboard, name='osas_sentiment_dashboard'),
    path('recent-osas-feedback/', views.recent_osas_feedback, name='recent-osas-feedback'),
    path('service-feedback-by-semester/', views.service_feedback_by_semester, name='service_feedback_by_semester'),
]
