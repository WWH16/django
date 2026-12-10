import os

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.template.response import TemplateResponse
from django.utils.timezone import localtime
from django_celery_results.models import TaskResult

from system.models import Service, Student, StudentActivityLog, StudentFeedback

student_required = login_required(login_url="login_student")


@student_required
def my_feedback(request):
    feedback_list = StudentFeedback.objects.filter(student__studentID=request.user.username).order_by('-timestamp')
    return render(request, 'studentDashboard/my_feedback.html', {
        'feedback_list': feedback_list,
        'feedback_count': feedback_list.count(),
    })

@student_required
def profile(request):
    try:
        student = Student.objects.get(studentID=request.user.username)
        feedback_count = StudentFeedback.objects.filter(student=student).count()
        # Fallback: use student.email if user.email is empty
        user_email = request.user.email or student.email
        context = {
            'student': student,
            'user': request.user,
            'user_email': user_email,
            'feedback_count': feedback_count,
        }
    except Student.DoesNotExist:
        context = {
            'student': None,
            'user': request.user,
            'user_email': request.user.email,
            'feedback_count': 0,
        }
    return render(request, 'studentDashboard/profile.html', context)


@student_required
def give_feedback(request):
    services = Service.objects.all().order_by("serviceName")
    student = None
    is_guest = request.user.username.startswith("guest_")
    show_login_toast = request.session.pop("show_login_toast", False)

    # 🔹 Guest Notification Modal
    if is_guest and not request.session.get("guest_notified", False):
        messages.success(
            request,
            "You are now in Guest Mode.",
            extra_tags='Guest Mode'
        )
        request.session["guest_notified"] = True

    if not is_guest:
        student = Student.objects.filter(studentID=request.user.username).first()

    if request.method == "POST":
        service_id = request.POST.get("service")
        feedback_text = request.POST.get("feedback")
        is_anonymous = request.POST.get("anonymous") == "on"

        if not service_id or not feedback_text:
            messages.error(request, "Please fill in all required fields.")
            return render(request, "studentDashboard/feedback_form.html", {
                "services": services,
                "student": student,
                "show_login_toast": show_login_toast,
            })

        try:
            StudentFeedback.objects.create(
                student=student if student and not is_anonymous else None,
                guest_id=request.user.username if is_guest or is_anonymous else None,
                service=Service.objects.get(pk=service_id),
                comments=feedback_text,
            )

            if student and not is_anonymous:
                StudentActivityLog.objects.create(student=student, activity_type="StudentProvidedFeedback")

            messages.success(request, "Thank you for your feedback!")
            return redirect("give_feedback")

        except Service.DoesNotExist:
            messages.error(request, "Selected service does not exist.")
        except Exception as e:
            messages.error(request, f"Error submitting feedback: {str(e)}")

    return render(request, "studentDashboard/feedback_form.html", {
        "services": services,
        "student": student,
        "is_guest": is_guest,
        "show_login_toast": show_login_toast,
    })


@login_required
def edit_student_profile(request):
    if request.method != 'POST':
        return redirect('profile')

    user = request.user
    posted_first = (request.POST.get('first_name') or request.POST.get('fullname') or "").strip()
    posted_email = (request.POST.get('email') or "").strip()

    changes = []
    if posted_first and posted_first != (user.first_name or ""):
        user.first_name = posted_first
        changes.append("name")
    if posted_email and posted_email != (user.email or ""):
        user.email = posted_email
        changes.append("email")

    if changes:
        user.save()
        try:
            student = Student.objects.get(studentID=user.username)
            if "name" in changes:
                student.studentName = user.first_name
            if "email" in changes:
                student.email = user.email
            student.save()
            StudentActivityLog.objects.create(student=student, activity_type='ProfileUpdated')
        except Student.DoesNotExist:
            pass
        messages.success(request, f"Profile updated: {', '.join(changes)}.")
    else:
        messages.info(request, "No changes to update.")
    return redirect('profile')


@staff_member_required
def admin_osas_services(request):
    wc_folder = os.path.join(settings.MEDIA_ROOT, "wordclouds")
    latest_wc = None

    if os.path.exists(wc_folder):
        files = [f for f in os.listdir(wc_folder) if f.startswith("feedback_wordcloud")]
        if files:
            latest_wc = max(files, key=lambda f: os.path.getctime(os.path.join(wc_folder, f)))

    wc_url = os.path.join(settings.MEDIA_URL, "wordclouds", latest_wc).replace("\\", "/") if latest_wc else None

    last_task = TaskResult.objects.filter(
        task_name__icontains='Process_all_Data',
        status='SUCCESS'
    ).order_by('-date_done').first()

    context = {
        **admin.site.each_context(request),
        "title": "OSAS Services Dashboard",
        "osas_wordcloud_url": wc_url,
        "last_processed": localtime(last_task.date_done) if last_task else None,
    }

    return TemplateResponse(request, 'admin/osas_services.html', context)


@login_required
def change_password(request):
    if request.method == 'POST':
        old_password = request.POST.get('old_password')
        new_password1 = request.POST.get('new_password1')
        new_password2 = request.POST.get('new_password2')
        user = request.user

        if not user.check_password(old_password):
            messages.error(request, 'Current password is incorrect.')
        elif new_password1 != new_password2:
            messages.error(request, 'New passwords do not match.')
        elif not new_password1:
            messages.error(request, 'New password cannot be empty.')
        else:
            user.set_password(new_password1)
            user.save()
            update_session_auth_hash(request, user)  # Keep user logged in

            # Log the password change
            try:
                student = Student.objects.get(studentID=user.username)
                StudentActivityLog.objects.create(
                    student=student,
                    activity_type='PasswordChanged',
                )
            except Student.DoesNotExist:
                print(f"⚠ No Student record for username={user.username}")

            messages.success(request, 'Your password was changed successfully.')
            return redirect('profile')

    return render(request, 'studentDashboard/change_password.html')
