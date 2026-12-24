from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import User, Group
from django.db.models import Q
from django.utils.text import Truncator, smart_split

from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import DropdownFilter, RelatedDropdownFilter
from unfold.decorators import display

from import_export.admin import ExportActionModelAdmin, ImportExportModelAdmin
from unfold.contrib.import_export.forms import ExportForm, ImportForm


from .models import (
    SEMESTER_TERMS, Department, Program, Semester, Service, Student, StudentActivityLog,
    StudentFeedback, in_semester,
)

from warehouse.models import FactFeedback
from .resources import (
    StudentFeedbackResource,
    FactFeedbackResource,
    StudentResource
)


admin.site.unregister(User)
admin.site.unregister(Group)



class SemesterFilter(DropdownFilter):
    title = 'Semester'
    parameter_name = 'semester'

    def lookups(self, request, model_admin):
        return [(semester.term, str(semester)) for semester in Semester.objects.all()]

    def queryset(self, request, queryset):
        if self.value() in SEMESTER_TERMS:
            return in_semester(queryset, self.value())
        return queryset


@admin.display(description='Comments', ordering='comments')
def short_comments(obj):
    return obj.comments and Truncator(obj.comments).chars(80)


@admin.register(Semester)
class SemesterAdmin(ModelAdmin):
    list_display = ('term', 'start_month', 'end_month')
    readonly_fields = ('term',)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Service)
class ServiceAdmin(ModelAdmin):

    list_display = ('serviceID', 'serviceName')
    search_fields = ('serviceName',)

@admin.register(Student)
class StudentAdmin(ModelAdmin, ImportExportModelAdmin):
    resource_class = StudentResource
    list_display = ('studentID', 'studentName','program')
    list_select_related = ('program',)
    list_per_page = 25
    search_fields = ('studentName',)
    list_filter = (('program', RelatedDropdownFilter),)
    list_filter_submit = True
    raw_id_fields = ('user',)
    import_form_class = ImportForm
    export_form_class = ExportForm

@admin.register(Department)
class DepartmentAdmin(ModelAdmin):
    list_display = ('departmentID', 'departmentName')
    search_fields = ('departmentName',)

@admin.register(Program)
class ProgramAdmin(ModelAdmin):
    list_display = ('programID', 'programName')
    search_fields = ('programName',)
    

@admin.register(StudentFeedback)
class StudentFeedbackAdmin(ModelAdmin, ImportExportModelAdmin):
    resource_class = StudentFeedbackResource
    list_display = (short_comments, 'service', 'timestamp')
    list_per_page = 25
    search_fields = ('student__studentName', 'student__studentID', 'service__serviceName')
    list_filter = (('service', RelatedDropdownFilter), SemesterFilter)
    list_filter_submit = True
    date_hierarchy = 'timestamp'
    import_form_class = ImportForm
    export_form_class = ExportForm

    def get_search_results(self, request, queryset, search_term):
        for word in smart_split(search_term):
            word = word.strip("\"'")
            students = Student.objects.filter(Q(studentName__icontains=word) | Q(studentID__startswith=word))
            services = list(Service.objects.filter(serviceName__icontains=word))
            queryset = queryset.filter(Q(student__in=students) | Q(service__in=services))
        return queryset, False


@admin.register(FactFeedback)
class FactFeedbackAdmin(ModelAdmin, ExportActionModelAdmin):
    resource_class = FactFeedbackResource
    list_display = ('service', short_comments, 'sentiment_label', 'timestamp')
    list_select_related = ('service', 'sentiment')
    list_per_page = 25
    list_filter = (('service', RelatedDropdownFilter), ('sentiment', RelatedDropdownFilter), SemesterFilter)
    list_filter_submit = True
    date_hierarchy = 'timestamp'
    export_form_class = ExportForm

    @display(description='Sentiment', ordering='sentiment', label={'Positive': 'success', 'Negative': 'danger'})
    def sentiment_label(self, obj):
        return obj.sentiment and obj.sentiment.label



@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm

@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass



