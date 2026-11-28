from datetime import datetime, timezone as dt_timezone

from django.db import migrations

ENTRIES = [
    (
        "Fixed: player profiles showing a blank page",
        "fix",
        (2026, 11, 28, 20),
        """For a short while today, opening a player profile showed an empty black page instead of the stats.
The cause was a bug in the new profile header, introduced with today's update. It's fixed now.
If a profile still looks blank for you, do a hard refresh (Ctrl+F5) so your browser loads the new version.
Sorry about that, and thanks to everyone who kept using the site while it was broken.""",
    ),
    (
        "Profile views, popular players, pro teams and playtime",
        "feature",
        (2026, 11, 28, 19),
        """Every profile now shows how many people have viewed it on Faceit-Lens. Each visitor counts once per day.
The home page has a Popular players row: the most viewed profiles this week plus a few well-known pros.
Pro players now show their current team next to their name, with data from Liquipedia.
The profile header shows CS2 playtime. If Steam hours are private, it's estimated from the player's FACEIT matches at about 45 minutes per match.
Favorites and recently searched players now show their country flag.""",
    ),
]


def seed(apps, schema_editor):
    ChangelogEntry = apps.get_model("tracker", "ChangelogEntry")
    for title, kind, (y, m, d, h), body in ENTRIES:
        ChangelogEntry.objects.get_or_create(
            title=title,
            defaults={
                "kind": kind,
                "highlight": False,
                "body": body.strip(),
                "published": True,
                "published_at": datetime(y, m, d, h, 0, tzinfo=dt_timezone.utc),
            },
        )


def unseed(apps, schema_editor):
    ChangelogEntry = apps.get_model("tracker", "ChangelogEntry")
    ChangelogEntry.objects.filter(title__in=[e[0] for e in ENTRIES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0035_pro_players"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
