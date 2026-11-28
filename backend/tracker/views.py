from django.http import JsonResponse, HttpResponse
import json
import logging
import os
import re
import requests as _rq
from django.core.cache import cache
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_exempt

from . import faceit
from . import faceit_comp
from . import ai
from . import useragent
from .profiles import _client_ip

# Anthropic calls are the only thing in this API that costs real money, so cap
# how many one client can trigger. Serving an already-cached analysis is free
# and never spends a slot.
AI_RATE_LIMIT = int(os.environ.get("AI_RATE_LIMIT", "20"))
AI_RATE_WINDOW = 60 * 60


logger = logging.getLogger(__name__)

INTERNAL_ERROR = "Something went wrong on our side. Please try again."


def _internal_error(exc):
    logger.exception("Unhandled error: %s", type(exc).__name__)
    return JsonResponse({"error": INTERNAL_ERROR}, status=500)


def _faceit_error(exc):
    if isinstance(exc, faceit.FaceitRateLimited):
        wait = exc.retry_after
        return JsonResponse(
            {"error": str(exc), "retry_after": wait},
            status=503,
            headers={"Retry-After": str(wait)},
        )
    if isinstance(exc, faceit.FaceitUnavailable):
        return JsonResponse({"error": str(exc), "retry_after": 5}, status=503, headers={"Retry-After": "5"})
    return JsonResponse({"error": str(exc)}, status=502)


def _over_ai_rate_limit(request):
    """Count one billable AI call for this client.

    Returns a 429 response once the client is over budget, else None. The
    counter lives in the shared cache, so with Redis the limit holds across all
    gunicorn workers instead of being per-process.
    """
    key = f"rl:ai:{_client_ip(request)}"
    try:
        used = cache.incr(key)
    except ValueError:
        cache.set(key, 1, AI_RATE_WINDOW)
        used = 1
    if used > AI_RATE_LIMIT:
        return JsonResponse(
            {"error": "Too many AI requests from this address. Try again later."},
            status=429,
            headers={"Retry-After": str(AI_RATE_WINDOW)},
        )
    return None


def _record_bans(data):
    """If a looked-up player is banned, log it into the recent-bans feed.
    Safe/best-effort — never breaks the request."""
    try:
        bans = data.get("bans") or []
        if not bans:
            return
        from .models import BanRecord
        from . import notifications
        for b in bans:
            btype = (b.get("reason") or b.get("type") or "ban").strip()[:64]
            _, created = BanRecord.objects.get_or_create(
                player_id=data.get("player_id") or data.get("nickname"),
                ban_type=btype,
                defaults={
                    "nickname": data.get("nickname") or "",
                    "avatar": data.get("avatar") or "",
                    "reason": btype,
                },
            )
            # A profile view is the other place a ban first gets seen — often
            # sooner than the nightly cron, since somebody looked the player up
            # precisely because they suspected it.
            if created:
                notifications.notify_ban(data.get("nickname") or "", btype)
    except Exception:
        logger.warning("could not record bans for %s", data.get("nickname"), exc_info=True)


@require_GET
def player_summary(request, nickname):
    """GET /api/player/<nickname>/ - full profile. Optional ?map=de_mirage filters averages."""
    from . import privacy
    try:
        data = faceit.build_player_summary(nickname)
    except privacy.Suppressed as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except faceit.FaceitNotFound:
        return JsonResponse({"error": "No FACEIT player with that nickname. Nicknames are case-sensitive."}, status=404)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    _record_bans(data)
    from . import pros
    pro = pros.lookup(data.get("player_id"), data.get("nickname"))
    if pro:
        data = dict(data)
        data["pro"] = pro

    # Optional map filter recomputes the recent averages from match items.
    map_filter = request.GET.get("map")
    if map_filter and data.get("player_id"):
        try:
            items = faceit.get_recent_match_stats(data["player_id"], total=50)
            data["recent_avg"] = faceit.build_recent_averages(items, n=30, map_filter=map_filter)
        except faceit.FaceitError:
            pass
    return JsonResponse(data)


@require_GET
def player_by_steam(request):
    """GET /api/steam/?id=<steamid64 or steam profile url> - resolve FACEIT player."""
    steam_input = request.GET.get("id", "")
    from . import privacy
    try:
        player = faceit.get_player_by_steam(steam_input)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    cs2 = (player.get("games") or {}).get(faceit.GAME) or {}
    if privacy.is_suppressed(player.get("player_id"), cs2.get("game_player_id"), player.get("nickname")):
        return JsonResponse({"error": privacy.UNAVAILABLE}, status=404)
    return JsonResponse({"nickname": player.get("nickname")})


@require_GET
def match_detail(request, match_id):
    """GET /api/match/<match_id>/ - simplified scoreboard for one match."""
    try:
        data = faceit.get_match_detail(match_id)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def health(request):
    """GET /api/health/ - lightweight liveness probe for the API status badge."""
    return JsonResponse({
        "status": "ok",
        "service": "faceitlens-api",
    })


@csrf_exempt
def notifications_view(request):
    """
    GET  /api/notifications/   - this user's notifications + unread count.
    POST /api/notifications/   - mark them read ({"ids": [...]} or all).

    Signed-in only, and scoped to request.user on every query — a notification
    names players somebody chose to follow, which is nobody else's business.
    """
    if request.method not in ("GET", "POST"):
        return JsonResponse({"error": "Method not allowed."}, status=405)
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not signed in."}, status=401)

    from .models import Notification
    qs = Notification.objects.filter(user=request.user)

    if request.method == "POST":
        try:
            body = json.loads(request.body or "{}")
        except ValueError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
        ids = body.get("ids")
        target = qs.filter(id__in=ids[:200]) if isinstance(ids, list) else qs
        target.filter(read=False).update(read=True)
        return JsonResponse({"ok": True, "unread": qs.filter(read=False).count()})

    items = [
        {
            "id": n.id,
            "kind": n.kind,
            "title": n.title,
            "body": n.body,
            "link": n.link,
            "read": n.read,
            "created_at": n.created_at.isoformat(),
        }
        for n in qs[:30]
    ]
    return JsonResponse({"items": items, "unread": qs.filter(read=False).count()})


@require_GET
def player_teams(request, nickname):
    """GET /api/player/<nickname>/teams/ - the teams this player belongs to."""
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    pid = player.get("player_id")
    if not pid:
        return JsonResponse({"items": [], "count": 0})
    items = faceit.get_player_teams(pid)
    return JsonResponse({"items": items, "count": len(items)})


@require_GET
def player_tournaments(request, nickname):
    """GET /api/player/<nickname>/tournaments/ - tournaments this player entered."""
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    pid = player.get("player_id")
    if not pid:
        return JsonResponse({"items": [], "count": 0})
    items = faceit.get_player_tournaments(pid)
    return JsonResponse({"items": items, "count": len(items)})


