from django.urls import path
from . import views


urlpatterns = [
    path('', views.give_feedback, name='give_feedback'),
    path('my-feedback/', views.my_feedback, name='my_feedback'),
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.edit_student_profile, name='edit_profile'),
    path('change-password/', views.ChangePasswordView.as_view(), name='change_password'),
]
