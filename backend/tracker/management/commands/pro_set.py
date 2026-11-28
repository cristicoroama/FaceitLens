from django.core.management.base import BaseCommand

from tracker import faceit, pros
from tracker.models import ProPlayer


class Command(BaseCommand):
    help = 'Set a pro by hand: python manage.py pro_set akkaman321 "BC.Game" --name s1mple --lock'

    def add_arguments(self, parser):
        parser.add_argument("nickname")
        parser.add_argument("team")
        parser.add_argument("--name", default="")
        parser.add_argument("--page", default="")
        parser.add_argument("--lock", action="store_true")
        parser.add_argument("--remove", action="store_true")

    def handle(self, *args, **o):
        nick = o["nickname"].strip()
        row = ProPlayer.objects.filter(faceit_nickname__iexact=nick).first()
        if o["remove"]:
            if row:
                row.delete()
            pros.refresh()
            self.stdout.write(f"removed {nick}")
            return
        pid = ""
        try:
            pid = faceit.get_player_by_nickname(nick).get("player_id") or ""
        except faceit.FaceitError:
            self.stdout.write(f"warning: {nick} not found on FACEIT")
        row = row or ProPlayer(faceit_nickname=nick)
        row.name = o["name"] or row.name or nick
        row.team = o["team"]
        row.active = True
        if pid:
            row.faceit_player_id = pid
        if o["page"]:
            row.liquipedia = o["page"]
        if o["lock"]:
            row.locked = True
        row.save()
        pros.refresh()
        self.stdout.write(f"{row.name} ({nick}) → {row.team}{' [locked]' if row.locked else ''}")
