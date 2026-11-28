from django.core.management.base import BaseCommand

from tracker import pickem_sync
from tracker.models import PickemStage


class Command(BaseCommand):
    help = "Pull Major Pick'em results (and the next stage's teams) from Liquipedia."

    def add_arguments(self, parser):
        parser.add_argument("--event", default=None)
        parser.add_argument("--stage", type=int, default=None)
        parser.add_argument("--page", default=None)
        parser.add_argument("--no-create", action="store_true")

    def handle(self, *args, **o):
        if o["stage"]:
            qs = PickemStage.objects.filter(order=o["stage"], event__active=True)
            if o["event"]:
                qs = qs.filter(event__slug=o["event"])
            log = []
            for st in qs:
                log += pickem_sync.sync_stage(st, create=not o["no_create"], page=o["page"])
        else:
            log = pickem_sync.sync_event(o["event"], create=not o["no_create"])
        self.stdout.write("\n".join(log) or "Nothing to do.")
