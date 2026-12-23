from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0005_merge_duplicate_sentiment_labels'),
    ]

    operations = [
        migrations.AddConstraint(
            model_name='dimsentiment',
            constraint=models.UniqueConstraint(fields=('label',), name='dim_sentiment_label_unique'),
        ),
    ]
