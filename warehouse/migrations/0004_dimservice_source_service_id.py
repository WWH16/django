from django.db import migrations, models


def link_existing_services(apps, schema_editor):
    DimService = apps.get_model("warehouse", "DimService")
    Service = apps.get_model("system", "Service")
    for service in Service.objects.order_by("pk"):
        match = DimService.objects.filter(source_service_id=None, service_name=service.serviceName).order_by("pk").first()
        if match:
            match.source_service_id = service.pk
            match.save(update_fields=["source_service_id"])


class Migration(migrations.Migration):

    dependencies = [
        ("system", "0001_initial"),
        ("warehouse", "0003_link_existing_facts"),
    ]

    operations = [
        migrations.AddField(
            model_name="dimservice",
            name="source_service_id",
            field=models.IntegerField(blank=True, null=True, unique=True),
        ),
        migrations.RunPython(link_existing_services, migrations.RunPython.noop),
    ]