@require_GET
def player_rank(request):
    """
    GET /api/rank/?leaderboard=<id>&player=<player_id> - one player's standing.

    Answers "where am I on this board" in a single upstream call, instead of
    paging the board until the player appears.
    """
    lb = request.GET.get("leaderboard", "").strip()
    pid = request.GET.get("player", "").strip()
    if not lb or not pid:
        return JsonResponse({"error": "leaderboard and player are required."}, status=400)
    row = faceit.get_player_rank(lb, pid)
    # Unranked is a normal answer, not a 404: the board exists, the player is
    # simply not on it.
    return JsonResponse({"ranked": bool(row), "rank": row})


@require_GET
def hub_stats(request, hub_id):
    """GET /api/hub/<hub_id>/stats/ - per-player statistics inside a hub."""
    try:
        data = faceit.get_hub_stats(
            hub_id,
            offset=request.GET.get("offset", 0),
            limit=request.GET.get("limit", 20),
        )
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def recent_bans(request):
    """GET /api/bans/ - recently observed bans among searched/tracked players."""
    from django.db.models import Count
    from .models import BanRecord
    items = [
        {
            "nickname": b.nickname,
            "player_id": b.player_id,
            "avatar": b.avatar or None,
            "ban_type": b.ban_type,
            "reason": b.reason or b.ban_type or None,
            "detected_at": b.detected_at.isoformat(),
        }
        for b in BanRecord.objects.all()[:60]
    ]
    counts = {
        (row["ban_type"] or "ban"): row["n"]
        for row in BanRecord.objects.values("ban_type").annotate(n=Count("id")).order_by("-n")
    }
    return JsonResponse({"items": items, "count": len(items), "counts": counts, "total": sum(counts.values())})


@require_GET
def steam_status(request):
    """GET /api/steamstatus/ - official CS2 / Steam status via Valve's Web API
    (ICSGOServers_730/GetGameServersStatus). Cached 2 min. Needs STEAM_API_KEY."""
    import os
    import requests as _rq
    from django.core.cache import cache

    cached = cache.get("steam_status")
    if cached is not None:
        return JsonResponse(cached)

    key = os.environ.get("STEAM_API_KEY", "")
    if not key:
        return JsonResponse({"available": False, "reason": "no_key"})

    try:
        r = _rq.get(
            "https://api.steampowered.com/ICSGOServers_730/GetGameServersStatus/v1/",
            params={"key": key}, timeout=10,
        )
        res = (r.json() or {}).get("result", {})
    except Exception:
        logger.warning("steam status fetch failed", exc_info=True)
        return JsonResponse({"available": False, "reason": "unreachable"})

    if not res:
        return JsonResponse({"available": False, "reason": "empty"})

    svc = res.get("services", {}) or {}
    mm = res.get("matchmaking", {}) or {}
    dcs = res.get("datacenters", {}) or {}

    services = [{"name": k, "state": v} for k, v in svc.items()]
    datacenters = [
        {"name": k, "capacity": (v or {}).get("capacity"), "load": (v or {}).get("load")}
        for k, v in dcs.items()
    ]

    good = (mm.get("scheduler") == "normal") and all(
        s["state"] == "normal" for s in services
    )
    payload = {
        "available": True,
        "overall": "operational" if good else "issues",
        "matchmaking": {
            "scheduler": mm.get("scheduler"),
            "online_players": mm.get("online_players"),
            "online_servers": mm.get("online_servers"),
            "searching_players": mm.get("searching_players"),
            "search_seconds_avg": mm.get("search_seconds_avg"),
        },
        "services": services,
        "datacenters": datacenters,
        "app_version": res.get("app", {}).get("version"),
    }
    cache.set("steam_status", payload, 2 * 60)
    return JsonResponse(payload)


@require_GET
def faceit_status(request):
    """GET /api/faceitstatus/ - FACEIT platform status from the official
    incident.io RSS feed (faceitstatus.com). Cached 5 min."""
    import re as _re
    import requests as _rq
    from django.core.cache import cache
    from xml.etree import ElementTree as ET

    cached = cache.get("faceit_status")
    if cached is not None:
        return JsonResponse(cached)

    COMPONENTS = ["Play", "Login", "Subscriptions", "Anti Cheat"]
    incidents = []
    active_components = set()

    try:
        resp = _rq.get("https://www.faceitstatus.com/feed.rss", timeout=10,
                       headers=useragent.HEADERS)
        root = ET.fromstring(resp.content)
        for item in list(root.iter("item"))[:8]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            desc = item.findtext("description") or ""
            m = _re.search(r"Status:\s*(?:</?b>\s*)?([A-Za-z]+)", desc)
            state = (m.group(1).strip() if m else "Unknown")
            comps = _re.findall(r"<li>\s*([A-Za-z ]+?)\s*\(", desc)
            resolved = state.lower() == "resolved"
            if not resolved:
                for c in comps:
                    active_components.add(c.strip())
            incidents.append({
                "title": title, "link": link, "date": pub,
                "state": state, "resolved": resolved,
                "components": [c.strip() for c in comps],
            })
        reachable = True
    except Exception:
        reachable = False

    components = [
        {"name": c, "ok": c not in active_components}
        for c in COMPONENTS
    ]
    all_ok = reachable and len(active_components) == 0
    overall = "operational" if all_ok else ("issues" if reachable else "unknown")

    payload = {
        "overall": overall,
        "reachable": reachable,
        "components": components,
        "incidents": incidents,
        "source": "https://www.faceitstatus.com/",
    }
    cache.set("faceit_status", payload, 5 * 60)
    return JsonResponse(payload)


@require_GET
def status(request):
    """GET /api/status/ - per-upstream health for the status page. Cached 3 min
    so it never hammers the providers. Each data source is probed independently
    so we can report 'partially operational' when one (e.g. HLTV) is down."""
    import os
    from django.core.cache import cache

    cached = cache.get("svc_status")
    if cached is not None:
        return JsonResponse(cached)

    services = []

    # --- FACEIT (core) — cheap regional-ranking call verifies the key works ---
    try:
        faceit._get("/rankings/games/cs2/regions/EU", params={"offset": 0, "limit": 1})
        services.append({"name": "FACEIT API", "ok": True, "detail": "player & match data", "core": True})
    except faceit.FaceitRateLimited:
        services.append({"name": "FACEIT API", "ok": False, "detail": "rate limited", "core": True})
    except Exception:
        logger.warning("FACEIT status probe failed", exc_info=True)
        services.append({"name": "FACEIT API", "ok": False, "detail": "unreachable", "core": True})

    # --- Steam — reachable + not on cooldown ---
    try:
        from . import steam as steam_mod
        if steam_mod._cooldown_active():
            services.append({"name": "Steam", "ok": False, "detail": "rate-limited (cooldown)"})
        else:
            services.append({"name": "Steam", "ok": True, "detail": "level / trust score"})
    except Exception as exc:
        services.append({"name": "Steam", "ok": False, "detail": str(exc)[:80]})

    # --- Leetify — public API, config-free ---
    services.append({"name": "Leetify", "ok": True, "detail": "demo-based stats"})

    # --- AI — key configured? (don't spend tokens probing) ---
    if os.environ.get("ANTHROPIC_API_KEY", ""):
        services.append({"name": "AI (analysis / roast)", "ok": True, "detail": "configured"})
    else:
        services.append({"name": "AI (analysis / roast)", "ok": False, "detail": "not configured"})

    # --- Allstar — auto-generated highlight clips (optional add-on) ---
    from . import allstar
    if allstar.is_configured():
        services.append({"name": "Allstar Highlights", "ok": True, "detail": "highlight clips"})
    else:
        services.append({"name": "Allstar Highlights", "ok": False, "detail": "not configured"})

    core_down = any(not s["ok"] for s in services if s.get("core"))
    any_down = any(not s["ok"] for s in services)
    if core_down:
        overall = "outage"
    elif any_down:
        overall = "partial"
    else:
        overall = "operational"

    payload = {"overall": overall, "services": services}
    cache.set("svc_status", payload, 3 * 60)
    return JsonResponse(payload)


