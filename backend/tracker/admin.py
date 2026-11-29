from django.contrib import admin

from .models import (
    TrackedPlayer,
    EloSnapshot,
    NicknameHistory,
    GameScore,
    ParsedMatch,
    DemoPlayerStat,
    SteamProfile,
    Favorite,
    SupportTicket,
    TicketMessage,
    ApiKey,
)


@admin.register(SteamProfile)
class SteamProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "steamid", "user", "created_at")
    search_fields = ("name", "steamid")
    ordering = ("-created_at",)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("nickname", "user", "created_at")
    search_fields = ("nickname",)
    ordering = ("-created_at",)


from .models import BanRecord  # noqa: E402


@admin.register(BanRecord)
class BanRecordAdmin(admin.ModelAdmin):
    list_display = ("nickname", "ban_type", "player_id", "detected_at")
    search_fields = ("nickname", "player_id", "ban_type")
    list_filter = ("ban_type",)
    ordering = ("-detected_at",)


@admin.register(TrackedPlayer)
class TrackedPlayerAdmin(admin.ModelAdmin):
    list_display = ("nickname", "player_id", "added_at", "last_searched")
    search_fields = ("nickname", "player_id")
    ordering = ("-last_searched",)


@admin.register(EloSnapshot)
class EloSnapshotAdmin(admin.ModelAdmin):
    list_display = ("player_id", "elo", "date")
    search_fields = ("player_id",)
    list_filter = ("date",)
    ordering = ("-date",)


@admin.register(NicknameHistory)
class NicknameHistoryAdmin(admin.ModelAdmin):
    list_display = ("nickname", "player_id", "first_seen")
    search_fields = ("nickname", "player_id")
    ordering = ("-first_seen",)


@admin.register(GameScore)
class GameScoreAdmin(admin.ModelAdmin):
    list_display = ("name", "game", "score", "created_at")
    list_filter = ("game",)
    search_fields = ("name",)
    ordering = ("-score",)


class DemoPlayerStatInline(admin.TabularInline):
    model = DemoPlayerStat
    extra = 0
    can_delete = False


@admin.register(ParsedMatch)
class ParsedMatchAdmin(admin.ModelAdmin):
    list_display = ("match_id", "map_name", "rounds", "finished_at", "parsed_at")
    search_fields = ("match_id", "map_name")
    list_filter = ("map_name",)
    ordering = ("-parsed_at",)
    inlines = [DemoPlayerStatInline]


@admin.register(DemoPlayerStat)
class DemoPlayerStatAdmin(admin.ModelAdmin):
    list_display = ("name", "steamid", "match", "kills", "deaths", "rating")
    search_fields = ("name", "steamid")
    ordering = ("-rating",)


from .models import Incident, IncidentUpdate  # noqa: E402


class IncidentUpdateInline(admin.TabularInline):
    model = IncidentUpdate
    extra = 1
    fields = ("at", "status", "text")
    ordering = ("-at",)


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("title", "component", "impact", "status", "started", "resolved", "published")
    list_filter = ("status", "impact", "published")
    list_editable = ("impact", "status", "published")
    search_fields = ("title", "component", "endpoint")
    ordering = ("-started",)
    date_hierarchy = "started"
    inlines = [IncidentUpdateInline]
    fields = (
        "title", "component", "endpoint",
        ("impact", "status"),
        ("started", "resolved"),
        "published",
    )


@admin.register(IncidentUpdate)
class IncidentUpdateAdmin(admin.ModelAdmin):
    list_display = ("incident", "status", "at")
    list_filter = ("status",)
    ordering = ("-at",)


# --- Feedback board --------------------------------------------------------

from django.utils.html import format_html as _fh  # noqa: E402

from .models import FeedbackComment, FeedbackItem, FeedbackVote  # noqa: E402


class FeedbackCommentInline(admin.TabularInline):
    model = FeedbackComment
    extra = 1
    fields = ("author", "body", "staff_reply", "hidden", "created_at")
    readonly_fields = ("created_at",)


