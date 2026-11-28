import datetime
from concurrent.futures import ThreadPoolExecutor

from django.core.cache import cache
from django.db.models import F, Sum
from django.utils import timezone

from . import faceit, privacy
from .analytics import _is_bot, visitor_hash
from .apikeys import SITE_ORIGINS
from .models import PlayerView, PlayerViewDay, TrackedPlayer

FEATURED = ["donk666", "ZywOo", "m0NESY", "ropz", "akkaman321", "NiKo", "Twistzz", "sh1ro", "XANTARES", "jL"]
POPULAR_SIZE = 10


def _from_browser(request):
    origin = (request.META.get("HTTP_ORIGIN") or "").strip().rstrip("/")
    return bool(origin) and origin in SITE_ORIGINS and not _is_bot(request)


def total(player_id):
    key = f"pviews:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    n = PlayerView.objects.filter(player_id=player_id).values_list("views", flat=True).first() or 0
    cache.set(key, n, 300)
    return n


def record(request, data):
    pid = data.get("player_id")
    nick = data.get("nickname") or ""
    if not pid:
        return 0
    try:
        if _from_browser(request):
            if nick and cache.add(f"lsb:{pid}", 1, 60):
                TrackedPlayer.objects.update_or_create(
                    player_id=pid, defaults={"nickname": nick, "last_searched": timezone.now()},
                )
            day = timezone.localdate()
            vh = visitor_hash(request, day)
            if cache.add(f"pv:{day.isoformat()}:{pid}:{vh}", 1, 36 * 60 * 60):
                if not PlayerView.objects.filter(player_id=pid).update(views=F("views") + 1, nickname=nick):
                    PlayerView.objects.get_or_create(player_id=pid, defaults={"nickname": nick, "views": 1})
                if not PlayerViewDay.objects.filter(day=day, player_id=pid).update(views=F("views") + 1, nickname=nick):
                    PlayerViewDay.objects.get_or_create(day=day, player_id=pid, defaults={"nickname": nick, "views": 1})
                cache.delete(f"pviews:{pid}")
        return total(pid)
    except Exception:
        return 0


def mini(nick):
    key = f"pmini:{(nick or '').strip().lower()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    try:
        privacy.check(nickname=nick)
        p = faceit.get_player_by_nickname(nick)
    except faceit.FaceitError:
        cache.set(key, {"nickname": nick, "found": False}, 30 * 60)
        return {"nickname": nick, "found": False}
    cs2 = (p.get("games") or {}).get(faceit.GAME) or {}
    if privacy.is_suppressed(p.get("player_id"), cs2.get("game_player_id"), p.get("nickname")):
        return {"nickname": nick, "found": False}
    row = {
        "found": True,
        "nickname": p.get("nickname") or nick,
        "player_id": p.get("player_id"),
        "avatar": p.get("avatar") or None,
        "country": (p.get("country") or "").lower() or None,
        "level": cs2.get("skill_level"),
        "elo": cs2.get("faceit_elo"),
        "verified": bool(p.get("verified")),
    }
    cache.set(key, row, 6 * 60 * 60)
    return row


def minis(nicks):
    nicks = [n for n in dict.fromkeys(n.strip() for n in nicks if n and n.strip())][:24]
    if not nicks:
        return []
    with ThreadPoolExecutor(max_workers=6) as pool:
        return [r for r in pool.map(mini, nicks) if r.get("found")]


def popular():
    hit = cache.get("popular:v1")
    if hit is not None:
        return hit
    since = timezone.localdate() - datetime.timedelta(days=7)
    hidden = privacy.load()
    top = (PlayerViewDay.objects.filter(day__gte=since)
           .values("player_id", "nickname")
           .annotate(n=Sum("views"))
           .order_by("-n")[:30])
    trending = [r for r in top
                if r["n"] >= 3 and r["player_id"] not in hidden["ids"]
                and (r["nickname"] or "").lower() not in hidden["names"]]
    names = [r["nickname"] for r in trending[:POPULAR_SIZE // 2]] + FEATURED
    out = []
    seen = set()
    for r in minis(names):
        k = r["nickname"].lower()
        if k in seen:
            continue
        seen.add(k)
        r["views"] = total(r["player_id"]) if r.get("player_id") else 0
        out.append(r)
        if len(out) >= POPULAR_SIZE:
            break
    cache.set("popular:v1", out, 15 * 60)
    return out
