from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]

    operations = [
        migrations.AddField("fooditem", "source_record_id", models.CharField(blank=True, max_length=120)),
        migrations.AddField("fooditem", "dataset_name", models.CharField(blank=True, max_length=200)),
        migrations.AddField("fooditem", "dataset_version", models.CharField(blank=True, max_length=120)),
        migrations.AddField("fooditem", "license_name", models.CharField(blank=True, max_length=120)),
        migrations.AddField("fooditem", "license_url", models.URLField(blank=True)),
        migrations.AddField("fooditem", "source_retrieved_at", models.DateField(blank=True, null=True)),
        migrations.AddField("fooditem", "permission_reference", models.URLField(blank=True)),
    ]