def _api(fn, *a, **kw):
    """Run a faceit call and turn its failures into the same JSON shape.

    Every one of these views had the identical try/except; this keeps a broken
    upstream from being reported as an internal error, and vice versa.
    """
    try:
        return JsonResponse(fn(*a, **kw))
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def hub_leaderboards(request, hub_id):
    """GET /api/hub/<id>/leaderboards/ - which ladders this hub runs."""
    return _api(lambda: {"items": faceit.get_hub_leaderboards(hub_id)})


@require_GET
def hub_ranking(request, hub_id):
    """GET /api/hub/<id>/ranking/?season=&offset=&limit= - a hub's ladder."""
    return _api(
        faceit.get_hub_ranking,
        hub_id,
        season=request.GET.get("season") or None,
        offset=_int_arg(request, "offset", 0),
        limit=_int_arg(request, "limit", 50),
    )


@require_GET
def competitions(request):
    """GET /api/competitions/?q=&offset=&limit=

    With a query: championships and tournaments matching it. Without one:
    the championship listing, because that is the only competition endpoint
    FACEIT lets you browse without knowing a name.
    """
    q = (request.GET.get("q") or "").strip()
    if q:
        return _api(lambda: {"items": faceit_comp.search_organizers(q) + faceit.search_competitions(q),
                             "searched": True})
    return _api(
        faceit.browse_championships,
        limit=_int_arg(request, "limit", 20),
        offset=_int_arg(request, "offset", 0),
    )


@require_GET
def competition_detail(request, kind, comp_id):
    """GET /api/competition/<championship|tournament>/<id>/"""
    if kind == "championship":
        return _api(faceit.get_championship, comp_id)
    if kind == "tournament":
        return _api(faceit.get_tournament, comp_id)
    return JsonResponse({"error": "Unknown competition type."}, status=400)


@require_GET
def organizer_detail(request, organizer_id):
    """GET /api/organizer/<id>/ - an organizer and everything they run."""
    return _api(faceit.get_organizer, organizer_id)


@require_GET
def teams_search(request):
    """GET /api/teams/?q=name - search FACEIT teams by name."""
    q = (request.GET.get("q") or "").strip()
    if not q:
        return JsonResponse({"items": []})
    try:
        items = faceit.search_teams(q)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse({"items": items})


@require_GET
def team_detail(request, team_id):
    """GET /api/team/<team_id>/ - one team's profile, roster and stats."""
    try:
        data = faceit.get_team(team_id)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def hubs_search(request):
    """GET /api/hubs/?q=name - search FACEIT hubs by name."""
    q = (request.GET.get("q") or "").strip()
    try:
        # No query yet: show busy hubs rather than an empty page, so there is
        # something to click before you know what to type.
        if not q:
            return JsonResponse({"items": faceit.popular_hubs(), "popular": True})
        items = faceit.search_hubs(q)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse({"items": items})


@require_GET
def hub_detail(request, hub_id):
    """GET /api/hub/<hub_id>/ - one hub's profile + members."""
    try:
        data = faceit.get_hub(hub_id)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def hub_matches(request, hub_id):
    """GET /api/hub/<hub_id>/matches/?type=ongoing|upcoming|past"""
    return _api(faceit_comp.hub_matches, hub_id, request.GET.get("type", "ongoing"))


@require_GET
def hub_rules(request, hub_id):
    """GET /api/hub/<hub_id>/rules/"""
    return _api(faceit_comp.hub_rules, hub_id)


@require_GET
def championship_matches(request, comp_id):
    """GET /api/competition/championship/<id>/matches/?type=ongoing|upcoming|past"""
    return _api(faceit_comp.championship_matches, comp_id, request.GET.get("type", "ongoing"))


@require_GET
def championship_standings(request, comp_id):
    """GET /api/competition/championship/<id>/standings/"""
    return _api(faceit_comp.championship_standings, comp_id)


@require_GET
def clans_search(request):
    """GET /api/clans/?q=name"""
    q = (request.GET.get("q") or "").strip()
    if not q:
        return JsonResponse({"items": []})
    return _api(lambda: {"items": faceit_comp.search_clans(q)})


@require_GET
def match_room(request):
    """GET /api/matchroom/?url=<faceit room link> - scout both teams + prediction."""
    raw = request.GET.get("url") or request.GET.get("id") or ""
    if not raw.strip():
        return JsonResponse({"error": "Paste a FACEIT match room link."}, status=400)
    try:
        data = faceit.get_match_room(raw)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    # Reputation for the whole room in ONE upstream request.
    #
    # This is where CSRep's data actually changes a decision: on a profile a
    # trust score is a curiosity, but in a lobby the question is who you are
    # about to play with. Best-effort by design — the room has already been
    # built, and a third party being down or out of quota must not turn a
    # working page into an error.
    try:
        from . import csrep
        roster = [
            p
            for key in ("team1", "team2")
            for p in (data.get(key) or {}).get("players") or []
        ]
        data["csrep"] = csrep.annotate_roster(roster)
    except Exception:
        logger.warning("optional upstream failed", exc_info=True)
        data["csrep"] = {"available": False, "reason": "error"}

    return JsonResponse(data)


@require_GET
def squad_stats(request):
    """GET /api/squad/?players=a,b,c - leaderboard + matches played together."""
    raw = request.GET.get("players", "")
    nicknames = [n.strip() for n in raw.split(",") if n.strip()]
    if len(nicknames) < 2:
        return JsonResponse({"error": "Provide at least 2 players."}, status=400)
    try:
        data = faceit.build_squad_stats(nicknames)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def search(request):
    """GET /api/search/?q=... - nickname autocomplete suggestions."""
    from . import privacy
    q = request.GET.get("q", "").strip()
    items = [i for i in faceit.search_players(q)
             if not privacy.is_suppressed(i.get("player_id"), None, i.get("nickname"))]
    return JsonResponse({"items": items})


@require_GET
def recent(request):
    """GET /api/recent/ - most recently searched players."""
    try:
        from .models import TrackedPlayer
        from . import privacy
        hidden = privacy.load()
        qs = (TrackedPlayer.objects.exclude(last_searched=None)
              .order_by("-last_searched").values_list("player_id", "nickname")[:16])
        items = [{"nickname": nick} for pid, nick in qs
                 if pid not in hidden["ids"]
                 and (nick or "").strip().lower() not in hidden["names"]][:8]
    except Exception:
        logger.warning("recent players query failed", exc_info=True)
        items = []
    return JsonResponse({"items": items})


