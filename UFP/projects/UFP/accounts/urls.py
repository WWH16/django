from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from . import views

urlpatterns = [
    path('login_student/', views.login_student_view, name='login_student'),
    path('signup/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('select/', views.select_view, name='select'),

    # Password reset: Django's built-in views with our templates
    path('password_reset_form/', auth_views.PasswordResetView.as_view(
        template_name='accounts/email/password_reset_form.html',
        email_template_name='accounts/email/password_reset_email.txt',
        html_email_template_name='accounts/email/password_reset_email.html',
        subject_template_name='accounts/email/password_reset_subject.txt',
        success_url=reverse_lazy('password_reset_sent'),
    ), name='password_reset_form_view'),
    path('password_reset_sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/email/password_reset_done.html',
    ), name='password_reset_sent'),
    path('reset/<uidb64>/<token>/', views.ResetConfirmView.as_view(), name='reset_password_confirm_view'),
    path('password-reset/complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/email/password_reset_complete.html',
    ), name='password_reset_complete'),

    path('get-programs/<int:department_id>/', views.get_programs_by_department, name='get_programs_by_department'),
    path("guest-login/", views.guest_login, name="guest_login"),
]
