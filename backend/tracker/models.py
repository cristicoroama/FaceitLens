from django.conf import settings
from django.db import models
from django.utils import timezone


class SteamProfile(models.Model):
    """Steam identity attached to a Django user (created on first Steam sign-in)."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="steam_profile"
    )
    steamid = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=100, blank=True)     # Steam persona name
    avatar = models.URLField(blank=True)                    # Steam avatar (full size)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or self.steamid


class FeedbackItem(models.Model):
    """A bug report or idea posted by a signed-in user.

    Deliberately public and votable: most people who hit a bug will never open
    a GitHub issue, and a vote count tells you what to build next far better
    than guessing does. Posting requires a Steam sign-in, which is enough
    friction to keep drive-by spam out without asking anyone to register.
    """

    KIND_CHOICES = [
        ("bug", "Bug"),
        ("idea", "Idea"),
        ("question", "Question"),
    ]

    # A public roadmap, effectively — people come back to see if their thing moved.
    STATUS_CHOICES = [
        ("open", "Open"),
        ("planned", "Planned"),
        ("in_progress", "In progress"),
        ("done", "Done"),
        ("declined", "Declined"),
        ("duplicate", "Duplicate"),
    ]

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="feedback_items", null=True, blank=True,
    )
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=4000, blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="idea")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")

    pinned = models.BooleanField(
        default=False, help_text="Keep at the top of the list, above vote order."
    )
    hidden = models.BooleanField(
        default=False, help_text="Hide from the public list without deleting it."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-pinned", "-created_at"]

    def __str__(self):
        return f"[{self.get_kind_display()}] {self.title}"

    @property
    def vote_count(self):
        return self.votes.count()

    @property
    def is_closed(self):
        return self.status in ("done", "declined", "duplicate")


class FeedbackVote(models.Model):
    """One upvote. The unique constraint is what makes it one-per-person."""

    item = models.ForeignKey(
        FeedbackItem, on_delete=models.CASCADE, related_name="votes"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feedback_votes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("item", "user")

    def __str__(self):
        return f"{self.user_id} ▲ {self.item_id}"


class FeedbackComment(models.Model):
    """A reply on a feedback item.

    `staff_reply` is set automatically for site staff so their answers can be
    highlighted — when someone reports a bug, seeing an official response is
    the whole reason they come back.
    """

    item = models.ForeignKey(
        FeedbackItem, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="feedback_comments", null=True, blank=True,
    )
    body = models.TextField(max_length=2000)
    staff_reply = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.item_id}: {self.body[:40]}"


class ChangelogEntry(models.Model):
    """A "What's New" post, written from the Django admin.

    Kept deliberately separate from Incident: incidents are "something is
    broken right now", these are "here's what got built". Both feed different
    pages and neither should drown out the other.
    """

    KIND_CHOICES = [
        ("feature", "New feature"),
        ("improvement", "Improvement"),
        ("fix", "Fix"),
        ("note", "Note"),
    ]

    title = models.CharField(max_length=120)
    body = models.TextField(
        blank=True,
        help_text="One idea per line — the page renders each line as a bullet.",
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="feature")
    published_at = models.DateTimeField(default=timezone.now)
    published = models.BooleanField(
        default=True, help_text="Untick to draft this without showing it on the site."
    )
    highlight = models.BooleanField(
        default=False,
        help_text="Pin to the top of the popup — use for the one thing you most want people to see.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-published_at", "-id"]
        verbose_name_plural = "Changelog entries"

    def __str__(self):
        return f"[{self.get_kind_display()}] {self.title}"

    @property
    def lines(self):
        """Body split into bullet lines, blanks dropped."""
        return [ln.strip(" -•\t") for ln in self.body.splitlines() if ln.strip()]


class UserProfile(models.Model):
    """The public-facing account: a stable handle, editable display info, an
    uploaded avatar, and the FACEIT account this user owns.

    The FACEIT link is established automatically at Steam sign-in: Steam hands
    us a cryptographically verified SteamID64, and FACEIT tells us which account
    that SteamID belongs to. Nobody can claim a profile that isn't theirs, so
    `faceit_verified` is real proof of ownership — not an honour system.

    Avatars live in the database as WebP bytes (~12KB each after resizing to
    256px). Render's filesystem is wiped on every deploy, so writing them to
    disk would silently lose every picture; Postgres persists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )

    # Stable public identity. Chosen once, used in the URL (/u/<handle>), and
    # deliberately NOT tied to the FACEIT nickname — people rename themselves on
    # FACEIT and we don't want their shared links to rot.
    handle = models.SlugField(max_length=30, unique=True, db_index=True)
    display_name = models.CharField(max_length=40, blank=True)
    bio = models.CharField(max_length=200, blank=True)

    avatar = models.BinaryField(null=True, blank=True, editable=True)
    avatar_updated = models.DateTimeField(null=True, blank=True)

    # The FACEIT account this user owns.
    faceit_nickname = models.CharField(max_length=100, blank=True, db_index=True)
    faceit_player_id = models.CharField(max_length=64, blank=True, db_index=True)
    faceit_verified = models.BooleanField(
        default=False,
        help_text="True when the link was proven through Steam rather than typed in by hand.",
    )

    is_public = models.BooleanField(
        default=True, help_text="Untick to hide this profile from /u/<handle>."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"@{self.handle}"

    @property
    def name(self):
        """Best display name available, in order of how much the user chose it."""
        if self.display_name:
            return self.display_name
        if self.faceit_nickname:
            return self.faceit_nickname
        steam = getattr(self.user, "steam_profile", None)
        if steam and steam.name:
            return steam.name
        return self.handle

    @property
    def has_avatar(self):
        return bool(self.avatar)


class ProfileReport(models.Model):
    """A user-submitted report about a public profile (bad name, bad picture).

    Public profiles with free-text names and uploaded images eventually attract
    something you don't want on your site. This gives people a way to flag it
    and gives you a queue in the admin to act on.
    """

    REASON_CHOICES = [
        ("avatar", "Inappropriate picture"),
        ("name", "Inappropriate name or bio"),
        ("impersonation", "Impersonating someone"),
        ("other", "Other"),
    ]

    profile = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name="reports"
    )
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, default="other")
    detail = models.CharField(max_length=300, blank=True)
    reporter_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.profile} — {self.get_reason_display()}"