@admin.register(StudentActivityLog)
class StudentActivityLogAdmin(ModelAdmin):
    list_display = ('student', 'activity_type', 'timestamp')
    list_per_page = 25
    list_filter = ('activity_type', 'timestamp')
    search_fields = ('student__studentName',)
    readonly_fields = ('logID', 'timestamp')
    date_hierarchy = 'timestamp'
    ordering = ('-timestamp',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
    
from unfold.widgets import UnfoldAdminSelectWidget, UnfoldAdminTextInputWidget

from django_celery_beat.models import (
    ClockedSchedule,
    CrontabSchedule,
    IntervalSchedule,
    PeriodicTask,
    SolarSchedule,
)
from django_celery_beat.admin import ClockedScheduleAdmin as BaseClockedScheduleAdmin
from django_celery_beat.admin import CrontabScheduleAdmin as BaseCrontabScheduleAdmin
from django_celery_beat.admin import PeriodicTaskAdmin as BasePeriodicTaskAdmin
from django_celery_beat.admin import PeriodicTaskForm, TaskSelectWidget

admin.site.unregister(PeriodicTask)
admin.site.unregister(IntervalSchedule)
admin.site.unregister(CrontabSchedule)
admin.site.unregister(SolarSchedule)
admin.site.unregister(ClockedSchedule)


class UnfoldTaskSelectWidget(UnfoldAdminSelectWidget, TaskSelectWidget):
    pass


class UnfoldPeriodicTaskForm(PeriodicTaskForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["task"].widget = UnfoldAdminTextInputWidget()
        self.fields["regtask"].widget = UnfoldTaskSelectWidget()


@admin.register(PeriodicTask)
class PeriodicTaskAdmin(BasePeriodicTaskAdmin, ModelAdmin):
    form = UnfoldPeriodicTaskForm


@admin.register(IntervalSchedule)
class IntervalScheduleAdmin(ModelAdmin):
    pass


@admin.register(CrontabSchedule)
class CrontabScheduleAdmin(BaseCrontabScheduleAdmin, ModelAdmin):
    pass


@admin.register(SolarSchedule)
class SolarScheduleAdmin(ModelAdmin):
    pass

@admin.register(ClockedSchedule)
class ClockedScheduleAdmin(BaseClockedScheduleAdmin, ModelAdmin):
    pass


from django_celery_results.models import GroupResult, TaskResult
from django_celery_results.admin import GroupResultAdmin as DefaultGroupResultAdmin
from django_celery_results.admin import TaskResultAdmin as DefaultTaskResultAdmin

admin.site.unregister(TaskResult)
admin.site.unregister(GroupResult)

@admin.register(TaskResult)
class TaskResultAdmin(DefaultTaskResultAdmin, ModelAdmin):
    list_display = ('task_id', 'periodic_task_name', 'task_name', 'date_done', 'status_label', 'worker')

    @display(description='Status', ordering='status', label={
        'SUCCESS': 'success', 'FAILURE': 'danger', 'RETRY': 'warning', 'STARTED': 'info',
    })
    def status_label(self, obj):
        return obj.status

@admin.register(GroupResult)
class GroupResultAdmin(DefaultGroupResultAdmin, ModelAdmin):
    pass


from axes.models import AccessAttempt, AccessFailureLog, AccessLog
from axes.admin import AccessAttemptAdmin as BaseAccessAttemptAdmin
from axes.admin import AccessFailureLogAdmin as BaseAccessFailureLogAdmin
from axes.admin import AccessLogAdmin as BaseAccessLogAdmin

admin.site.unregister(AccessAttempt)
admin.site.unregister(AccessFailureLog)
admin.site.unregister(AccessLog)

@admin.register(AccessAttempt)
class AccessAttemptAdmin(BaseAccessAttemptAdmin, ModelAdmin):
    pass

@admin.register(AccessFailureLog)
class AccessFailureLogAdmin(BaseAccessFailureLogAdmin, ModelAdmin):
    pass

@admin.register(AccessLog)
class AccessLogAdmin(BaseAccessLogAdmin, ModelAdmin):
    pass
