import datetime
import re

from django.db import migrations

STAGE1 = {
    "FlyQuest": (3, 0, "30"), "Ninjas in Pyjamas": (3, 0, "30"),
    "Team Liquid": (3, 1, "adv"), "Eternal Fire": (3, 1, "adv"), "PARIVISION": (3, 1, "adv"),
    "Imperial Esports": (3, 2, "adv"), "Lynn Vision Gaming": (3, 2, "adv"), "100 Thieves": (3, 2, "adv"),
    "M80": (2, 3, "elim"), "Wildcard Gaming": (2, 3, "elim"), "Heroic": (2, 3, "elim"),
    "9z Team": (1, 3, "elim"), "FaZe Clan": (1, 3, "elim"), "Chinggis Warriors": (1, 3, "elim"),
    "DENDELE": (0, 3, "03"), "GOSH": (0, 3, "03"),
}
STAGE2 = [
    "FUT Esports", "Nemiga Gaming", "G2 Esports", "The One", "Natus Vincere", "Astralis", "The MongolZ", "MIBR",
    "FlyQuest", "Ninjas in Pyjamas", "Team Liquid", "Eternal Fire", "PARIVISION", "Imperial Esports",
    "Lynn Vision Gaming", "100 Thieves",
]


def _n(s):
    w = re.findall(r"[a-z0-9]+", (s or "").lower())
    core = [x for x in w if x not in {"team", "esports", "gaming", "clan"}] or w
    return "".join(core)


def forward(apps, schema_editor):
    Event = apps.get_model("tracker", "PickemEvent")
    Stage = apps.get_model("tracker", "PickemStage")
    Team = apps.get_model("tracker", "PickemTeam")
    ev = Event.objects.filter(slug="singapore-2026").first()
    if not ev:
        return
    utc = datetime.timezone.utc
    s1 = Stage.objects.filter(event=ev, order=1).first()
    if s1:
        by = {_n(t.name): t for t in Team.objects.filter(stage=s1)}
        for name, (w, l, res) in STAGE1.items():
            t = by.get(_n(name))
            if t:
                t.wins, t.losses, t.result = w, l, res
                t.save(update_fields=["wins", "losses", "result"])
    s2 = Stage.objects.filter(event=ev, order=2).first()
    if s2:
        s2.lock_at = datetime.datetime(2026, 11, 28, 4, 0, tzinfo=utc)
        s2.save(update_fields=["lock_at"])
        if not Team.objects.filter(stage=s2).exists():
            for i, name in enumerate(STAGE2, 1):
                Team.objects.create(stage=s2, name=name, seed=i)
    s3 = Stage.objects.filter(event=ev, order=3).first()
    if s3:
        s3.lock_at = datetime.datetime(2026, 12, 2, 4, 0, tzinfo=utc)
        s3.save(update_fields=["lock_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0032_demo_utility_economy"),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