@require_GET
def leaderboard(request):
    """
    GET /api/leaderboard/?region=EU&country=ro&offset=0&limit=100

    The CS2 ELO ranking for a region. `regions` in the response lets the
    frontend build its region picker without hardcoding the list.
    """
    try:
        data = faceit.get_leaderboard(
            request.GET.get("region", "EU"),
            country=request.GET.get("country") or None,
            offset=_int_arg(request, "offset", 0),
            limit=_int_arg(request, "limit", 100),
        )
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    data["regions"] = [{"key": k, "label": v} for k, v in faceit.REGIONS.items()]
    return JsonResponse(data)


@require_GET
def leaderboard_countries(request):
    """
    GET /api/leaderboard/countries/

    Every country represented in the Challenger pool, with how many players it
    has there and how strong they are. Feeds the world map.
    """
    try:
        data = faceit.get_country_stats()
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


@require_GET
def analyze(request, nickname):
    """GET /api/analyze/<nickname>/ - short AI scouting report (cached 12h)."""
    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    hit = ai.cached_result(summary, ai.ANALYSIS_KIND)
    if hit is not None:
        return JsonResponse({"analysis": hit})

    limited = _over_ai_rate_limit(request)
    if limited is not None:
        return limited

    try:
        text = ai.analyze_player(summary)
    except ai.AIError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    return JsonResponse({"analysis": text})


@require_GET
def roast(request, nickname):
    """GET /api/roast/<nickname>/ - a short, funny AI roast (cached 12h)."""
    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    hit = ai.cached_result(summary, ai.ROAST_KIND)
    if hit is not None:
        return JsonResponse({"roast": hit})

    limited = _over_ai_rate_limit(request)
    if limited is not None:
        return limited

    try:
        text = ai.roast_player(summary)
    except ai.AIError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    return JsonResponse({"roast": text})


@require_GET
def collectibles(request, nickname):
    """
    GET /api/player/<nickname>/collectibles/ - Account Trust Score + Steam level
    + CS2 inventory showcase (skins, knife/gloves, medals & coins). Public Steam
    data + non-demo trust signals; no demo worker needed.
    """
    try:
        # build_player_summary is cached and usually already warm from the main
        # page load, so this reuses it rather than re-hitting the FACEIT API.
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    steamid = summary.get("steam_id") or None
    # summary doesn't expose steam_id directly; re-derive from the player object.
    if not steamid:
        try:
            player = faceit.get_player_by_nickname(nickname)
            steamid = player.get("games", {}).get("cs2", {}).get("game_player_id")
        except faceit.FaceitError:
            steamid = None
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    force = request.GET.get("refresh") in ("1", "true", "yes")
    try:
        from . import steam, trust, faceit_inventory
        level = steam.get_steam_level(steamid, force=force)
        inventory = faceit_inventory.get_inventory(summary.get("player_id"), force=force)
        trust_score = trust.build_trust(summary, level, inventory)
    except Exception as exc:
        return _internal_error(exc)

    # Medals come only from CSRep now: the FACEIT inventory carries weapon
    # skins, not Collectibles. Cached 6h per player in csrep, so one profile
    # costs at most a few of the 5,000 monthly calls.
    csrep_medals = None
    try:
        from . import csrep
        found = csrep.get_player(steamid)
        if found.get("available") and not found.get("restricted") and found.get("medals_detail"):
            csrep_medals = {
                "medals": found["medals_detail"],
                # §8: their data, so their mark and disclaimer travel with it.
                "attribution": found.get("attribution"),
            }
    except Exception:
        logger.warning("optional upstream failed", exc_info=True)

    return JsonResponse({
        "nickname": summary.get("nickname"),
        "steamid": steamid,
        "steam_level": level,
        "inventory": inventory,
        "trust": trust_score,
        "csrep_medals": csrep_medals,
    })


@require_GET
def steam_profile(request):
    """
    GET /api/steamprofile/?id=<steamid64 | profile url | vanity> — Steam-first
    profile for players with or WITHOUT a FACEIT account: Steam summary, Trust
    Score, inventory/medals, Leetify (incl. current Premier rating), plus the
    linked FACEIT nickname when one exists.
    """
    raw = request.GET.get("id", "").strip()
    if not raw:
        return JsonResponse({"error": "Provide ?id=<steamid64 / profile url / vanity>."}, status=400)

    from . import steam, trust as trust_mod, leetify, csrep, faceit_inventory
    steamid = steam.resolve_steamid(raw)
    if not steamid:
        return JsonResponse({
            "error": "Couldn't resolve a SteamID64. Paste a 17-digit ID or a "
                     "steamcommunity.com link (vanity names need STEAM_API_KEY set)."
        }, status=404)

    # Linked FACEIT account, looked up first: the inventory is keyed on its id.
    # Optional — this page must work for Steam-only players, who simply get no
    # inventory rather than an error.
    faceit_nick = faceit_id = None
    try:
        player = faceit.get_player_by_steam(steamid)
        faceit_nick = player.get("nickname")
        faceit_id = player.get("player_id")
    except Exception:
        pass

    from . import privacy
    if privacy.is_suppressed(faceit_id, steamid, faceit_nick):
        return JsonResponse({"error": privacy.UNAVAILABLE}, status=404)

    try:
        info = faceit.get_steam_info(steamid) or {}
        level = steam.get_steam_level(steamid)
        inventory = (faceit_inventory.get_inventory(faceit_id) if faceit_id
                     else {"available": False, "reason": "no_faceit"})
        leet = leetify.get_profile(steamid)
    except Exception as exc:
        return _internal_error(exc)

    # The second opinion. Leetify and CSRep cover this page from opposite
    # directions — demo-derived skill versus reputation — and a Steam-first
    # visitor has no FACEIT tab to fall back on, so both ship and the UI lets
    # them choose. Best-effort: a page that already resolved must not fail
    # because a third party is down or the monthly allowance ran out.
    try:
        csrep_data = csrep.get_player(steamid)
    except Exception:
        logger.warning("optional upstream failed", exc_info=True)
        csrep_data = {"available": False, "reason": "error"}

    import time as _t
    created = info.get("created")
    signals = {
        "account_age_days": int((_t.time() - created) / 86400) if created else None,
        "hours_cs2": info.get("hours_cs2"),
        "steam_level": level,
        "inventory_items": (
            (inventory.get("counts") or {}).get("total") if inventory.get("available")
            else (0 if inventory.get("private") else None)
        ),
        "faceit_matches": None,  # unknown here; pillar renormalizes away
        "vac_banned": info.get("vac_banned"),
        "vac_count": info.get("vac_count"),
        "faceit_banned": False,
        "private_inventory": inventory.get("private", False),
        "faceit_verified": False,
    }

    return JsonResponse({
        "steamid": steamid,
        "persona": info.get("persona"),
        "avatar": info.get("avatar"),
        "country": info.get("country"),
        "created": created,
        "hours_cs2": info.get("hours_cs2"),
        "vac_banned": info.get("vac_banned"),
        "profile_url": info.get("profile_url") or f"https://steamcommunity.com/profiles/{steamid}/",
        "steam_level": level,
        "inventory": inventory,
        "leetify": leet,
        "csrep": csrep_data,
        "trust": trust_mod.compute_trust(signals),
        "faceit_nickname": faceit_nick,
    })