class Notification(models.Model):
    """Something worth telling one signed-in user about.

    The site had no way to reach a visitor at all: every feature waited for
    someone to remember to come back. This is the store that changes that —
    detection already existed (the ban cron has been finding bans for months),
    it just had nobody to tell.

    Deliberately transport-agnostic. Rows land here first and the bell in the
    topbar reads them; a Discord or email sender added later delivers the same
    rows rather than growing its own parallel notion of what happened.
    """

    KIND_CHOICES = [
        ("ban", "Ban on a followed player"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="ban")
    title = models.CharField(max_length=140)
    body = models.CharField(max_length=240, blank=True)
    # An in-site path ("/player/s1mple"), never an absolute URL: these are
    # rendered as router links, and a full URL would leave the SPA.
    link = models.CharField(max_length=200, blank=True)
    read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    # One event, one row per user, forever. Two things create BanRecords — the
    # cron and a profile view — and a retry or a race between them must not
    # notify the same person twice about the same ban.
    dedupe = models.CharField(max_length=140)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("user", "dedupe")
        indexes = [models.Index(fields=["user", "read"])]

    def __str__(self):
        return f"{self.user_id}: {self.title}"


class Favorite(models.Model):
    """A user's favorited FACEIT nickname (synced across devices when signed in)."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites"
    )
    nickname = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "nickname")

    def __str__(self):
        return f"{self.user_id} ★ {self.nickname}"


class TrackedPlayer(models.Model):
    """A player we've seen searched - used for the snapshot cron and recents."""
    player_id = models.CharField(max_length=64, unique=True)
    nickname = models.CharField(max_length=100)
    added_at = models.DateTimeField(auto_now_add=True)
    last_searched = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.nickname


class BanRecord(models.Model):
    """A ban we've observed on a searched/tracked player. The 'recent bans' feed
    is built from these — populated as banned players get looked up, and by the
    check_bans management command re-scanning tracked players."""
    player_id = models.CharField(max_length=64, db_index=True)
    nickname = models.CharField(max_length=100)
    avatar = models.URLField(blank=True)
    ban_type = models.CharField(max_length=64, blank=True)   # e.g. smurfing, cheating
    reason = models.CharField(max_length=200, blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("player_id", "ban_type")
        ordering = ["-detected_at"]

    def __str__(self):
        return f"{self.nickname} — {self.ban_type or 'ban'}"


class EloSnapshot(models.Model):
    """One ELO reading for a player on a given day (built by the cron job)."""
    player_id = models.CharField(max_length=64, db_index=True)
    elo = models.IntegerField()
    date = models.DateField()

    class Meta:
        unique_together = ("player_id", "date")
        ordering = ["date"]

    def __str__(self):
        return f"{self.player_id} @ {self.date}: {self.elo}"


class NicknameHistory(models.Model):
    """Nicknames we've seen for a player over time (built going forward)."""
    player_id = models.CharField(max_length=64, db_index=True)
    nickname = models.CharField(max_length=100)
    first_seen = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("player_id", "nickname")
        ordering = ["first_seen"]

    def __str__(self):
        return f"{self.player_id}: {self.nickname}"


class GameScore(models.Model):
    """Leaderboard scores for the on-site minigames."""
    game = models.CharField(max_length=20, db_index=True)  # "price" | "trivia"
    name = models.CharField(max_length=24)
    score = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-score", "created_at"]

    def __str__(self):
        return f"{self.game} · {self.name}: {self.score}"


class ParsedMatch(models.Model):
    """
    A FACEIT match whose demo we've already downloaded + parsed. Parsing is
    expensive, so we store the result and never parse the same match twice.
    """
    match_id = models.CharField(max_length=64, unique=True)
    map_name = models.CharField(max_length=40, blank=True)
    rounds = models.IntegerField(default=0)
    finished_at = models.DateTimeField(null=True, blank=True)
    parsed_at = models.DateTimeField(auto_now_add=True)
    economy = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.match_id} ({self.map_name}, {self.rounds}r)"


class DemoPlayerStat(models.Model):
    """
    Real per-player stats for one parsed match — the data the FACEIT API does
    not expose (HLTV Rating 2.0, KAST, opening duels, clutches, trades, utility).
    Keyed by SteamID64 so it joins to a FACEIT player's game_player_id.
    """
    match = models.ForeignKey(ParsedMatch, on_delete=models.CASCADE, related_name="players")
    steamid = models.CharField(max_length=32, db_index=True)
    name = models.CharField(max_length=64, blank=True)

    rounds = models.IntegerField(default=0)
    kills = models.IntegerField(default=0)
    deaths = models.IntegerField(default=0)
    assists = models.IntegerField(default=0)
    hs_kills = models.IntegerField(default=0)
    damage = models.FloatField(default=0.0)           # total (for correct ADR re-aggregation)
    kast_rounds = models.IntegerField(default=0)
    rating = models.FloatField(default=0.0)           # per-match HLTV 2.0
    opening_kills = models.IntegerField(default=0)
    opening_deaths = models.IntegerField(default=0)
    opening_wins = models.IntegerField(default=0)
    trade_kills = models.IntegerField(default=0)
    traded_deaths = models.IntegerField(default=0)
    flash_assists = models.IntegerField(default=0)
    enemies_flashed = models.IntegerField(default=0)
    blind_time = models.FloatField(default=0.0)
    clutch_attempts = models.IntegerField(default=0)
    clutch_won = models.IntegerField(default=0)
    impact = models.FloatField(default=0.0)
    rounds_won = models.IntegerField(default=0)
    flashes_thrown = models.IntegerField(default=0)
    smokes_thrown = models.IntegerField(default=0)
    he_thrown = models.IntegerField(default=0)
    molotovs_thrown = models.IntegerField(default=0)
    teammates_flashed = models.IntegerField(default=0)
    he_damage = models.FloatField(default=0.0)
    fire_damage = models.FloatField(default=0.0)
    deaths_with_utility = models.IntegerField(default=0)
    unused_utility_value = models.IntegerField(default=0)
    equip_value = models.FloatField(default=0.0)
    pistol_rounds = models.IntegerField(default=0)
    pistol_wins = models.IntegerField(default=0)
    eco_rounds = models.IntegerField(default=0)
    eco_wins = models.IntegerField(default=0)
    force_rounds = models.IntegerField(default=0)
    force_wins = models.IntegerField(default=0)
    full_buy_rounds = models.IntegerField(default=0)
    full_buy_wins = models.IntegerField(default=0)
    save_rounds = models.IntegerField(default=0)
    broken_eco_rounds = models.IntegerField(default=0)

    class Meta:
        unique_together = ("match", "steamid")
        indexes = [models.Index(fields=["steamid"])]

    def __str__(self):
        return f"{self.name} @ {self.match_id}: {self.rating}"


# Shared choices for incidents and their updates.
INCIDENT_STATUS_CHOICES = [
    ("investigating", "Investigating"),
    ("identified", "Identified"),
    ("monitoring", "Monitoring"),
    ("resolved", "Resolved"),
]

INCIDENT_IMPACT_CHOICES = [
    ("minor", "Minor"),
    ("major", "Major"),
    ("critical", "Critical"),
    ("maintenance", "Maintenance"),
]


class Incident(models.Model):
    """A status-page incident, editable from the Django admin. The public status
    feed (/api/incidents/) is built from these plus their timestamped updates."""

    title = models.CharField(max_length=200)
    component = models.CharField(max_length=100, help_text="e.g. FACEIT Data API")
    endpoint = models.CharField(
        max_length=120, blank=True, help_text="Optional, e.g. open.faceit.com"
    )
    impact = models.CharField(
        max_length=20, choices=INCIDENT_IMPACT_CHOICES, default="minor"
    )
    status = models.CharField(
        max_length=20, choices=INCIDENT_STATUS_CHOICES, default="investigating"
    )
    started = models.DateTimeField(default=timezone.now)
    resolved = models.DateTimeField(
        null=True, blank=True, help_text="Set when the incident is over."
    )
    published = models.BooleanField(
        default=True, help_text="Untick to hide this incident from the public status page."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started"]

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title}"

    @property
    def is_active(self):
        return self.status != "resolved"


class IncidentUpdate(models.Model):
    """One timestamped update inside an incident's timeline (newest first)."""

    incident = models.ForeignKey(
        Incident, on_delete=models.CASCADE, related_name="updates"
    )
    status = models.CharField(
        max_length=20, choices=INCIDENT_STATUS_CHOICES, default="investigating"
    )
    at = models.DateTimeField(default=timezone.now)
    text = models.TextField()

    class Meta:
        ordering = ["-at"]

    def __str__(self):
        return f"{self.incident_id} · {self.get_status_display()} @ {self.at:%Y-%m-%d %H:%M}"


class AllstarClip(models.Model):
    """An Allstar.gg highlight clip we requested and/or were notified about via
    webhook. Rows are pre-created on request (status 'Requested', with the
    faceit match + steamid we know) and then filled in as Allstar sends
    Submitted / Processed / OnDemand / Error webhook events."""

    clip_id = models.CharField(max_length=64, blank=True, default="", db_index=True)  # Allstar _id
    request_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    steamid = models.CharField(max_length=32, blank=True, default="", db_index=True)
    match_id = models.CharField(max_length=64, blank=True, default="", db_index=True)  # our FACEIT match id

    status = models.CharField(max_length=20, blank=True, default="")  # Requested/Submitted/Processed/OnDemand/Error
    on_demand = models.BooleanField(default=False)

    title = models.CharField(max_length=200, blank=True, default="")
    clip_url = models.URLField(max_length=500, blank=True, default="")
    thumb = models.URLField(max_length=500, blank=True, default="")
    snapshot = models.URLField(max_length=500, blank=True, default="")
    demo_url = models.URLField(max_length=1000, blank=True, default="")

    round_number = models.IntegerField(null=True, blank=True)
    length = models.FloatField(null=True, blank=True)
    cs_map = models.CharField(max_length=40, blank=True, default="")
    kills = models.CharField(max_length=8, blank=True, default="")
    weapons = models.CharField(max_length=100, blank=True, default="")
    headshots = models.CharField(max_length=8, blank=True, default="")

    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["steamid", "status"])]

    def __str__(self):
        return f"{self.steamid} · {self.status} · {self.title or self.match_id}"