@admin.register(FeedbackItem)
class FeedbackItemAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "status", "vote_total", "comment_total",
                    "author", "pinned", "hidden", "created_at")
    list_filter = ("status", "kind", "pinned", "hidden", "created_at")
    list_editable = ("status", "pinned", "hidden")
    search_fields = ("title", "body", "author__username")
    ordering = ("-pinned", "-created_at")
    date_hierarchy = "created_at"
    readonly_fields = ("author", "created_at", "updated_at")
    inlines = [FeedbackCommentInline]
    actions = ["mark_planned", "mark_in_progress", "mark_done", "mark_declined"]

    def get_queryset(self, request):
        from django.db.models import Count
        return super().get_queryset(request).annotate(
            _votes=Count("votes", distinct=True),
            _comments=Count("comments", distinct=True),
        )

    @admin.display(description="Votes", ordering="_votes")
    def vote_total(self, obj):
        return _fh("<b>{}</b>", obj._votes)

    @admin.display(description="Comments", ordering="_comments")
    def comment_total(self, obj):
        return obj._comments

    def _set(self, request, queryset, status, word):
        n = queryset.update(status=status)
        self.message_user(request, f"Marked {n} item(s) as {word}.")

    @admin.action(description="Mark as Planned")
    def mark_planned(self, request, qs): self._set(request, qs, "planned", "planned")

    @admin.action(description="Mark as In progress")
    def mark_in_progress(self, request, qs): self._set(request, qs, "in_progress", "in progress")

    @admin.action(description="Mark as Done")
    def mark_done(self, request, qs): self._set(request, qs, "done", "done")

    @admin.action(description="Mark as Declined")
    def mark_declined(self, request, qs): self._set(request, qs, "declined", "declined")


@admin.register(FeedbackComment)
class FeedbackCommentAdmin(admin.ModelAdmin):
    list_display = ("item", "author", "short_body", "staff_reply", "hidden", "created_at")
    list_filter = ("staff_reply", "hidden", "created_at")
    list_editable = ("hidden",)
    search_fields = ("body", "author__username", "item__title")
    ordering = ("-created_at",)

    @admin.display(description="Comment")
    def short_body(self, obj):
        return obj.body[:70] + ("…" if len(obj.body) > 70 else "")


@admin.register(FeedbackVote)
class FeedbackVoteAdmin(admin.ModelAdmin):
    list_display = ("item", "user", "created_at")
    ordering = ("-created_at",)
    search_fields = ("item__title", "user__username")


# --- Changelog ("What's New") ---------------------------------------------

from .models import ChangelogEntry  # noqa: E402


@admin.register(ChangelogEntry)
class ChangelogEntryAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "published_at", "published", "highlight")
    list_filter = ("kind", "published", "highlight")
    list_editable = ("published", "highlight")
    search_fields = ("title", "body")
    ordering = ("-published_at",)
    date_hierarchy = "published_at"
    fields = ("title", "kind", "body", ("published_at", "published"), "highlight")


# --- User profiles + moderation -------------------------------------------

from django.utils.html import format_html  # noqa: E402

from .models import ProfileReport, UserProfile  # noqa: E402


class ProfileReportInline(admin.TabularInline):
    model = ProfileReport
    extra = 0
    fields = ("reason", "detail", "reporter_ip", "created_at", "handled")
    readonly_fields = ("reason", "detail", "reporter_ip", "created_at")
    ordering = ("-created_at",)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = (
        "handle", "preview", "display_name", "faceit_nickname",
        "faceit_verified", "is_public", "open_reports", "created_at",
    )
    list_filter = ("faceit_verified", "is_public", "created_at")
    search_fields = ("handle", "display_name", "faceit_nickname", "faceit_player_id", "bio")
    ordering = ("-created_at",)
    readonly_fields = ("preview", "created_at", "updated_at", "user")
    exclude = ("avatar",)   # raw bytes aren't useful (or safe) to edit by hand
    inlines = [ProfileReportInline]
    actions = ["wipe_avatar", "reset_identity", "make_private"]

    @admin.display(description="Picture")
    def preview(self, obj):
        if not obj.has_avatar:
            return "—"
        return format_html(
            '<img src="/api/avatar/{}/" width="40" height="40" '
            'style="border-radius:8px;object-fit:cover" />',
            obj.handle,
        )

    @admin.display(description="Reports")
    def open_reports(self, obj):
        n = obj.reports.filter(handled=False).count()
        if not n:
            return "—"
        return format_html('<b style="color:#c0392b">{}</b>', n)

    @admin.action(description="Delete the profile picture")
    def wipe_avatar(self, request, queryset):
        n = queryset.update(avatar=None, avatar_updated=None)
        self.message_user(request, f"Removed {n} picture(s).")

    @admin.action(description="Clear the custom name and bio")
    def reset_identity(self, request, queryset):
        n = queryset.update(display_name="", bio="")
        self.message_user(request, f"Reset {n} profile(s).")

    @admin.action(description="Hide from the public directory")
    def make_private(self, request, queryset):
        n = queryset.update(is_public=False)
        self.message_user(request, f"Made {n} profile(s) private.")


@admin.register(ProfileReport)
class ProfileReportAdmin(admin.ModelAdmin):
    list_display = ("profile", "reason", "detail", "created_at", "handled")
    list_filter = ("handled", "reason", "created_at")
    list_editable = ("handled",)
    search_fields = ("profile__handle", "detail")
    ordering = ("handled", "-created_at")
    actions = ["mark_handled"]

    @admin.action(description="Mark as handled")
    def mark_handled(self, request, queryset):
        n = queryset.update(handled=True)
        self.message_user(request, f"Closed {n} report(s).")


