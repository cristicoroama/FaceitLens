from django.core.management.base import BaseCommand, CommandError

from tracker import pickem_sync
from tracker.models import PickemStage, PickemTeam


class Command(BaseCommand):
    help = (
        "Set Pick'em results by hand. Examples:\n"
        '  python manage.py pickem_set 1 --results "FaZe=3-0, Heroic=3-1, M80=0-3"\n'
        '  python manage.py pickem_set 2 --teams "Team A, Team B, ..."   (16 names, round 1 = 1v9, 2v10, ...)'
    )

    def add_arguments(self, parser):
        parser.add_argument("stage", type=int)
        parser.add_argument("--event", default=None)
        parser.add_argument("--results", default="")
        parser.add_argument("--teams", default="")

    def handle(self, *args, **o):
        qs = PickemStage.objects.filter(order=o["stage"], event__active=True)
        if o["event"]:
            qs = qs.filter(event__slug=o["event"])
        stage = qs.order_by("-event__created_at").first()
        if not stage:
            raise CommandError("No such stage.")
        if o["teams"]:
            names = [n.strip() for n in o["teams"].split(",") if n.strip()]
            if stage.teams.exists():
                raise CommandError("This stage already has teams. Delete them in admin first.")
            for i, n in enumerate(names, 1):
                PickemTeam.objects.create(stage=stage, name=n, seed=i)
            self.stdout.write(f"Created {len(names)} teams for {stage}.")
        if o["results"]:
            rec = pickem_sync.parse_manual(o["results"])
            if not rec:
                raise CommandError('Use the format "Team=3-1, Other=0-3".')
            self.stdout.write("\n".join(pickem_sync.apply_records(stage, rec)) or "No changes.")