# ---------------------------------------------------------------------------
# Anonymous traffic
#
# Cookieless by design: a visitor is identified by a hash of IP + user agent
# mixed with a salt that is regenerated every day and never reused. Yesterday's
# hashes therefore can't be linked to today's, and no IP is ever written down,
# which is what keeps this out of consent-banner territory.
# ---------------------------------------------------------------------------

class VisitorSalt(models.Model):
    """The per-day secret that makes visitor hashes unlinkable across days.

    Kept in the database rather than the cache so a redeploy doesn't rotate the
    salt mid-day and count everyone twice.
    """
    day = models.DateField(unique=True)
    salt = models.CharField(max_length=64)

    def __str__(self):
        return f"salt {self.day}"


class VisitorDay(models.Model):
    """One row per distinct visitor per day. Counting rows gives uniques."""
    day = models.DateField(db_index=True)
    visitor = models.CharField(max_length=32)

    class Meta:
        unique_together = ("day", "visitor")
        indexes = [models.Index(fields=["day"])]

    def __str__(self):
        return f"{self.day} · {self.visitor[:8]}"


class PathDay(models.Model):
    """Request volume per URL route per day.

    `route` is the URL pattern (e.g. "api/player/<str:nickname>/"), not the
    literal path, so every player lookup aggregates into one row instead of one
    row per nickname.
    """
    day = models.DateField(db_index=True)
    route = models.CharField(max_length=200)
    hits = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("day", "route")
        ordering = ["-hits"]

    def __str__(self):
        return f"{self.day} · {self.route} · {self.hits}"