from .models import AllstarClip  # noqa: E402


@admin.register(AllstarClip)
class AllstarClipAdmin(admin.ModelAdmin):
    list_display = ("steamid", "status", "title", "cs_map", "match_id", "created_at")
    list_filter = ("status", "on_demand")
    search_fields = ("steamid", "clip_id", "request_id", "match_id", "title")
    ordering = ("-created_at",)


# --- Stream overlay --------------------------------------------------------

from .models import StreamOverlay  # noqa: E402


@admin.register(StreamOverlay)
class StreamOverlayAdmin(admin.ModelAdmin):
    list_display = ("profile", "show_elo", "show_session", "show_match",
                    "show_brand", "last_seen", "created_at")
    list_filter = ("show_brand", "last_seen")
    search_fields = ("profile__handle", "profile__faceit_nickname")
    # The token is the only thing protecting a streamer's live ELO; it has no
    # business being editable, and it doesn't belong in a list view either.
    readonly_fields = ("profile", "token", "created_at", "last_seen")
    ordering = ("-last_seen",)


class TicketMessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 1
    fields = ("body", "from_staff", "created_at")
    readonly_fields = ("created_at",)


class ApiKeyInline(admin.TabularInline):
    model = ApiKey
    extra = 0
    fields = ("label", "key", "active", "rate_per_minute", "rate_per_day", "request_count")
    readonly_fields = ("key", "request_count")


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("ref", "status", "category", "subject", "email", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("ref", "email", "subject", "body")
    readonly_fields = ("ref", "ip_hash", "user_agent", "created_at", "updated_at")
    ordering = ("-created_at",)
    inlines = [TicketMessageInline, ApiKeyInline]
    actions = ["issue_api_key", "mark_resolved", "mark_rejected", "mark_in_progress"]
    fieldsets = (
        (None, {"fields": ("ref", "status", "category", "email", "subject", "body")}),
        ("API request", {
            "fields": ("api_use_case", "api_expected_rpm", "api_project_url"),
            "classes": ("collapse",),
        }),
        ("Origin", {"fields": ("ip_hash", "user_agent", "created_at", "updated_at"),
                    "classes": ("collapse",)}),
    )

    @admin.action(description="Issue an API key for the selected tickets")
    def issue_api_key(self, request, queryset):
        made = 0
        for ticket in queryset:
            if ticket.api_keys.filter(active=True).exists():
                continue
            rpm = ticket.api_expected_rpm or 60
            ApiKey.objects.create(
                label=ticket.subject[:120] or ticket.ref,
                email=ticket.email,
                ticket=ticket,
                rate_per_minute=max(10, min(600, rpm)),
                rate_per_day=max(1000, min(200000, rpm * 60 * 8)),
            )
            ticket.status = "resolved"
            ticket.save(update_fields=["status", "updated_at"])
            made += 1
        self.message_user(request, f"Issued {made} key(s). The requester sees it on the support page.")

    @admin.action(description="Mark resolved")
    def mark_resolved(self, request, queryset):
        queryset.update(status="resolved")

    @admin.action(description="Mark rejected")
    def mark_rejected(self, request, queryset):
        queryset.update(status="rejected")

    @admin.action(description="Mark in progress")
    def mark_in_progress(self, request, queryset):
        queryset.update(status="progress")


@admin.register(ApiKey)
class ApiKeyAdmin(admin.ModelAdmin):
    list_display = ("label", "masked", "email", "active", "rate_per_minute", "request_count", "last_used_at")
    list_filter = ("active", "created_at")
    search_fields = ("label", "email", "key")
    readonly_fields = ("key", "request_count", "last_used_at", "created_at")
    ordering = ("-created_at",)
    actions = ["revoke", "reactivate"]

    @admin.action(description="Revoke")
    def revoke(self, request, queryset):
        queryset.update(active=False)

    @admin.action(description="Reactivate")
    def reactivate(self, request, queryset):
        queryset.update(active=True)


from .models import (  # noqa: E402
    LiveMatchState, PickemEntry, PickemEvent, PickemLeague, PickemStage, PickemTeam, SeasonSnapshot,
)


class PickemStageInline(admin.TabularInline):
    model = PickemStage
    extra = 0


@admin.register(PickemEvent)
class PickemEventAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "active", "created_at")
    inlines = [PickemStageInline]


class PickemTeamInline(admin.TabularInline):
    model = PickemTeam
    extra = 0
    fields = ("seed", "name", "logo", "wins", "losses", "result")