@require_GET
def leetify_stats(request, nickname):
    """
    GET /api/player/<nickname>/leetify/ - demo-based stats via the Leetify public
    API (ranks incl. Premier, aim/positioning/utility ratings, aim & utility
    stats). Returns {available: false, reason: 'not_on_leetify'} for players
    Leetify has no data on. Data is proxied live, never stored (Leetify rule).
    """
    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    steamid = summary.get("steam_id")
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    try:
        from . import leetify
        data = leetify.get_profile(steamid)
    except Exception as exc:
        return _internal_error(exc)
    data["nickname"] = summary.get("nickname")
    return JsonResponse(data)


@require_GET
def leetify_match(request):
    """
    GET /api/leetify/match/?source=faceit&id=<match_id> - demo-parsed scoreboard
    for one match, straight from Leetify.

    This is the cheap version of our own demo worker: Leetify has already
    downloaded and parsed the demo, so for any match they cover we get per-player
    ratings, multi-kills, opening duels, trading and utility without spending
    bandwidth or CPU on it. Returns {available: false} for matches they don't
    have. Proxied live, never stored (Leetify rule).
    """
    source = request.GET.get("source", "faceit")
    match_id = request.GET.get("id", "")
    if not match_id:
        return JsonResponse({"error": "id is required."}, status=400)
    if source not in ("faceit", "matchmaking"):
        return JsonResponse({"error": "source must be faceit or matchmaking."}, status=400)

    try:
        from . import leetify
        return JsonResponse(leetify.get_match(source, match_id))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def leetify_matches(request, nickname):
    """
    GET /api/player/<nickname>/leetify/matches/ - the player's recent matches
    with their own parsed stat line for each.
    """
    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    steamid = summary.get("steam_id")
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    try:
        from . import leetify
        return JsonResponse(leetify.get_player_matches(steamid))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def csrep_stats(request, nickname):
    """
    GET /api/player/<nickname>/csrep/ - CSRep reputation signals, ban history
    and Overwatch verdicts for the player's Steam account.

    This answers what no other source here can: whether a human Overwatch
    reviewer has judged the account, and what a dedicated reputation platform
    makes of it. It sits BESIDE our own trust score, never inside it — CSRep's
    terms forbid rescaling their signals, and the response carries the
    disclaimer and attribution the UI is required to render.

    Proxied live and cached at most 24h, never stored (CSRep terms §9).
    Restricted / privacy-mode profiles come back as {restricted: true} with
    identifying fields withheld (§4).
    """
    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    steamid = summary.get("steam_id")
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    try:
        from . import csrep
        data = csrep.get_player(steamid)
    except Exception as exc:
        return _internal_error(exc)
    data["nickname"] = summary.get("nickname")
    return JsonResponse(data)


# A CSRep refresh is a write against a 5,000/month allowance, so it gets the
# same per-IP budget treatment as the billable AI endpoint. csrep.refresh_player
# adds a second, per-player cooldown on top.
CSREP_WRITE_LIMIT = int(os.environ.get("CSREP_WRITE_RATE_LIMIT", "5"))
CSREP_WRITE_WINDOW = 60 * 60


def _over_csrep_write_limit(request):
    key = f"rl:csrep:{_client_ip(request)}"
    try:
        used = cache.incr(key)
    except ValueError:
        cache.set(key, 1, CSREP_WRITE_WINDOW)
        used = 1
    if used > CSREP_WRITE_LIMIT:
        return JsonResponse(
            {"error": "Too many CSRep refreshes from this address. Try again later."},
            status=429,
            headers={"Retry-After": str(CSREP_WRITE_WINDOW)},
        )
    return None


@csrf_exempt
@require_POST
def csrep_refresh(request, nickname):
    """
    POST /api/player/<nickname>/csrep/refresh/ - ask CSRep to re-scan this
    player's profile.

    Rate-limited twice over: per client address here, and per player inside
    csrep.refresh_player, which honours the 300s manual cooldown CSRep's own
    site advertises. Without both, one visitor holding down a refresh button
    could spend a month's allowance in an afternoon.

    The two /matches/import endpoints are deliberately NOT exposed. They push
    demos into CSRep rather than reading from it, and a public, unauthenticated
    route that submits arbitrary share codes under our key is an abuse vector
    with no matching feature in this UI. csrep.import_match and
    csrep.import_faceit_match exist for a future admin-triggered flow.
    """
    over = _over_csrep_write_limit(request)
    if over:
        return over

    try:
        summary = faceit.build_player_summary(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)

    steamid = summary.get("steam_id")
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    try:
        from . import csrep
        return JsonResponse(csrep.refresh_player(steamid))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def csrep_match(request):
    """
    GET /api/csrep/match/?source=faceit&id=<match_id> - CSRep's record of a
    match, including the behavioural `analysis` object.

    `source` picks which id you hold: "faceit" (what FaceitLens stores),
    "gamersclub", or "csrep" for CSRep's own match id. The optional `for`
    parameter is passed through to their `for` query param on the csrep source.
    """
    source = request.GET.get("source", "faceit")
    match_id = request.GET.get("id", "")
    if not match_id:
        return JsonResponse({"error": "id is required."}, status=400)
    if source not in ("faceit", "gamersclub", "csrep"):
        return JsonResponse(
            {"error": "source must be faceit, gamersclub or csrep."}, status=400)

    try:
        from . import csrep
        if source == "faceit":
            return JsonResponse(csrep.get_faceit_match(match_id))
        if source == "gamersclub":
            return JsonResponse(csrep.get_gamersclub_match(match_id))
        return JsonResponse(csrep.get_match(match_id, request.GET.get("for", "")))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def csrep_players(request):
    """
    GET /api/csrep/players/?ids=<a>,<b>,... - CSRep profiles for several Steam
    IDs at once.

    The quota-efficient path: a full ten-player scoreboard costs one request
    against the monthly allowance instead of ten. Capped so a crafted URL
    cannot turn one call into an unbounded upstream payload.
    """
    raw = request.GET.get("ids", "")
    ids = [s.strip() for s in raw.split(",") if s.strip()][:20]
    if not ids:
        return JsonResponse({"error": "ids is required."}, status=400)

    try:
        from . import csrep
        return JsonResponse(csrep.get_players(ids))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def csrep_search(request):
    """
    GET /api/csrep/search/?query=<q>&for=<steamid> - search CSRep for players.

    Their API requires a `forPlayer` scope, so `for` is mandatory here too.
    Restricted profiles are filtered out inside csrep.search_players: §4
    forbids surfacing those through discovery features, and a search box is
    precisely that.
    """
    query = request.GET.get("query", "").strip()
    for_player = request.GET.get("for", "").strip()
    if not query:
        return JsonResponse({"error": "query is required."}, status=400)
    if not for_player:
        return JsonResponse({"error": "for (a SteamID64) is required."}, status=400)

    try:
        from . import csrep
        return JsonResponse(csrep.search_players(query, for_player))
    except Exception as exc:
        return _internal_error(exc)