def new_overlay_token():
    """A URL-safe secret for a stream overlay.

    Top level rather than a method so Django can serialise it as a field
    default — migrations refuse lambdas and bound methods.
    """
    import secrets
    return secrets.token_urlsafe(18)[:24]


class StreamOverlay(models.Model):
    """A streamer's OBS overlay: what it shows, and the secret that opens it.

    The overlay is a page a stranger's browser loads — OBS is just a browser —
    so it can't sit behind a login. A random token in the URL is what keeps it
    private: the handle alone won't open it, and regenerating the token
    instantly kills every old link.

    There is no background worker behind this. The overlay page polls our API,
    and our API polls FACEIT only when someone actually asks — so a streamer
    who isn't live costs nothing at all.
    """

    profile = models.OneToOneField(
        "UserProfile", on_delete=models.CASCADE, related_name="overlay"
    )
    # The default matters: without it, creating an overlay from the Django
    # admin saved an empty token, and every row after the first collided on
    # the unique index. The view path always passed one explicitly, so this
    # only ever broke the admin — quietly, and only on the second attempt.
    # Module-level function, not a lambda: migrations have to serialise it.
    token = models.CharField(
        max_length=32, unique=True, db_index=True, default=new_overlay_token,
    )

    show_elo = models.BooleanField(default=True)
    show_session = models.BooleanField(
        default=True, help_text="Wins/losses and ELO change since the stream started."
    )
    show_match = models.BooleanField(
        default=True, help_text="The map and score of the match in progress."
    )
    show_brand = models.BooleanField(
        default=True, help_text="The small faceit-lens.com credit."
    )

    # Set when the streamer presses "start session" — or on the first poll of
    # the day if they never do. Everything session-scoped counts from here.
    look = models.CharField(
        max_length=120, blank=True, default="",
        help_text="Saved appearance as a query string, e.g. ?a=4aa8ff&s=120. "
                  "The overlay reads its look from the URL, so this is only "
                  "the default the customiser reopens with.",
    )
    session_started = models.DateTimeField(null=True, blank=True)
    session_start_elo = models.IntegerField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(
        null=True, blank=True, help_text="Last time the overlay actually polled."
    )

    def __str__(self):
        return f"overlay for {self.profile.handle}"

    @staticmethod
    def new_token():
        import secrets
        return secrets.token_urlsafe(18)[:24]


