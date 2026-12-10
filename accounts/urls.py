from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView
from . import views

urlpatterns = [
    path('login_student/', views.StudentLoginView.as_view(), name='login_student'),
    path('signup/', views.register_view, name='register'),
    path('logout/', auth_views.LogoutView.as_view(next_page='select'), name='logout'),
    path('select/', TemplateView.as_view(template_name='accounts/select.html'), name='select'),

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