@require_GET
def real_stats(request, nickname):
    """
    GET /api/player/<nickname>/real/ - REAL demo-parsed stats (HLTV 2.0, KAST,
    opening duels, clutches, trades, utility). Returns {available: false} when
    none of this player's demos have been parsed yet.
    """
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    steamid = player.get("games", {}).get("cs2", {}).get("game_player_id")
    if not steamid:
        return JsonResponse({"available": False, "reason": "no steam id"})

    try:
        from .demo_stats import aggregate
        data = aggregate(steamid)
    except Exception:
        logger.warning("demo aggregate failed for %s", steamid, exc_info=True)
        data = None

    if not data:
        return JsonResponse({"available": False, "nickname": player.get("nickname")})
    data["available"] = True
    data["nickname"] = player.get("nickname")
    return JsonResponse(data)


@require_GET
def demo_matches(request, nickname):
    from django.db.models import F
    from . import demo_stats, privacy
    from .models import DemoPlayerStat
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitNotFound:
        return JsonResponse({"error": "No FACEIT player with that nickname."}, status=404)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    steamid = ((player.get("games") or {}).get(faceit.GAME) or {}).get("game_player_id")
    if privacy.is_suppressed(player.get("player_id"), steamid, player.get("nickname")):
        return JsonResponse({"error": privacy.UNAVAILABLE}, status=404)
    if not steamid:
        return JsonResponse({"available": False, "nickname": player.get("nickname"), "matches": []})

    limit = max(1, min(30, _int_arg(request, "limit", 30)))
    rows = (
        DemoPlayerStat.objects.filter(steamid=str(steamid))
        .select_related("match")
        .order_by(F("match__finished_at").desc(nulls_last=True), "-match__parsed_at")[:limit]
    )
    matches = []
    for r in rows:
        rounds = r.rounds or 0
        opens = r.opening_kills + r.opening_deaths
        item = {
            "match_id": r.match.match_id,
            "map": r.match.map_name or None,
            "finished_at": r.match.finished_at.isoformat() if r.match.finished_at else None,
            "rounds": rounds,
            "rating": round(r.rating, 2),
            "kills": r.kills,
            "deaths": r.deaths,
            "assists": r.assists,
            "kd": round(r.kills / r.deaths, 2) if r.deaths else float(r.kills),
            "adr": round(r.damage / rounds, 1) if rounds else None,
            "kast": round(r.kast_rounds / rounds * 100, 1) if rounds else None,
            "hs_pct": round(r.hs_kills / r.kills * 100) if r.kills else 0,
            "opening_kills": r.opening_kills,
            "opening_deaths": r.opening_deaths,
            "opening_success": round(r.opening_wins / opens * 100) if opens else None,
            "trade_kills": r.trade_kills,
            "traded_deaths": r.traded_deaths,
            "flash_assists": r.flash_assists,
            "enemies_flashed": r.enemies_flashed,
            "blind_time": round(r.blind_time, 1),
            "clutch_attempts": r.clutch_attempts,
            "clutch_won": r.clutch_won,
        }
        lost = rounds - r.rounds_won
        extra = demo_stats.row_payload(r)
        item.update({
            "impact": extra["impact"],
            "rounds_won": r.rounds_won,
            "score": f"{r.rounds_won}-{lost}",
            "result": "win" if r.rounds_won > lost else ("loss" if r.rounds_won < lost else "draw"),
            "utility": extra["utility"],
            "economy": extra["economy"],
        })
        matches.append(item)
    return JsonResponse({
        "available": bool(matches),
        "nickname": player.get("nickname"),
        "matches": matches,
    })


@require_GET
def have_we_met(request):
    """GET /api/met/?p1=A&p2=B - did two players cross paths?"""
    p1 = request.GET.get("p1", "").strip()
    p2 = request.GET.get("p2", "").strip()
    if not p1 or not p2:
        return JsonResponse({"error": "Provide two players."}, status=400)
    try:
        data = faceit.build_have_we_met(p1, p2)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)
    return JsonResponse(data)


def _int_arg(request, name, default):
    try:
        return int(request.GET.get(name, default))
    except (TypeError, ValueError):
        return default


# Each game says which way its score reads and what counts as a plausible one.
#
# "price" and "trivia" are quizzes: more correct answers is better. "reaction"
# stores milliseconds, where LOWER wins — ordering it the same way would put
# the slowest players on top of the board. The bounds are a sanity filter, not
# a security control: the score arrives from the browser and anyone can post
# whatever they like. What they do is keep the visible board honest-looking
# against fat fingers and casual tampering.
#
# The floor of 80ms is deliberate. Human simple visual reaction bottoms out
# around 100ms, and the fastest esports outliers sit near 120ms; anything under
# 80 means the click was already on its way before the colour changed.
GAME_RULES = {
    "price":    {"low_is_best": False, "min": 0,  "max": 100000},
    "trivia":   {"low_is_best": False, "min": 0,  "max": 100000},
    "reaction": {"low_is_best": True,  "min": 80, "max": 2000},
}
VALID_GAMES = set(GAME_RULES)


@require_GET
def game_leaderboard(request):
    """GET /api/games/leaderboard/?game=price - top 10 scores for a game."""
    game = request.GET.get("game", "")
    rules = GAME_RULES.get(game)
    if not rules:
        return JsonResponse({"error": "Unknown game."}, status=400)
    try:
        from .models import GameScore
        order = "score" if rules["low_is_best"] else "-score"
        rows = GameScore.objects.filter(game=game).order_by(order, "created_at")[:10]
        items = [{"name": r.name, "score": r.score} for r in rows]
    except Exception:
        items = []
    # The client renders the units, so it has to be told which direction wins.
    return JsonResponse({"items": items, "low_is_best": rules["low_is_best"]})