@admin.register(PickemStage)
class PickemStageAdmin(admin.ModelAdmin):
    actions = ["sync_liquipedia"]

    @admin.action(description="Sync results and teams from Liquipedia")
    def sync_liquipedia(self, request, queryset):
        from . import pickem_sync
        for st in queryset:
            try:
                for line in pickem_sync.sync_stage(st):
                    self.message_user(request, line)
            except Exception as exc:
                self.message_user(request, f"{st}: {exc}", level="error")

    list_display = ("__str__", "lock_at", "picks_30", "picks_03", "picks_adv")
    inlines = [PickemTeamInline]


@admin.register(PickemTeam)
class PickemTeamAdmin(admin.ModelAdmin):
    list_display = ("name", "stage", "wins", "losses", "result")
    list_editable = ("wins", "losses", "result")
    list_filter = ("stage",)


@admin.register(PickemLeague)
class PickemLeagueAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "owner", "created_at")
    search_fields = ("name", "code")


@admin.register(PickemEntry)
class PickemEntryAdmin(admin.ModelAdmin):
    list_display = ("user", "stage", "updated_at")
    list_filter = ("stage",)


@admin.register(LiveMatchState)
class LiveMatchStateAdmin(admin.ModelAdmin):
    list_display = ("player_id", "match_id", "state", "updated_at")


@admin.register(SeasonSnapshot)
class SeasonSnapshotAdmin(admin.ModelAdmin):
    list_display = ("nickname", "season", "updated_at")
    search_fields = ("nickname", "player_id")


from .models import PlayerSuppression  # noqa: E402


@admin.register(PlayerSuppression)
class PlayerSuppressionAdmin(admin.ModelAdmin):
    list_display = ("__str__", "player_id", "steamid", "verified", "created_at")
    search_fields = ("player_id", "steamid", "nicknames")
    actions = ["erase_stored_data"]

    def save_model(self, request, obj, form, change):
        from . import faceit, privacy
        from .models import NicknameHistory
        names = {n.strip().lower() for n in (obj.nicknames or "").splitlines() if n.strip()}
        obj.steamid = (obj.steamid or "").strip()
        if obj.steamid and not obj.player_id:
            try:
                p = faceit._get("/players", params={"game": faceit.GAME, "game_player_id": obj.steamid})
                obj.player_id = p.get("player_id") or ""
                if p.get("nickname"):
                    names.add(p["nickname"].lower())
            except Exception as exc:
                self.message_user(request, f"FACEIT lookup by SteamID failed: {exc}", level="warning")
        if obj.player_id:
            names.update(n.lower() for n in NicknameHistory.objects.filter(player_id=obj.player_id)
                         .values_list("nickname", flat=True))
        obj.nicknames = "\n".join(sorted(names))
        super().save_model(request, obj, form, change)
        privacy.refresh()
        self.message_user(request, "Player hidden everywhere on the site.")

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        from . import privacy
        privacy.refresh()

    @admin.action(description="Erase all stored data for the selected players")
    def erase_stored_data(self, request, queryset):
        from . import privacy
        for obj in queryset:
            report = privacy.purge(obj.player_id, obj.steamid, obj.nickname_list())
            parts = [f"{k}: {v}" for k, v in report.items() if v not in (0, [], None)]
            self.message_user(request, f"{obj}: " + ("; ".join(parts) if parts else "nothing was stored"))


from .models import DiscordLink  # noqa: E402


@admin.register(DiscordLink)
class DiscordLinkAdmin(admin.ModelAdmin):
    list_display = ("user", "discord_id", "linked_at")
    search_fields = ("discord_id", "user__username")


from .models import PlayerView  # noqa: E402


@admin.register(PlayerView)
class PlayerViewAdmin(admin.ModelAdmin):
    list_display = ("nickname", "views", "updated_at")
    search_fields = ("nickname", "player_id")
    ordering = ("-views",)


from .models import ProPlayer  # noqa: E402


@admin.register(ProPlayer)
class ProPlayerAdmin(admin.ModelAdmin):
    list_display = ("name", "faceit_nickname", "team", "active", "locked", "updated_at")
    list_editable = ("team", "active", "locked")
    list_filter = ("active", "locked", "team")
    search_fields = ("name", "faceit_nickname", "team")
    actions = ["sync_liquipedia"]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        from . import pros
        pros.refresh()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        from . import pros
        pros.refresh()

    @admin.action(description="Sync all pro teams from Liquipedia (runs in background, ~1-2 min)")
    def sync_liquipedia(self, request, queryset):
        import threading
        from . import pros
        threading.Thread(target=pros.sync, daemon=True).start()
        self.message_user(request, "Sync started. Refresh this page in a minute or two.")



from .models import EmailIdentity  # noqa: E402


@admin.register(EmailIdentity)
class EmailIdentityAdmin(admin.ModelAdmin):
    list_display = ("email", "verified", "created_at", "verified_at")
    list_filter = ("verified",)
    search_fields = ("email",)
