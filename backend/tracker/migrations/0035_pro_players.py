from django.db import migrations, models

SEED = [
    ("donk", "donk666", "Team Spirit", "Donk"),
    ("ZywOo", "ZywOo", "Team Vitality", "ZywOo"),
    ("ropz", "ropz", "Team Vitality", "Ropz"),
    ("m0NESY", "m0NESY", "Team Falcons", "M0NESY"),
    ("s1mple", "akkaman321", "BC.Game", "S1mple"),
]


def seed(apps, schema_editor):
    ProPlayer = apps.get_model("tracker", "ProPlayer")
    for name, nick, team, page in SEED:
        ProPlayer.objects.get_or_create(faceit_nickname=nick, defaults={"name": name, "team": team, "liquipedia": page})


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0034_player_views"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProPlayer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("faceit_nickname", models.CharField(db_index=True, max_length=100)),
                ("faceit_player_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("team", models.CharField(blank=True, max_length=100)),
                ("liquipedia", models.CharField(blank=True, max_length=200)),
                ("active", models.BooleanField(default=True)),
                ("locked", models.BooleanField(default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["team", "name"]},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