@csrf_exempt
@require_POST
def game_score(request):
    """POST /api/games/score/ {game, name, score} - save a leaderboard score."""
    try:
        body = json.loads(request.body or "{}")
    except ValueError:
        return JsonResponse({"error": "Bad JSON."}, status=400)

    game = str(body.get("game", ""))
    name = str(body.get("name", "")).strip()[:24] or "Anonymous"
    try:
        score = int(body.get("score"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid score."}, status=400)

    rules = GAME_RULES.get(game)
    if not rules or not (rules["min"] <= score <= rules["max"]):
        return JsonResponse({"error": "Invalid submission."}, status=400)

    try:
        from .models import GameScore
        GameScore.objects.create(game=game, name=name, score=score)
    except Exception as exc:
        return JsonResponse({"error": f"Could not save: {exc}"}, status=500)
    return JsonResponse({"ok": True})


@require_GET
def changelog(request):
    """The "What's New" feed, written from the Django admin.

    `latest_id` is what drives the popup: the frontend stores the highest id
    it has shown and only interrupts the visitor again once a newer entry
    exists. Comparing ids rather than dates means backdating an old post in
    the admin won't re-nag everyone.
    """
    from .models import ChangelogEntry

    rows = ChangelogEntry.objects.filter(published=True)[:60]
    entries = [
        {
            "id": e.id,
            "title": e.title,
            "kind": e.kind,
            "kind_label": e.get_kind_display(),
            "lines": e.lines,
            "date": e.published_at.date().isoformat(),
            "highlight": e.highlight,
        }
        for e in rows
    ]
    return JsonResponse({
        "entries": entries,
        "latest_id": max((e["id"] for e in entries), default=0),
        "count": len(entries),
    })


def incidents(request):
    """Public status feed: overall system state + incident history with a
    timestamped update timeline. All content is editable from the Django admin."""
    from django.utils import timezone
    from .models import Incident

    qs = (
        Incident.objects.filter(published=True)
        .prefetch_related("updates")
        .order_by("-started")
    )

    incidents_data = []
    active_impacts = []
    latest_ts = None

    for inc in qs:
        if inc.is_active:
            active_impacts.append(inc.impact)

        updates = []
        for u in inc.updates.all():  # model Meta orders these newest-first
            updates.append({"at": u.at.isoformat(), "status": u.status, "text": u.text})
            if latest_ts is None or u.at > latest_ts:
                latest_ts = u.at

        for ts in (inc.started, inc.resolved):
            if ts and (latest_ts is None or ts > latest_ts):
                latest_ts = ts

        incidents_data.append({
            "id": inc.id,
            "title": inc.title,
            "component": inc.component,
            "endpoint": inc.endpoint,
            "impact": inc.impact,
            "status": inc.status,
            "started": inc.started.isoformat() if inc.started else None,
            "resolved": inc.resolved.isoformat() if inc.resolved else None,
            "updates": updates,
        })

    # Overall banner derived from any still-active incidents.
    if not active_impacts:
        system = {"state": "operational", "text": "All systems operational", "active": False}
    elif "critical" in active_impacts:
        system = {"state": "outage", "text": "Service outage", "active": True}
    elif set(active_impacts) == {"maintenance"}:
        system = {"state": "maintenance", "text": "Under maintenance", "active": True}
    else:
        system = {"state": "degraded", "text": "Degraded performance", "active": True}

    system["updated"] = (latest_ts or timezone.now()).isoformat()

    return JsonResponse({"system": system, "incidents": incidents_data})


@require_GET
def player_clips(request, nickname):
    """A player's Allstar.gg highlight clips. Returns configured=False (and no
    clips) until the Allstar Partner API keys are set in the environment.
    Prefers clips stored via webhook; falls back to Allstar's own store."""
    from . import allstar
    from .models import AllstarClip
    if not allstar.is_configured():
        return JsonResponse({"configured": False, "clips": []})
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    steam_id = (player.get("games", {}).get(faceit.GAME, {}) or {}).get("game_player_id")

    clips = []
    if steam_id:
        rows = list(AllstarClip.objects.filter(steamid=steam_id).exclude(status="Error")[:24])
        clips = [allstar.clip_to_dict(r) for r in rows]
        if not clips:
            clips = allstar.get_user_clips(steam_id)

    return JsonResponse({
        "configured": True,
        "can_generate": allstar.can_generate(),
        "steam_id": steam_id,
        "partner_id": allstar.PARTNER_ID,
        "use_case": allstar.USE_CASE,
        "clips": clips,
    })


@csrf_exempt
@require_POST
def allstar_webhook(request):
    """Receive Allstar clip lifecycle events (Submitted/Processed/OnDemand/Error).
    Must reply 2xx, else Allstar retries every 15 min (up to 8 times)."""
    from . import allstar
    from .models import AllstarClip

    if not allstar.webhook_auth_ok(request.headers.get("Authorization", "")):
        return JsonResponse({"error": "unauthorized"}, status=401)

    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": True})  # 2xx so a malformed body isn't retried forever

    fields = allstar.parse_webhook_event(data)
    clip_id = fields.get("clip_id")
    req_id = fields.get("request_id")

    # Match a (possibly pre-created) row; never overwrite known values with empty
    # ones from a sparse event.
    row = None
    if clip_id:
        row = AllstarClip.objects.filter(clip_id=clip_id).first()
    if row is None and req_id:
        row = AllstarClip.objects.filter(request_id=req_id).first()

    updates = {k: v for k, v in fields.items() if v not in ("", None)}
    try:
        if row:
            for k, v in updates.items():
                setattr(row, k, v)
            row.save()
        elif clip_id or req_id:
            AllstarClip.objects.create(**updates)
    except Exception:
        logger.warning("allstar webhook could not store clip", exc_info=True)

    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def player_clips_generate(request, nickname):
    """Request Allstar POTG clips from a player's recent FACEIT matches (capped)."""
    from . import allstar
    from .models import AllstarClip

    if not allstar.can_generate():
        return JsonResponse({"error": "Clip generation is not enabled."}, status=400)
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    player_id = player["player_id"]
    steam_id = (player.get("games", {}).get(faceit.GAME, {}) or {}).get("game_player_id")
    items = faceit.get_match_stats(player_id, limit=5)

    requested = 0
    for it in items:
        mid = (it.get("stats", {}) or {}).get("Match Id") or it.get("match_id")
        if not mid:
            continue
        if AllstarClip.objects.filter(match_id=mid, steamid=steam_id or "").exists():
            continue
        demo = faceit.get_match_demo_url(mid)
        if not demo:
            continue
        ok, info = allstar.request_potg(demo, steamid=steam_id, match_id=mid)
        if ok:
            data = info if isinstance(info, dict) else {}
            req_id = data.get("requestId") or (data.get("data") or {}).get("requestId") or ""
            AllstarClip.objects.create(
                request_id=req_id, steamid=steam_id or "", match_id=mid,
                demo_url=demo, status="Requested",
            )
            requested += 1
        if requested >= 3:
            break

    return JsonResponse({"requested": requested})


# --- Avatar proxy ----------------------------------------------------------- #
# Share cards are drawn on a <canvas> and exported with toDataURL(). Any image
# from another origin without CORS headers taints that canvas and makes the
# export throw, which is why the card always fell back to plain initials.
# FACEIT's CDN sends no Access-Control-Allow-Origin, so the browser can't fix
# this — the bytes have to come from us instead.
#
# An open image proxy is an SSRF hole, so the host allowlist below is the
# security boundary: never widen it to a user-supplied host.
AVATAR_HOSTS = {
    "distribution.faceit-cdn.net",
    "assets.faceit-cdn.net",
    "cdn.faceit.com",
    "avatars.steamstatic.com",
    "avatars.akamai.steamstatic.com",
    "avatars.cloudflare.steamstatic.com",
    "community.cloudflare.steamstatic.com",
    "steamcdn-a.akamaihd.net",
}
AVATAR_MAX_BYTES = 3 * 1024 * 1024

# Parent domains whose subdomains are all acceptable avatar sources.
#
# The exact-host set above is brittle: FACEIT and Steam both serve images from
# a shifting set of CDN subdomains, and a host that isn't listed gets a 400,
# which the share card sees as a failed image load and silently falls back to
# initials. A missing avatar with no error is the hardest kind of bug to
# notice, and this is the third time the list has needed a name added.
#
# Suffix-matched on the DOT, not with `endswith` alone: plain `endswith` on
# "faceit.com" would also accept "evil-faceit.com" and "faceit.com.attacker.io"
# is excluded by matching the hostname's end exactly.
AVATAR_HOST_SUFFIXES = (
    ".faceit-cdn.net",
    ".faceit.com",
    ".steamstatic.com",
    ".akamaihd.net",
)


def _avatar_host_allowed(host):
    """True for a host we are willing to fetch an image from."""
    if not host:
        return False
    host = host.lower().rstrip(".")
    if host in AVATAR_HOSTS:
        return True
    return any(host.endswith(sfx) for sfx in AVATAR_HOST_SUFFIXES)


@require_GET
def avatar_proxy(request):
    """GET /api/avatar/?url=<image url> - same-origin copy of a remote avatar."""
    from urllib.parse import urlparse

    raw = request.GET.get("url", "").strip()
    if not raw:
        return JsonResponse({"error": "Missing url."}, status=400)

    parsed = urlparse(raw)
    if parsed.scheme != "https" or not _avatar_host_allowed(parsed.hostname):
        return JsonResponse({"error": "Host not allowed."}, status=400)

    cache_key = f"avatar:{raw}"
    hit = cache.get(cache_key)
    if hit is None:
        try:
            from .steam import _insecure
            kw = {"timeout": 10, "headers": useragent.HEADERS, "stream": True}
            try:
                r = _rq.get(raw, **kw)
            except _rq.exceptions.SSLError:
                # Same corporate TLS-inspection escape hatch the Steam layer
                # uses; off unless STEAM_INSECURE is explicitly set.
                if not _insecure():
                    raise
                import urllib3
                urllib3.disable_warnings()
                r = _rq.get(raw, verify=False, **kw)
            if r.status_code != 200:
                return JsonResponse({"error": "Upstream error."}, status=502)
            ctype = r.headers.get("Content-Type", "")
            if not ctype.startswith("image/"):
                return JsonResponse({"error": "Not an image."}, status=400)
            body = r.raw.read(AVATAR_MAX_BYTES + 1, decode_content=True)
            if len(body) > AVATAR_MAX_BYTES:
                return JsonResponse({"error": "Image too large."}, status=413)
        except Exception:
            return JsonResponse({"error": "Fetch failed."}, status=502)
        hit = {"body": body, "ctype": ctype}
        cache.set(cache_key, hit, 24 * 60 * 60)

    resp = HttpResponse(hit["body"], content_type=hit["ctype"])
    resp["Cache-Control"] = "public, max-age=86400"
    # Lets the canvas read the pixels back out instead of tainting.
    resp["Access-Control-Allow-Origin"] = "*"
    return resp


@require_GET
def csgo_stats(request, nickname):
    """
    GET /api/player/<nickname>/csgo/ - the player's frozen CS:GO record.

    A separate call rather than part of the profile payload: most accounts
    never played CS:GO, and the ones that did only need it when someone
    actually switches to that view.
    """
    try:
        player = faceit.get_player_by_nickname(nickname)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)

    data = faceit.build_csgo_stats(player.get("player_id"))
    if not data:
        return JsonResponse({"available": False, "reason": "no_csgo"})
    return JsonResponse(data)


@require_GET
def player_live(request, player_id):
    """GET /api/live/<player_id>/"""
    from . import privacy
    if privacy.is_suppressed(player_id=player_id):
        return JsonResponse({"live": None, "ok": True, "watch": False})
    return JsonResponse(faceit_comp.get_live_status(player_id))


@require_GET
def sitemap_players(request):
    """GET /api/sitemap/players/ - recently searched players for the player sitemap."""
    from .models import TrackedPlayer
    hit = cache.get("sitemap:players")
    if hit is None:
        qs = TrackedPlayer.objects.exclude(last_searched=None).order_by("-last_searched")[:45000]
        from . import privacy
        hit = [{"nickname": p.nickname, "lastmod": p.last_searched.date().isoformat()} for p in qs
               if p.nickname and not privacy.is_suppressed(p.player_id, None, p.nickname)]
        cache.set("sitemap:players", hit, 6 * 60 * 60)
    return JsonResponse({"items": hit})


@require_GET
def player_analysis(request, nickname):
    """GET /api/player/<nickname>/analysis/ - luck, best times, role profile, consistency."""
    from . import analysis, privacy
    try:
        return JsonResponse(analysis.build(nickname))
    except privacy.Suppressed as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except faceit.FaceitError as exc:
        return _faceit_error(exc)
    except Exception as exc:
        return _internal_error(exc)


@csrf_exempt
@require_POST
def player_view(request, player_id):
    from . import player_views, privacy
    if not re.fullmatch(r"[0-9a-f-]{36}", player_id or ""):
        return JsonResponse({"error": "Bad player id."}, status=400)
    nick = (request.GET.get("n") or "")[:100]
    if privacy.is_suppressed(player_id, None, nick):
        return JsonResponse({"error": privacy.UNAVAILABLE}, status=404)
    return JsonResponse({"views": player_views.record(request, {"player_id": player_id, "nickname": nick})})


@require_GET
def players_mini(request):
    from . import player_views
    nicks = (request.GET.get("nicks") or "").split(",")
    return JsonResponse({"players": player_views.minis(nicks)})


@require_GET
def popular_players(request):
    from . import player_views
    try:
        return JsonResponse({"players": player_views.popular()})
    except Exception as exc:
        return _internal_error(exc)


def _elo_row(nick):
    from . import privacy
    key = f"elorow:{nick.lower()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    try:
        privacy.check(nickname=nick)
        p = faceit.get_player_by_nickname(nick)
    except faceit.FaceitError:
        cache.set(key, {"nickname": nick, "found": False}, 60)
        return {"nickname": nick, "found": False}
    cs2 = (p.get("games") or {}).get(faceit.GAME) or {}
    if privacy.is_suppressed(p.get("player_id"), cs2.get("game_player_id"), p.get("nickname")):
        return {"nickname": nick, "found": False}
    last = []
    try:
        for it in faceit.get_match_stats(p["player_id"], limit=5):
            s = it.get("stats") or {}
            last.append({
                "match_id": s.get("Match Id"),
                "win": faceit._to_int(s.get("Result")) == 1,
                "map": s.get("Map"),
                "score": s.get("Score"),
                "kills": faceit._to_int(s.get("Kills")),
                "deaths": faceit._to_int(s.get("Deaths")),
                "adr": s.get("ADR"),
                "finished_at": faceit._ts_seconds(s.get("Match Finished At")),
            })
    except faceit.FaceitError:
        pass
    row = {
        "found": True,
        "nickname": p.get("nickname"),
        "player_id": p.get("player_id"),
        "avatar": p.get("avatar") or None,
        "country": p.get("country"),
        "level": cs2.get("skill_level"),
        "elo": cs2.get("faceit_elo"),
        "last": last,
    }
    cache.set(key, row, 120)
    return row


@require_GET
def elo_batch(request):
    """GET /api/elo/?nicks=a,b,c - light ELO/level/last-5 lookup for up to 25 players (bot use)."""
    from concurrent.futures import ThreadPoolExecutor
    nicks = [n.strip() for n in (request.GET.get("nicks") or "").split(",") if n.strip()][:25]
    if not nicks:
        return JsonResponse({"players": []})
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(_elo_row, nicks))
    return JsonResponse({"players": rows})