def _ticket_ref():
    import secrets
    return "FL-" + secrets.token_hex(3).upper()


class SupportTicket(models.Model):
    CATEGORY = [
        ("support", "Support"),
        ("bug", "Bug report"),
        ("api", "API access request"),
        ("data", "Data correction"),
        ("other", "Other"),
    ]
    STATUS = [
        ("open", "Open"),
        ("waiting", "Waiting on user"),
        ("progress", "In progress"),
        ("resolved", "Resolved"),
        ("rejected", "Rejected"),
    ]

    ref = models.CharField(max_length=16, unique=True, default=_ticket_ref, db_index=True)
    email = models.EmailField(db_index=True)
    category = models.CharField(max_length=16, choices=CATEGORY, default="support")
    subject = models.CharField(max_length=160)
    body = models.TextField()
    status = models.CharField(max_length=16, choices=STATUS, default="open", db_index=True)

    api_use_case = models.TextField(blank=True)
    api_expected_rpm = models.PositiveIntegerField(null=True, blank=True)
    api_project_url = models.URLField(blank=True)

    ip_hash = models.CharField(max_length=64, blank=True, db_index=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.ref} [{self.status}] {self.subject[:50]}"


class TicketMessage(models.Model):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    body = models.TextField()
    from_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        who = "staff" if self.from_staff else "user"
        return f"{self.ticket.ref} ({who}) {self.body[:40]}"


