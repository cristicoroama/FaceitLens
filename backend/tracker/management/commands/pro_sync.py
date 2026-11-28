from django.core.management.base import BaseCommand

from tracker import pros


class Command(BaseCommand):
    help = 'Update pro players and their teams from Liquipedia. Example: python manage.py pro_sync --teams "Team Spirit, MOUZ"'

    def add_arguments(self, parser):
        parser.add_argument("--teams", default="")
        parser.add_argument("--dry", action="store_true")

    def handle(self, *args, **o):
        teams = [t.strip() for t in o["teams"].split(",") if t.strip()] or None
        for line in pros.sync(teams=teams, dry=o["dry"]):
            self.stdout.write(line)
