import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from importlib import import_module
from pathlib import Path
from unittest import mock, skipUnless

import tablib
from axes.models import AccessAttempt
from django.apps import apps
from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import NoReverseMatch, reverse, reverse_lazy
from django.utils import timezone
from django_celery_results.models import TaskResult
from django_recaptcha.fields import ReCaptchaField
from unfold.admin import ModelAdmin

from system.models import (
    Department, Program, Semester, Service, Student, StudentActivityLog, StudentFeedback, in_semester, within_limit,
)
from system.resources import StudentFeedbackResource, StudentResource
from warehouse.models import DimSentiment, DimService, FactFeedback


class SemesterTests(TestCase):
    def test_default_semesters_are_seeded(self):
        self.assertEqual(
            list(Semester.objects.values_list("term", "start_month", "end_month")), [(1, 8, 12), (2, 1, 5)]
        )

    def test_months_wrap_past_december(self):
        self.assertEqual(Semester(term=1, start_month=11, end_month=2).months(), [11, 12, 1, 2])

    def test_overlapping_months_are_rejected(self):
        second = Semester.objects.get(term=2)
        second.start_month = 12
        with self.assertRaises(ValidationError):
            second.full_clean()

    def test_in_semester_follows_edited_months(self):
        Semester.objects.filter(term=1).update(start_month=9)
        service = Service.objects.create(serviceName="Library")
        for month in (8, 9):
            StudentFeedback.objects.create(
                service=service, comments=str(month), timestamp=timezone.make_aware(datetime(2025, month, 15))
            )
        feedback = in_semester(StudentFeedback.objects.all(), "1")
        self.assertEqual(list(feedback.values_list("comments", flat=True)), ["9"])


class SemesterAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        self.first = Semester.objects.get(term=1)
        self.url = f"/admin/system/semester/{self.first.pk}/change/"

    def test_months_are_edited_with_pickers(self):
        response = self.client.post(self.url, {"start_month": 9, "end_month": 12})
        self.assertEqual(response.status_code, 302)
        self.first.refresh_from_db()
        self.assertEqual(self.first.start_month, 9)
        self.assertContains(self.client.get("/admin/system/studentfeedback/"), "1st Semester (September–December)")

    def test_overlap_is_shown_as_form_error(self):
        response = self.client.post(self.url, {"start_month": 1, "end_month": 12})
        self.assertContains(response, "These months overlap the 2nd Semester.")

    def test_terms_cannot_be_added_or_deleted(self):
        self.assertEqual(self.client.get("/admin/system/semester/add/").status_code, 403)
        self.assertEqual(self.client.get(f"/admin/system/semester/{self.first.pk}/delete/").status_code, 403)


class AdminSpeedTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))

    def assertRowsAddNoQueries(self, url, add_row):
        add_row(0)
        self.client.get(url)
        with CaptureQueriesContext(connection) as one_row:
            self.client.get(url)
        for number in range(1, 6):
            add_row(number)
        with self.assertNumQueries(len(one_row)):
            self.client.get(url)

    def test_warehouse_list_loads_names_with_the_rows(self):
        def add_row(number):
            FactFeedback.objects.create(
                service=DimService.objects.create(service_name=f"Service {number}"),
                sentiment=DimSentiment.objects.create(label=f"Sentiment {number}"),
                comments="Good",
                timestamp=timezone.now(),
            )

        self.assertRowsAddNoQueries("/admin/warehouse/factfeedback/", add_row)

    def test_student_list_loads_programs_with_the_rows(self):
        department = Department.objects.create(departmentName="Computing")

        def add_row(number):
            program = Program.objects.create(programName=f"Program {number}", department=department)
            Student.objects.create(studentID=f"S{number}", studentName="Ana", program=program)

        self.assertRowsAddNoQueries("/admin/system/student/", add_row)

    def test_admin_pages_are_sent_compressed(self):
        response = self.client.get("/admin/system/studentfeedback/", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(response.headers["Content-Encoding"], "gzip")

    def test_translation_script_is_cached_by_the_browser(self):
        response = self.client.get(reverse("admin:jsi18n"))
        self.assertContains(response, "django.gettext")
        self.assertIn("max-age=86400", response.headers["Cache-Control"])

    def test_warehouse_rows_can_be_exported_but_not_imported(self):
        FactFeedback.objects.create(
            service=DimService.objects.create(service_name="Library"),
            sentiment=DimSentiment.objects.create(label="Positive"),
            comments="Good",
            timestamp=timezone.now(),
        )
        with self.assertRaises(NoReverseMatch):
            reverse("admin:warehouse_factfeedback_import")
        response = self.client.post(reverse("admin:warehouse_factfeedback_export"), {"format": "0"})
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn(b"Library,Positive,Good", response.content)

    def test_growing_lists_show_25_rows(self):
        for model in (Student, StudentFeedback, StudentActivityLog, FactFeedback):
            with self.subTest(model=model.__name__):
                self.assertEqual(admin.site._registry[model].list_per_page, 25)


class AdminLookTests(TestCase):
    def test_every_admin_page_is_an_unfold_page(self):
        for model, model_admin in admin.site._registry.items():
            with self.subTest(model=model.__name__):
                self.assertIsInstance(model_admin, ModelAdmin)

    def test_lists_shorten_long_comments(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        library = Service.objects.create(serviceName="Library")
        StudentFeedback.objects.create(service=library, comments="x" * 100)
        FactFeedback.objects.create(comments="x" * 100, timestamp=timezone.now())
        FactFeedback.objects.create(comments=None, timestamp=timezone.now())
        for url in ("/admin/system/studentfeedback/", "/admin/warehouse/factfeedback/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertNotContains(response, "None")
                self.assertContains(response, "x" * 79 + "\u2026")
                self.assertNotContains(response, "x" * 80)

    def test_long_lists_are_filtered_with_dropdowns(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        department = Department.objects.create(departmentName="Computing")
        for name in ("Library", "Wi-Fi"):
            Program.objects.create(programName=name, department=department)
            Service.objects.create(serviceName=name)
            FactFeedback.objects.create(
                service=DimService.objects.create(service_name=name),
                sentiment=DimSentiment.objects.create(label=name),
                comments=f"About {name}",
                timestamp=timezone.now(),
            )
        for url, filters in (
            ("/admin/system/student/", ["program"]),
            ("/admin/system/studentfeedback/", ["service", "semester"]),
            ("/admin/warehouse/factfeedback/", ["service", "sentiment", "semester"]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Apply Filters")
                panel = response.content.decode().split('id="filter-form"')[1]
                names = re.findall(r'<select name="(\w+)"', panel)
                self.assertEqual([name.split("__")[0] for name in names], filters)
        library = DimService.objects.get(service_name="Library")
        response = self.client.get(url, {**dict.fromkeys(names, ""), names[0]: library.pk})
        self.assertContains(response, "About Library")
        self.assertNotContains(response, "About Wi-Fi")

    def test_applying_a_filter_keeps_the_search_but_not_the_page(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        response = self.client.get("/admin/system/studentfeedback/", {"q": "wifi", "p": 1})
        panel = response.content.decode().split('id="filter-form"')[1]
        self.assertIn('name="q" value="wifi"', panel)
        self.assertNotIn('name="p"', panel)

    def test_sentiment_and_task_status_are_coloured_labels(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        for name in ("Positive", "Neutral", "Negative"):
            FactFeedback.objects.create(sentiment=DimSentiment.objects.create(label=name), timestamp=timezone.now())
        for status in ("SUCCESS", "FAILURE"):
            TaskResult.objects.create(task_id=status, status=status)
        for url, colors in (
            ("/admin/warehouse/factfeedback/", {"Positive": "green", "Neutral": "base", "Negative": "red"}),
            ("/admin/django_celery_results/taskresult/", {"SUCCESS": "green", "FAILURE": "red"}),
        ):
            page = self.client.get(url).content.decode()
            for text, color in colors.items():
                with self.subTest(text=text):
                    self.assertRegex(page, rf'<span class="[^"]* text-{color}-[^"]*"\s*>\s*{text}\s*</span>')

    def test_dashboard_styles_do_not_restyle_the_unfold_sidebar(self):
        ours, unfold = (
            Path(finders.find(path)).read_text(encoding="utf-8")
            for path in ("dashboard/styles/osas_admin.css", "unfold/css/styles.css")
        )
        names = re.findall(r"^\s*\.([\w-]+)\s*[,{]", ours, re.MULTILINE)
        self.assertIn("chart-area", names)
        self.assertEqual([name for name in names if f".{name}{{" in unfold], [])


class PasswordResetTests(TestCase):
    def reset(self, email, host="testserver"):
        with mock.patch.object(ReCaptchaField, "validate"):
            return self.client.post(reverse("password_reset_form_view"), {"email": email}, headers={"Host": host})

    def test_reset_link_is_only_sent_for_a_known_host(self):
        User.objects.create_superuser("admin", "admin@example.com", "correct-horse-battery")
        for host, status, emails in (("evil.example", 400, 0), ("testserver", 302, 1)):
            with self.subTest(host=host):
                self.assertEqual(self.reset("admin@example.com", host).status_code, status)
                self.assertEqual(len(mail.outbox), emails)
        self.assertIn("//testserver/accounts/reset/", mail.outbox[0].body)

    def test_one_link_per_address_every_15_minutes(self):
        User.objects.create_user("22-0001", "ana@example.com", "correct-horse-battery")
        for _ in range(3):
            self.assertRedirects(self.reset("ana@example.com"), reverse("password_reset_sent"))
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_needs_the_captcha(self):
        User.objects.create_user("22-0002", "ben@example.com", "correct-horse-battery")
        self.client.post(reverse("password_reset_form_view"), {"email": "ben@example.com"})
        self.assertEqual(len(mail.outbox), 0)


class ChangePasswordTests(TestCase):
    def test_student_stays_logged_in_with_the_new_password(self):
        user = User.objects.create_user("22-0001", password="old-horse-battery")
        Student.objects.create(studentID="22-0001", studentName="Ana", user=user)
        self.client.force_login(user)
        response = self.client.post(reverse("change_password"), {
            "old_password": "old-horse-battery",
            "new_password1": "new-horse-battery",
            "new_password2": "new-horse-battery",
        })
        self.assertRedirects(response, reverse("profile"))
        self.assertTrue(User.objects.get().check_password("new-horse-battery"))
        self.assertTrue(StudentActivityLog.objects.filter(activity_type=StudentActivityLog.Activity.PASSWORD_CHANGED).exists())


class AnonymousFeedbackTests(TestCase):
    def setUp(self):
        self.service = Service.objects.create(serviceName="Library")
        self.form = {"service": self.service.pk, "comments": "Too noisy"}

    def test_anonymous_feedback_keeps_no_trace_of_the_student(self):
        user = User.objects.create_user("22-0001")
        Student.objects.create(studentID="22-0001", studentName="Ana", user=user)
        self.client.force_login(user)
        self.client.post(reverse("give_feedback"), {**self.form, "anonymous": "on"})
        feedback = StudentFeedback.objects.get()
        self.assertIsNone(feedback.student)
        self.assertIsNone(feedback.guest_id)
        self.assertFalse(StudentActivityLog.objects.filter(activity_type=StudentActivityLog.Activity.GAVE_FEEDBACK).exists())

    def test_guest_feedback_keeps_the_random_guest_id(self):
        self.client.post(reverse("guest_login"))
        self.client.post(reverse("give_feedback"), self.form)
        self.assertEqual(StudentFeedback.objects.get().guest_id, self.client.session["guest_id"])

    def test_student_with_an_old_guest_id_gives_feedback_as_the_student(self):
        user = User.objects.create_user("22-0001")
        student = Student.objects.create(studentID="22-0001", studentName="Ana", user=user)
        self.client.post(reverse("guest_login"))
        self.client.force_login(user)
        self.client.post(reverse("give_feedback"), self.form)
        feedback = StudentFeedback.objects.get()
        self.assertEqual((feedback.student, feedback.guest_id), (student, None))

    def test_migration_clears_student_ids_saved_earlier(self):
        for guest_id in ("22-0001", "guest_0a1b2c3d", None):
            StudentFeedback.objects.create(service=self.service, comments="Old", guest_id=guest_id)
        import_module("system.migrations.0004_clear_anonymous_student_ids").clear_anonymous_student_ids(apps, None)
        self.assertCountEqual(
            StudentFeedback.objects.values_list("guest_id", flat=True), [None, "guest_0a1b2c3d", None]
        )


class AdminLoginLimitTests(TestCase):
    password = "correct-horse-battery"

    def setUp(self):
        User.objects.create_superuser("admin", "admin@example.com", self.password)

    def log_in(self, password, **extra):
        return self.client.post(reverse("admin:login"), {"username": "admin", "password": password}, **extra)

    def test_five_wrong_passwords_lock_the_account_for_15_minutes(self):
        for _ in range(5):
            self.log_in("wrong")
        self.assertEqual(self.log_in(self.password).status_code, 429)
        AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=14))
        self.assertEqual(self.log_in(self.password).status_code, 429)
        AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.log_in(self.password).status_code, 302)

    def test_lock_does_not_reach_other_addresses(self):
        for _ in range(5):
            self.log_in("wrong")
        self.assertEqual(self.log_in(self.password, REMOTE_ADDR="10.0.0.9").status_code, 302)

    def test_lock_works_behind_a_unix_socket_proxy(self):
        for number in range(5):
            self.log_in("wrong", REMOTE_ADDR="", headers={"User-Agent": f"Browser {number}"})
        self.assertEqual(self.log_in(self.password, REMOTE_ADDR="").status_code, 429)

    def test_student_login_is_not_limited(self):
        form = {"username": "22-0001", "password": "wrong"}
        with mock.patch.object(ReCaptchaField, "validate"):
            for _ in range(6):
                self.assertEqual(self.client.post(reverse("login_student"), form).status_code, 200)

    def test_success_clears_earlier_mistakes(self):
        for _ in range(2):
            for _ in range(4):
                self.log_in("wrong")
            self.assertEqual(self.log_in(self.password).status_code, 302)
            self.client.logout()


class GuestLoginTests(TestCase):
    url = reverse_lazy("guest_login")

    def test_guest_keeps_one_id_and_gets_no_account(self):
        self.client.post(self.url)
        guest_id = self.client.session["guest_id"]
        self.assertRegex(guest_id, r"^guest_[0-9a-f]{8}$")
        self.assertRedirects(self.client.post(self.url), reverse("give_feedback"))
        self.assertEqual(self.client.session["guest_id"], guest_id)
        self.assertFalse(User.objects.exists())

    def test_guest_cannot_open_student_pages(self):
        self.client.post(self.url)
        for name in ("profile", "my_feedback", "change_password"):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 302)
        response = self.client.post(reverse("edit_profile"), {"first_name": "Ana", "email": "ana@example.com"})
        self.assertEqual(response.status_code, 302)

    def test_visitors_must_pick_guest_mode_or_log_in(self):
        url = reverse("give_feedback")
        self.assertRedirects(self.client.get(url), f"{reverse('login_student')}?next={url}")

    def test_opening_the_link_creates_no_account(self):
        self.client.force_login(User.objects.create_user("22-0001"))
        self.assertRedirects(self.client.get(self.url), reverse("select"))
        self.assertEqual(User.objects.get().username, "22-0001")
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get().pk)

    def test_new_guests_are_capped_per_hour(self):
        with mock.patch("accounts.views.GUESTS_PER_HOUR", 2):
            for _ in range(2):
                self.assertRedirects(self.client_class().post(self.url), reverse("give_feedback"))
            self.assertRedirects(self.client.post(self.url), reverse("select"))
        self.assertNotIn("guest_id", self.client.session)

    def test_migration_deletes_only_guest_accounts(self):
        User.objects.create_user("guest_0a1b2c3d")
        User.objects.create_user("guest_0a1b2c3e", password="correct-horse-battery")
        User.objects.create_user("22-0001")
        import_module("system.migrations.0008_delete_guest_users").delete_guest_users(apps, None)
        self.assertCountEqual(User.objects.values_list("username", flat=True), ["guest_0a1b2c3e", "22-0001"])


class FeedbackLimitTests(TestCase):
    url = reverse_lazy("give_feedback")

    def setUp(self):
        self.form = {"service": Service.objects.create(serviceName="Library").pk, "comments": "Too noisy"}
        self.client.force_login(User.objects.create_user("22-0001"))

    def test_comment_length_is_capped(self):
        self.client.post(self.url, {**self.form, "comments": "x" * 2001})
        self.assertFalse(StudentFeedback.objects.exists())
        self.client.post(self.url, {**self.form, "comments": "x" * 1990 + "\r\n" * 10})
        self.client.post(self.url, {**self.form, "comments": "\r\n".join(["x" * 100] * 19)})
        self.assertEqual(StudentFeedback.objects.count(), 2)

    def test_twenty_entries_per_hour_and_rejected_text_is_kept(self):
        for _ in range(20):
            self.assertRedirects(self.client.post(self.url, self.form), self.url)
        response = self.client.post(self.url, {**self.form, "comments": "Keep <this> text", "anonymous": "on"})
        self.assertEqual(StudentFeedback.objects.count(), 20)
        self.assertContains(response, "Keep &lt;this&gt; text</textarea>")
        self.assertContains(response, 'id="id_anonymous" checked')
        self.assertContains(response, f'value="{self.form["service"]}" selected')


class HourlyLimitTests(TestCase):
    def expiry(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT expires FROM django_cache")
            return cursor.fetchone()[0]

    def test_later_hits_do_not_move_the_end_of_the_hour(self):
        self.assertTrue(within_limit("hits", 2))
        first = self.expiry()
        self.assertTrue(within_limit("hits", 2))
        self.assertFalse(within_limit("hits", 2))
        self.assertAlmostEqual(self.expiry(), first, delta=timedelta(seconds=1))
        self.assertGreater(first, timezone.now() + timedelta(minutes=59))


class DashboardApiTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        library = DimService.objects.create(service_name="Library")
        positive, negative = (DimSentiment.objects.create(label=label) for label in ("Positive", "Negative"))
        for when, sentiment in ((datetime(2024, 9, 1), positive), (datetime(2025, 2, 1), negative), (datetime(2025, 9, 1), positive)):
            FactFeedback.objects.create(
                service=library, sentiment=sentiment, comments="x" * 100, timestamp=timezone.make_aware(when)
            )

    def test_counts_follow_the_year_and_semester(self):
        for params, counts in (({}, (3, 2, 1)), ({"year": 2025}, (2, 1, 1)), ({"year": 2025, "semester": 2}, (1, 0, 1))):
            with self.subTest(params=params):
                data = self.client.get(reverse("osas_sentiment_dashboard"), params).json()
                self.assertEqual((data["total"], data["positive"], data["negative"]), counts)

    def test_page_offers_every_year_and_semester(self):
        page = self.client.get(reverse("admin_osas_services")).content.decode()
        form = page.split('id="filter-form"')[1].split("</form>")[0]
        self.assertEqual(re.findall(r'<select name="(\w+)"', form), ["year", "semester"])
        self.assertEqual(re.findall(r'<option value="(\w*)"', form), ["", "2025", "2024", "", "1", "2"])

    def test_bad_filters_get_a_json_error(self):
        for params in ({"year": "abc"}, {"semester": "3"}, {"limit": "50"}):
            with self.subTest(params=params):
                response = self.client.get(reverse("recent-osas-feedback"), params)
                self.assertEqual(response.status_code, 400)
                self.assertIn(next(iter(params)), response.json()["errors"])

    def test_recent_comments_are_shortened(self):
        items = self.client.get(reverse("recent-osas-feedback"), {"limit": 2}).json()
        self.assertEqual([len(item["comments"]) for item in items], [90, 90])


@skipUnless(shutil.which("node"), "Node runs the dashboard script")
class ActionItemTests(SimpleTestCase):
    def cards(self, services):
        """(label, service) of each action item, for services given as {name: (positive, neutral, negative)}."""
        script = Path(finders.find("dashboard/js/osas_admin.js")).read_text(encoding="utf-8").rstrip()
        data = {"services": [
            {"name": name, "positive": p, "neutral": u, "negative": n} for name, (p, u, n) in services.items()
        ]}
        page = f"""
            const box = {{}}, document = {{ addEventListener() {{}}, getElementById: () => box }};
            {script.removesuffix("})();")} renderActionItems({json.dumps(data)}); }})();
            console.log(box.innerHTML);
        """
        html = subprocess.run(["node", "-"], input=page, capture_output=True, check=True, encoding="utf-8").stdout
        return re.findall(r">(\w+)</span>\s*<p[^>]*>(\w+)", html)

    def test_only_a_good_service_is_praised(self):
        for services, cards in (
            ({"Library": (80, 10, 10), "Wifi": (40, 30, 30)}, [("Urgent", "Wifi"), ("Maintain", "Library")]),
            ({"Library": (44, 29, 27)}, [("Urgent", "Library")]),
            ({"Library": (50, 27, 23)}, [("Urgent", "Library")]),
            ({"Library": (400, 350, 250), "Wifi": (0, 1, 1)}, [("Urgent", "Library")]),
        ):
            with self.subTest(services=services):
                self.assertEqual(self.cards(services), cards)


class SignupTests(TestCase):
    def setUp(self):
        department = Department.objects.create(departmentName="Computing")
        self.bscs, self.bsit = (
            Program.objects.create(programName=name, department=department) for name in ("BSCS", "BSIT")
        )

    def sign_up(self, student_id="22-0001"):
        with mock.patch.object(ReCaptchaField, "validate"):
            return self.client.post(reverse("register"), {
                "username": student_id,
                "first_name": "Ana",
                "email": "ana@example.com",
                "program": self.bsit.pk,
                "password1": "correct-horse-battery",
                "password2": "correct-horse-battery",
            })

    def test_new_student_gets_a_record(self):
        self.assertRedirects(self.sign_up(), reverse("login_student"))
        student = Student.objects.get()
        self.assertEqual((student.studentName, student.program, student.user), ("Ana", self.bsit, User.objects.get()))

    def test_imported_student_keeps_the_imported_record(self):
        Student.objects.create(studentID="22-0001", studentName="Ana Cruz", program=self.bscs)
        self.assertRedirects(self.sign_up(), reverse("login_student"))
        student = Student.objects.get()
        self.assertEqual((student.studentName, student.program), ("Ana Cruz", self.bscs))
        self.assertEqual(student.user, User.objects.get(username="22-0001"))

    def test_migration_links_students_to_their_accounts(self):
        user = User.objects.create_user("22-0001")
        Student.objects.create(studentID="22-0001", studentName="Ana")
        Student.objects.create(studentID="22-0002", studentName="Ben")
        import_module("system.migrations.0009_student_user").link_students_to_users(apps, None)
        self.assertEqual(dict(Student.objects.values_list("studentID", "user")), {"22-0001": user.pk, "22-0002": None})

    def test_taken_ids_are_refused(self):
        User.objects.create_user("22-0001")
        self.assertContains(self.sign_up("22-0001"), "A user with that username already exists.")
        self.assertEqual(User.objects.count(), 1)

    def test_email_is_saved_on_the_student_record(self):
        self.sign_up()
        self.assertEqual(Student.objects.get().email, "ana@example.com")

    def test_email_of_another_account_is_refused(self):
        User.objects.create_user("22-0002", "ANA@example.com")
        self.assertContains(self.sign_up(), "This email is already used by another account.")
        self.assertFalse(User.objects.filter(username="22-0001").exists())

    def test_email_of_another_imported_student_is_refused(self):
        Student.objects.create(studentID="22-0002", studentName="Ben", email="ana@example.com")
        self.assertContains(self.sign_up(), "This email is already used by another account.")

    def test_imported_student_without_a_program_gets_the_chosen_one(self):
        Student.objects.create(studentID="22-0001", studentName="Ana Cruz")
        self.sign_up()
        self.assertEqual(Student.objects.get().program, self.bsit)


class AdminDeleteTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        self.department = Department.objects.create(departmentName="Computing")
        self.program = Program.objects.create(programName="BSIT", department=self.department)
        self.service = Service.objects.create(serviceName="Library")
        student = Student.objects.create(studentID="22-0001", studentName="Ana", program=self.program)
        StudentFeedback.objects.create(
            student=student, service=self.service, comments="Good"
        )

    def test_records_in_use_cannot_be_deleted(self):
        for record in (self.department, self.program, self.service):
            with self.subTest(model=record._meta.model_name):
                url = reverse(f"admin:system_{record._meta.model_name}_delete", args=[record.pk])
                self.assertContains(self.client.post(url, {"post": "yes"}), "protected related objects")
                self.assertTrue(type(record).objects.filter(pk=record.pk).exists())
        self.assertEqual((Student.objects.count(), StudentFeedback.objects.count()), (1, 1))

    def test_unused_service_can_be_deleted(self):
        unused = Service.objects.create(serviceName="Clinic")
        self.client.post(reverse("admin:system_service_delete", args=[unused.pk]), {"post": "yes"})
        self.assertFalse(Service.objects.filter(pk=unused.pk).exists())


class ProfileEmailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("22-0001", "ana@example.com", first_name="Ana")
        self.student = Student.objects.create(studentID="22-0001", studentName="Ana", user=self.user)
        self.client.force_login(self.user)

    def save_profile(self, name, email):
        self.client.post(reverse("edit_profile"), {"first_name": name, "email": email})
        self.user.refresh_from_db()
        return self.user.first_name, self.user.email

    def test_email_of_another_account_is_refused(self):
        User.objects.create_user("22-0002", "ben@example.com")
        self.assertEqual(self.save_profile("Ana", "Ben@example.com"), ("Ana", "ana@example.com"))

    def test_name_can_change_while_an_old_duplicate_email_exists(self):
        User.objects.create_user("22-0002", "ana@example.com")
        self.assertEqual(self.save_profile("Ana Cruz", "ana@example.com"), ("Ana Cruz", "ana@example.com"))
        self.student.refresh_from_db()
        self.assertEqual(self.student.studentName, "Ana Cruz")


class MyFeedbackTests(TestCase):
    url = reverse_lazy("my_feedback")

    def setUp(self):
        user = User.objects.create_user("22-0001")
        self.student = Student.objects.create(studentID="22-0001", studentName="Ana", user=user)
        self.client.force_login(user)

    def add_feedback(self, number):
        StudentFeedback.objects.create(
            student=self.student,
            service=Service.objects.create(serviceName=f"Service {number}"),
            comments=f"Entry {number}.",
            timestamp=timezone.make_aware(datetime(2025, 3, 1 + number)),
        )

    def test_entries_are_split_into_pages_of_20(self):
        for number in range(25):
            self.add_feedback(number)
        with self.assertNumQueries(5):
            first = self.client.get(self.url)
        second = self.client.get(self.url, {"page": 2})
        self.assertContains(first, "Entry 24.")
        self.assertNotContains(first, "Entry 4.")
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(second, "Entry 4.")
        self.assertNotContains(second, "Entry 5.")
        for page in (first, second):
            self.assertContains(page, '<span class="mf-stat-num">25</span>')
            self.assertContains(page, '<strong style="color:#006600;">Mar 25, 2025</strong>')

    def test_short_list_has_no_page_links(self):
        self.add_feedback(0)
        self.assertNotContains(self.client.get(self.url), "Page 1")

    def test_empty_list_invites_a_first_entry(self):
        self.assertContains(self.client.get(self.url), "Nothing here yet")


class FeedbackSearchTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        library, clinic = (Service.objects.create(serviceName=name) for name in ("Library", "Clinic"))
        ana = Student.objects.create(studentID="22-0001", studentName="Ana Cruz")
        ben = Student.objects.create(studentID="22-0002", studentName="Ben Reyes")
        for student, service, comments in (
            (ana, library, "ana-library"), (ana, clinic, "ana-clinic"),
            (ben, library, "ben-library"), (None, clinic, "anonymous-clinic"),
        ):
            StudentFeedback.objects.create(student=student, service=service, comments=comments)

    def test_search_by_name_id_service_or_a_mix(self):
        expected = {
            "ana cruz": ["ana-clinic", "ana-library"],
            "22-0002": ["ben-library"],
            "clinic": ["ana-clinic", "anonymous-clinic"],
            "cruz library": ["ana-library"],
            '"ana cruz"': ["ana-clinic", "ana-library"],
            "nobody": [],
        }
        for text, comments in expected.items():
            with self.subTest(text=text):
                response = self.client.get(reverse("admin:system_studentfeedback_changelist"), {"q": text})
                self.assertCountEqual([row.comments for row in response.context["cl"].result_list], comments)


class FeedbackNameTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        self.service = Service.objects.create(serviceName="Library")

    def add_feedback(self, count):
        for _ in range(count):
            student = Student.objects.create(studentID=f"22-{Student.objects.count():04d}", studentName="Ana")
            StudentFeedback.objects.create(student=student, service=self.service, comments="Quiet and helpful.")

    def delete_page_queries(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(reverse("admin:system_service_delete", args=[self.service.pk]))
        self.assertEqual(response.status_code, 200)
        return len(queries)

    def test_service_delete_page_does_not_query_each_feedback(self):
        self.add_feedback(2)
        self.delete_page_queries()
        few = self.delete_page_queries()
        self.add_feedback(10)
        self.assertEqual(self.delete_page_queries(), few)

    def test_name_shows_who_wrote_it_and_how_it_starts(self):
        self.add_feedback(1)
        StudentFeedback.objects.create(service=self.service, comments="x" * 50)
        StudentFeedback.objects.create(service=self.service, guest_id="guest_ab", comments="Fine.")
        with self.assertNumQueries(1):
            names = [str(feedback) for feedback in StudentFeedback.objects.order_by("pk")]
        self.assertEqual(names, ["22-0000: Quiet and helpful.", "Anonymous: " + "x" * 39 + "\u2026", "guest_ab: Fine."])


class ImportTests(TestCase):
    def setUp(self):
        self.program = Program.objects.create(programName="BSIT", department=Department.objects.create(departmentName="CCSICT"))
        self.service = Service.objects.create(serviceName="Library")
        ana = Student.objects.create(studentID="22-0000", studentName="Old name", program=self.program)
        self.old = StudentFeedback.objects.create(student=ana, service=self.service, comments="Old comment.")

    def run_import(self, resource, headers, rows):
        with CaptureQueriesContext(connection) as queries:
            result = resource.import_data(tablib.Dataset(*rows, headers=headers))
        self.assertFalse(result.has_errors() or result.has_validation_errors())
        return [query["sql"] for query in queries]

    def import_students(self, count=20):
        rows = [(f"22-{number:04d}", f"Student {number}", self.program.pk) for number in range(count)]
        return self.run_import(StudentResource(), ["studentID", "studentName", "program"], rows)

    def import_feedback(self, count=20):
        rows = [
            (self.old.pk if number == 0 else "", "22-0000", self.service.pk, f"Comment {number}.", "2025-03-01 08:00:00")
            for number in range(count)
        ]
        return self.run_import(
            StudentFeedbackResource(), ["feedbackID", "student", "service", "comments", "timestamp"], rows
        )

    def test_existing_rows_are_looked_up_once(self):
        self.assertEqual(sum(sql.startswith('SELECT "system_student".') for sql in self.import_students()), 1)
        self.assertEqual(sum(sql.startswith('SELECT "system_studentfeedback".') for sql in self.import_feedback()), 1)

    def test_rows_are_saved_in_bulk(self):
        saved = {"system_student": self.import_students(), "system_studentfeedback": self.import_feedback()}
        for table, statements in saved.items():
            for verb in ("INSERT INTO", "UPDATE"):
                with self.subTest(table=table, verb=verb):
                    self.assertEqual(sum(sql.startswith(f'{verb} "{table}"') for sql in statements), 1)
        self.assertEqual(
            list(Student.objects.order_by("pk").values_list("studentName", flat=True)),
            [f"Student {number}" for number in range(20)],
        )
        self.assertEqual(
            sorted(StudentFeedback.objects.values_list("comments", flat=True)),
            sorted(f"Comment {number}." for number in range(20)),
        )


class FormulaExportTests(TestCase):
    typed = ['=HYPERLINK("http://x","open")', "+1+1", "- slow wifi", "@SUM(1)", "Good, 1+1=2"]

    def setUp(self):
        service = Service.objects.create(serviceName="Library")
        fact = {
            "service": DimService.objects.create(service_name="Library"),
            "sentiment": DimSentiment.objects.create(label="Positive"),
            "timestamp": timezone.now(),
        }
        for number, text in enumerate(self.typed):
            Student.objects.create(studentID=f"+{number}", studentName=text)
            StudentFeedback.objects.create(service=service, comments=text)
            FactFeedback.objects.create(comments=text, **fact)

    def test_no_exported_cell_starts_a_formula(self):
        self.client.force_login(User.objects.create_superuser("admin", "admin@example.com", None))
        for model in (Student, StudentFeedback, FactFeedback):
            with self.subTest(model=model.__name__):
                url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_export")
                content = self.client.post(url, {"format": "0"}).content.decode()
                rows = list(tablib.Dataset().load(content, format="csv"))
                self.assertEqual(len(rows), len(self.typed))
                self.assertEqual([cell for row in rows for cell in row if cell.startswith(("=", "+", "-", "@"))], [])

    def test_exported_rows_import_back_unchanged(self):
        for resource, model, column in (
            (StudentResource, Student, "studentName"),
            (StudentFeedbackResource, StudentFeedback, "comments"),
        ):
            with self.subTest(model=model.__name__):
                saved = set(model.objects.values_list("pk", column))
                result = resource().import_data(tablib.Dataset().load(resource().export().csv, format="csv"))
                self.assertFalse(result.has_errors() or result.has_validation_errors())
                self.assertEqual(set(model.objects.values_list("pk", column)), saved)
