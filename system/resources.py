from import_export import resources, fields
from import_export.instance_loaders import CachedInstanceLoader
from .models import StudentFeedback, Student
from warehouse.models import  FactFeedback

FORMULA_STARTS = ("=", "+", "-", "@")
ESCAPED_STARTS = tuple(f"'{start}" for start in FORMULA_STARTS)


class SpreadsheetSafeResource(resources.ModelResource):
    def export_field(self, field, instance, **kwargs):
        value = super().export_field(field, instance, **kwargs)
        return f"'{value}" if str(value).startswith(FORMULA_STARTS) else value

    def before_import(self, dataset, **kwargs):
        super().before_import(dataset, **kwargs)
        for index, row in enumerate(dataset):
            dataset[index] = [value[1:] if str(value).startswith(ESCAPED_STARTS) else value for value in row]


class StudentResource(SpreadsheetSafeResource):
    class Meta:
        model = Student
        import_id_fields = ('studentID',)
        fields = ('studentID', 'studentName', 'program')
        instance_loader_class = CachedInstanceLoader
        use_bulk = True

class StudentFeedbackResource(SpreadsheetSafeResource):
    class Meta:
        model = StudentFeedback
        import_id_fields = ('feedbackID',)
        fields = (
            'feedbackID', 'student', 'service', 'comments', 'timestamp'
        )
        instance_loader_class = CachedInstanceLoader
        use_bulk = True

class FactFeedbackResource(SpreadsheetSafeResource):
    service = fields.Field(
        column_name='service',
        attribute='service__service_name' 
    )
    sentiment = fields.Field(
        column_name='sentiment',
        attribute='sentiment__label'  
    )
    
    class Meta:
        model = FactFeedback
        fields = ('service', 'sentiment', 'comments', 'timestamp')