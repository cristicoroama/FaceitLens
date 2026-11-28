from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0033_pickem_singapore_stage2"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlayerView",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("player_id", models.CharField(max_length=64, unique=True)),
                ("nickname", models.CharField(max_length=100)),
                ("views", models.PositiveIntegerField(default=0)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="PlayerViewDay",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField(db_index=True)),
                ("player_id", models.CharField(max_length=64)),
                ("nickname", models.CharField(max_length=100)),
                ("views", models.PositiveIntegerField(default=0)),
            ],
            options={"unique_together": {("day", "player_id")}},
        ),
    ]