def _api_key():
    import secrets
    return "fl_" + secrets.token_urlsafe(32)


class ApiKey(models.Model):
    key = models.CharField(max_length=64, unique=True, default=_api_key, db_index=True)
    label = models.CharField(max_length=120)
    email = models.EmailField(db_index=True)
    ticket = models.ForeignKey(
        SupportTicket, on_delete=models.SET_NULL, null=True, blank=True, related_name="api_keys"
    )
    active = models.BooleanField(default=True, db_index=True)
    rate_per_minute = models.PositiveIntegerField(default=60)
    rate_per_day = models.PositiveIntegerField(default=10000)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    request_count = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        state = "active" if self.active else "revoked"
        return f"{self.label} ({state})"

    @property
    def masked(self):
        return f"{self.key[:6]}…{self.key[-4:]}"


class PickemEvent(models.Model):
    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class PickemStage(models.Model):
    event = models.ForeignKey(PickemEvent, on_delete=models.CASCADE, related_name="stages")
    order = models.PositiveSmallIntegerField(default=1)
    name = models.CharField(max_length=60)
    lock_at = models.DateTimeField()
    picks_30 = models.PositiveSmallIntegerField(default=2)
    picks_03 = models.PositiveSmallIntegerField(default=2)
    picks_adv = models.PositiveSmallIntegerField(default=6)

    class Meta:
        ordering = ["event", "order"]
        unique_together = [("event", "order")]

    def __str__(self):
        return f"{self.event.name} · {self.name}"

    @property
    def locked(self):
        return timezone.now() >= self.lock_at


class PickemTeam(models.Model):
    RESULT_CHOICES = [
        ("", "Pending"),
        ("30", "3-0"),
        ("adv", "Advanced 3-1 / 3-2"),
        ("elim", "Eliminated 1-3 / 2-3"),
        ("03", "0-3"),
    ]
    stage = models.ForeignKey(PickemStage, on_delete=models.CASCADE, related_name="teams")
    name = models.CharField(max_length=60)
    logo = models.URLField(blank=True)
    seed = models.PositiveSmallIntegerField(default=0)
    wins = models.PositiveSmallIntegerField(default=0)
    losses = models.PositiveSmallIntegerField(default=0)
    result = models.CharField(max_length=4, choices=RESULT_CHOICES, blank=True, default="")

    class Meta:
        ordering = ["stage", "seed", "name"]

    def __str__(self):
        return f"{self.name} ({self.stage.name})"


class PickemEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pickem_entries")
    stage = models.ForeignKey(PickemStage, on_delete=models.CASCADE, related_name="entries")
    picks = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "stage")]


class PickemLeague(models.Model):
    event = models.ForeignKey(PickemEvent, on_delete=models.CASCADE, related_name="leagues")
    name = models.CharField(max_length=40)
    code = models.CharField(max_length=8, unique=True, db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_leagues")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} [{self.code}]"


class PickemLeagueMember(models.Model):
    league = models.ForeignKey(PickemLeague, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pickem_leagues")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("league", "user")]


class LiveMatchState(models.Model):
    player_id = models.CharField(max_length=64, db_index=True)
    match_id = models.CharField(max_length=64)
    state = models.CharField(max_length=12)
    payload = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("player_id", "match_id")]


class SeasonSnapshot(models.Model):
    player_id = models.CharField(max_length=64, db_index=True)
    nickname = models.CharField(max_length=100)
    season = models.PositiveSmallIntegerField()
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("player_id", "season")]


class PlayerSuppression(models.Model):
    """A player who asked not to be shown. Kept minimal on purpose: identifiers only."""
    player_id = models.CharField(max_length=64, blank=True, db_index=True)
    steamid = models.CharField(max_length=32, blank=True, db_index=True)
    nicknames = models.TextField(blank=True, help_text="Lowercase nicknames, one per line")
    note = models.CharField(max_length=200, blank=True, help_text="Internal reference only, no personal data")
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Suppression #{self.pk}"

    def nickname_list(self):
        return [n.strip().lower() for n in (self.nicknames or "").splitlines() if n.strip()]


class DiscordLink(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="discord_link")
    discord_id = models.CharField(max_length=32, unique=True)
    linked_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Discord link #{self.pk}"


class DiscordLinkCode(models.Model):
    code = models.CharField(max_length=12, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="discord_codes")
    expires_at = models.DateTimeField()


class BotState(models.Model):
    key = models.CharField(max_length=40, unique=True)
    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)


class DemoParseRequest(models.Model):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("processing", "Processing"),
        ("done", "Done"),
        ("failed", "Failed"),
    ]

    match_id = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="queued", db_index=True)
    requested_ip = models.CharField(max_length=64, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="demo_parse_requests",
    )
    error = models.TextField(blank=True)
    attempts = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.match_id} [{self.status}]"


class PlayerMeta(models.Model):
    player_id = models.CharField(max_length=64, unique=True)
    nickname = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=16, blank=True, db_index=True)
    skill_level = models.PositiveSmallIntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.nickname or self.player_id} [{self.region}]"


class PlayerGoal(models.Model):
    METRIC_CHOICES = [
        ("elo", "ELO"),
        ("kd", "K/D"),
        ("hs", "Headshot %"),
        ("adr", "ADR"),
        ("winrate", "Win rate"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="player_goals"
    )
    metric = models.CharField(max_length=12, choices=METRIC_CHOICES)
    target = models.FloatField()
    start_value = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    achieved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user_id}: {self.metric} -> {self.target}"


class BanCheckState(models.Model):
    player_id = models.CharField(max_length=64, unique=True)
    nickname = models.CharField(max_length=100, blank=True)
    banned = models.BooleanField(default=False)
    ban_type = models.CharField(max_length=64, blank=True)
    ban_started = models.DateTimeField(null=True, blank=True)
    checked_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return f"{self.nickname or self.player_id}: {'banned' if self.banned else 'clean'}"


class EncounterBan(models.Model):
    RELATION_CHOICES = [
        ("opponent", "Opponent"),
        ("teammate", "Teammate"),
    ]

    owner_player_id = models.CharField(max_length=64, db_index=True)
    player_id = models.CharField(max_length=64)
    nickname = models.CharField(max_length=100)
    avatar = models.URLField(blank=True)
    relation = models.CharField(max_length=10, choices=RELATION_CHOICES, default="opponent")
    match_id = models.CharField(max_length=64, blank=True)
    match_url = models.CharField(max_length=300, blank=True)
    played_at = models.DateTimeField(null=True, blank=True)
    ban_type = models.CharField(max_length=64, blank=True)
    ban_started = models.DateTimeField(null=True, blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner_player_id", "player_id", "ban_type")
        ordering = ["-detected_at"]

    def __str__(self):
        return f"{self.owner_player_id} met {self.nickname} ({self.ban_type})"


class PlayerView(models.Model):
    player_id = models.CharField(max_length=64, unique=True)
    nickname = models.CharField(max_length=100)
    views = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.nickname}: {self.views}"


class PlayerViewDay(models.Model):
    day = models.DateField(db_index=True)
    player_id = models.CharField(max_length=64)
    nickname = models.CharField(max_length=100)
    views = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("day", "player_id")

    def __str__(self):
        return f"{self.day} {self.nickname}: {self.views}"


class ProPlayer(models.Model):
    name = models.CharField(max_length=100)
    faceit_nickname = models.CharField(max_length=100, db_index=True)
    faceit_player_id = models.CharField(max_length=64, blank=True, db_index=True)
    team = models.CharField(max_length=100, blank=True)
    liquipedia = models.CharField(max_length=200, blank=True)
    active = models.BooleanField(default=True)
    locked = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["team", "name"]

    def __str__(self):
        return f"{self.name} ({self.team or 'no team'})"


class EmailIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_identity")
    email = models.EmailField(unique=True)
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.email}{'' if self.verified else ' (unverified)'}"
