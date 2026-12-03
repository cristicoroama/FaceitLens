"""
Service that talks to the FACEIT Data API v4.
Docs: https://developers.faceit.com/docs/tools/data-api
"""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import logging

import requests
from django.core.cache import cache
from requests.adapters import HTTPAdapter

logger = logging.getLogger(__name__)

FACEIT_API_KEY = os.environ.get("FACEIT_API_KEY", "")
BASE_URL = "https://open.faceit.com/data/v4"
GAME = "cs2"

# How long (seconds) to keep a player summary cached.
CACHE_TTL = 180


class FaceitError(Exception):
    """Raised when the FACEIT API responds with a non-200 status."""


class FaceitNotFound(FaceitError):
    pass


class FaceitRateLimited(FaceitError):
    def __init__(self, retry_after=5):
        self.retry_after = max(1, int(retry_after))
        super().__init__("FACEIT is rate limiting us, try again in a few seconds")


class FaceitUnavailable(FaceitError, requests.ConnectionError):
    pass


def _headers():
    if not FACEIT_API_KEY:
        raise FaceitError("FACEIT_API_KEY is not set in the environment.")
    return {"Authorization": f"Bearer {FACEIT_API_KEY}"}


MAX_RETRIES = 2
MAX_RETRY_WAIT = 5.0
RETRY_STATUSES = (502, 503, 504)
PLAYER_TTL = 60
MATCH_STATS_TTL = CACHE_TTL + 120

_session = requests.Session()
_session.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=32))
_sleep = time.sleep


def _retry_after(resp, default=2.0):
    raw = (resp.headers.get("Retry-After") or "").strip()
    if not raw:
        return default
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        when = parsedate_to_datetime(raw)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return default


def _get(path, params=None):
    headers = _headers()
    waited = 0.0
    attempt = 0
    while True:
        try:
            resp = _session.get(f"{BASE_URL}{path}", headers=headers, params=params, timeout=10)
        except (requests.ConnectionError, requests.exceptions.ConnectTimeout) as exc:
            delay = 0.5 * (2 ** attempt)
            if attempt < MAX_RETRIES and waited + delay <= MAX_RETRY_WAIT:
                attempt += 1
                waited += delay
                _sleep(delay)
                continue
            logger.warning("FACEIT %s unreachable: %s", path, exc)
            raise FaceitUnavailable("FACEIT is not responding, try again in a few seconds") from exc
        except requests.Timeout as exc:
            logger.warning("FACEIT %s timed out", path)
            raise FaceitUnavailable("FACEIT is not responding, try again in a few seconds") from exc

        status = resp.status_code
        if status == 200:
            return resp.json()
        if status == 404:
            raise FaceitNotFound("Resource not found (404).")
        if status == 429:
            delay = _retry_after(resp)
            if attempt < MAX_RETRIES and waited + delay <= MAX_RETRY_WAIT:
                attempt += 1
                waited += delay
                _sleep(delay)
                continue
            logger.warning("FACEIT %s rate limited, retry after %.1fs", path, delay)
            raise FaceitRateLimited(retry_after=max(delay, 1))
        if status in RETRY_STATUSES:
            delay = 0.5 * (2 ** attempt)
            if attempt < MAX_RETRIES and waited + delay <= MAX_RETRY_WAIT:
                attempt += 1
                waited += delay
                _sleep(delay)
                continue
        logger.warning("FACEIT %s responded %s: %s", path, status, resp.text[:200])
        raise FaceitError(f"FACEIT API responded with {status}.")


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_player_by_nickname(nickname):
    """Return a player's basic details by nickname."""
    key = f"pnick:{(nickname or '').strip().lower()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    player = _get("/players", params={"nickname": nickname})
    cache.set(key, player, PLAYER_TTL)
    return player


def _extract_steam_id(text):
    """Pull a 17-digit SteamID64 out of a raw input or a Steam profile URL."""
    import re
    m = re.search(r"(7656\d{13})", text or "")
    return m.group(1) if m else None


def get_player_by_steam(steam_input):
    """
    Resolve a FACEIT player from a SteamID64 or a steamcommunity.com/profiles URL.
    Vanity URLs (steamcommunity.com/id/<name>) can't be resolved without a Steam
    API key, so those are rejected with a helpful message.
    """
    steam_id = _extract_steam_id(steam_input)
    if not steam_id:
        raise FaceitError(
            "Couldn't read a SteamID64. Paste a steamcommunity.com/profiles/ link "
            "or a 17-digit Steam ID (custom /id/ URLs aren't supported)."
        )
    return _get("/players", params={"game": GAME, "game_player_id": steam_id})


# The regions FACEIT actually ranks. Anything else 400s, so validate before
# spending a request.
REGIONS = {
    "EU": "Europe",
    "NA": "North America",
    "SA": "South America",
    "SEA": "Southeast Asia",
    "OCE": "Oceania",
}

# FACEIT caps a single rankings page at 100.
LEADERBOARD_PAGE = 100


def get_leaderboard(region, country=None, offset=0, limit=100):
    """A page of the CS2 ELO ranking for a region, optionally one country.

    This is the only leaderboard FACEIT publishes — there is no endpoint for
    "top players by K/D" and friends, so everything here is ELO order.
    Cached briefly: the ranking barely moves minute to minute, and without a
    cache a few people paging through would burn the API budget fast.
    """
    region = (region or "EU").upper()
    if region not in REGIONS:
        raise FaceitError(
            f"Unknown region '{region}'. Use one of: {', '.join(REGIONS)}."
        )

    offset = max(0, int(offset or 0))
    limit = max(1, min(int(limit or LEADERBOARD_PAGE), LEADERBOARD_PAGE))
    country = (country or "").strip().lower() or None

    cache_key = f"lb:{region}:{country or '-'}:{offset}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    params = {"offset": offset, "limit": limit}
    if country:
        params["country"] = country

    data = _get(f"/rankings/games/{GAME}/regions/{region}", params=params)
    items = [
        {
            "position": it.get("position"),
            "nickname": it.get("nickname"),
            "player_id": it.get("player_id"),
            "elo": it.get("faceit_elo"),
            "level": it.get("game_skill_level"),
            "country": it.get("country"),
        }
        for it in (data.get("items") or [])
    ]

    result = {
        "items": items,
        "region": region,
        "region_label": REGIONS[region],
        "country": country,
        "offset": offset,
        "limit": limit,
        # FACEIT doesn't return a total, so "is there more" is simply whether
        # this page came back full.
        "has_more": len(items) == limit,
    }
    cache.set(cache_key, result, 5 * 60)
    return result


# Per-match multi-kill fields, if FACEIT exposes them in player_stats.
MULTIKILL_FIELDS = {
    "triple": "Triple Kills",
    "quadro": "Quadro Kills",
    "penta": "Penta Kills",
}


def _num(value):
    """A float, or None. FACEIT sends every stat as a string."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _rate(won, total):
    """`won / total` as a percentage, or None when nobody tried.

    Zero attempts and zero successes are different facts. A player who never
    took an entry duel has no entry success rate; rendering that as 0% would
    accuse them of losing duels they never entered.
    """
    w, t = _to_int(won), _to_int(total)
    if not t:
        return None
    return round((w or 0) / t * 100)


# --- Twitch handle, from FACEIT's internal API ------------------------------ #
#
# THIS IS NOT THE PUBLIC API. It is api.faceit.com, the one faceit.com itself
# calls, and it is undocumented, unversioned and covered by no terms. It is
# used here because the public Data API v4 genuinely does not carry this:
# `Player.platforms` is declared as a free-form map but only ever returns
# `steam`, verified against donk666, ropz and ZywOo. The word "twitch" appears
# exactly once in the whole v4 spec, under Organizer, never under Player.
#
# What the internal one returns, for /users/v1/nicknames/<nickname>:
#     "streaming": { "twitch_id": "s1mple" }
#
# No key, no auth, no bot check — it is what every browser hits when it opens a
# FACEIT profile. But FACEIT promised it to nobody and can change or close it
# tomorrow, so every failure here is swallowed and the caller gets None. A
# missing Twitch button is the correct outcome of that; a broken profile page
# is not. If this ever stops working, delete the function — nothing else in
# the payload depends on it.

INTERNAL_BASE = "https://api.faceit.com"
TWITCH_TTL = 12 * 60 * 60


COSMETICS_URL = "https://www.faceit.com/api/cosmetic-items/v2/users/{}/cosmetic-items"
COSMETICS_TTL = 6 * 60 * 60
_CDN_RE = re.compile(r"^https://(distribution\.faceit-cdn\.net|cdn\.faceit\.com|assets\.faceit-cdn\.net)/[\w./-]+$")


def _cdn(url):
    url = (url or "").strip()
    return url if _CDN_RE.match(url) else None


def cover_tone(url):
    url = _cdn(url)
    if not url:
        return None
    import hashlib
    key = "faceit:covertone:" + hashlib.sha1(url.encode()).hexdigest()
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        resp = requests.get(url, timeout=4, stream=True, headers={"User-Agent": "faceit-lens.com"})
        if resp.status_code != 200:
            cache.set(key, "", COSMETICS_TTL)
            return None
        data = resp.raw.read(6 * 1024 * 1024, decode_content=True)
        from io import BytesIO
        from PIL import Image
        img = Image.open(BytesIO(data))
        img.seek(0)
        img = img.convert("L").resize((32, 18))
        px = list(img.getdata())
        left = [px[y * 32 + x] for y in range(18) for x in range(20)]
        mean = sum(left) / len(left)
        bright = sum(1 for v in left if v > 190) / len(left)
        tone = "light" if mean > 135 or bright > 0.35 else "dark"
    except Exception:
        return None
    cache.set(key, tone, 7 * 24 * 60 * 60)
    return tone


def get_cosmetics(player_id):
    if not player_id:
        return None
    key = f"faceit:cosmetics:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        resp = requests.get(
            COSMETICS_URL.format(player_id),
            params={"active": "true", "offset": 0, "limit": 20},
            timeout=4,
            headers={"User-Agent": "faceit-lens.com"},
        )
        if resp.status_code != 200:
            cache.set(key, {}, COSMETICS_TTL)
            return None
        items = (resp.json() or {}).get("payload") or []
    except Exception:
        return None

    out = {}
    for it in items:
        if not it.get("active"):
            continue
        props = it.get("cosmetic_properties") or {}
        name = str(it.get("name") or "")[:80]
        card = props.get("profile_card")
        frame = props.get("avatar_frame")
        if card and "card" not in out:
            image = _cdn(card.get("background_url")) or _cdn(card.get("profile_url"))
            animated = _cdn(card.get("animated_background_url")) or _cdn(card.get("animated_profile_url"))
            if image or animated:
                out["card"] = {"name": name, "image": image, "animated": animated}
        if frame and "frame" not in out:
            image = _cdn(frame.get("frame_large_url")) or _cdn(frame.get("frame_medium_url"))
            animated = _cdn(frame.get("animated_frame_large_url")) or _cdn(frame.get("animated_frame_medium_url"))
            if image or animated:
                out["frame"] = {"name": name, "image": image, "animated": animated}
    cache.set(key, out, COSMETICS_TTL)
    return out or None


def get_internal_profile(nickname):
    """Trimmed payload from FACEIT's internal user endpoint, or None.

    Undocumented, unauthenticated, and not part of the Data API contract — it
    can vanish without notice, so nothing here is load-bearing. It carries two
    things the public API does not: the linked Twitch channel and the date the
    account was created.

    Cached as a small dict rather than the raw body. The real response also
    carries a `friends` array that runs to hundreds of UUIDs on an old account,
    none of which we display, and caching that would be storing a few hundred
    KB per player to read two fields out of it.
    """
    if not nickname:
        return None
    key = f"faceit:internal3:{str(nickname).lower()}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None

    try:
        # Short timeout on purpose: this is a decoration on a page that has
        # seven other calls to make, and it must never be the slow one.
        resp = requests.get(
            f"{INTERNAL_BASE}/users/v1/nicknames/{nickname}",
            timeout=4,
            headers={"User-Agent": "faceit-lens.com"},
        )
        if resp.status_code != 200:
            cache.set(key, {}, TWITCH_TTL)
            return None
        body = resp.json() or {}
    except Exception:
        # Not cached as absent: a timeout or a blip should be retried later,
        # unlike a 200 that genuinely carries nothing.
        return None

    payload = body.get("payload") or body

    handle = ((payload.get("streaming") or {}).get("twitch_id") or "").strip()
    # Same rule as the public platforms map: a handle, never a URL. The value
    # ends up in an href and comes from something a user typed.
    if not handle or _looks_like_url(handle):
        handle = None

    # `created_at` and `activated_at` are the same instant on every account
    # checked; created_at is the one that means what it says.
    created = _iso_or_none(payload.get("created_at") or payload.get("activated_at"))

    tags = [
        t for t in (payload.get("tags") or [])
        if isinstance(t, str) and (t.startswith("PIN_") or t.startswith("season"))
    ][:200]
    friends = [f for f in (payload.get("friends") or []) if isinstance(f, str) and len(f) <= 64][:1500]
    cs2_internal = (payload.get("games") or {}).get("cs2") or {}
    region_at = _iso_or_none(cs2_internal.get("region_updated_at_v2") or cs2_internal.get("region_updated_at"))
    out = {
        "twitch": handle[:64] if handle else None,
        "created_at": created,
        "tags": tags,
        "friends": friends,
        "region_updated_at": region_at,
    }
    cache.set(key, out, TWITCH_TTL)
    return out


def _iso_or_none(v):
    """Normalise an ISO-8601 timestamp to UTC, or return None.

    Validated rather than trusted: this comes from an undocumented endpoint and
    goes into the page as a date. A string that isn't a date should render as
    nothing, not as "Invalid Date".

    Parsed with the offset intact rather than truncated at 19 characters. Every
    value seen so far ends in "Z", but on a "+03:00" one, chopping the offset
    and appending "Z" would relabel a local time as UTC and move the instant
    three hours.
    """
    if not v or not isinstance(v, str):
        return None
    try:
        # fromisoformat only learned to accept "Z" in 3.11; the swap keeps this
        # working on older runtimes.
        dt = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _looks_like_url(v):
    """True if this is a link rather than a handle.

    Deliberately not a blanket ban on ":" — the first version of this checked
    for a bare colon and silently dropped every Steam id, because FACEIT
    returns them as "STEAM_0:1:36968273". Colons are legal in a handle; a
    scheme, a host or a query is not.
    """
    s = v.lower()
    return (
        "//" in s
        or s.startswith(("http:", "https:", "www."))
        or any(c in s for c in "/\\?#& ")
    )


def _clean_platforms(raw):
    """Linked third-party accounts, whitelisted and stripped.

    FACEIT hands back a free-form map, so this only passes through the four
    platforms the UI knows how to link. A whitelist rather than a pass-through
    because the values go straight into an href: an unknown key with a
    surprising value would be a link the site builds out of data it never
    checked.
    """
    known = {"steam", "twitch", "youtube", "discord"}
    out = {}
    for key, value in (raw or {}).items():
        k = str(key).strip().lower()
        # The internal API nests these ({"steam": {"id64": ...}}); the public
        # one is flat. Take the flat string and ignore anything structured.
        v = str(value or "").strip() if not isinstance(value, dict) else ""
        if k in known and v and not _looks_like_url(v):
            out[k] = v[:64]
    return out or None


def _merge_platforms(raw, twitch_handle):
    """The public platforms map plus the Twitch handle, as one dict."""
    out = _clean_platforms(raw) or {}
    if twitch_handle:
        out["twitch"] = twitch_handle
    return out or None


def _match_extras(ps, rounds):
    """Entry, clutch, utility and flash figures for one player in one match.

    None of this costs an extra request: every key below is already in the
    `player_stats` block that `/matches/{id}/stats` returns, and the site was
    reading nine of the forty-six it sends. These are the ones that carry
    information the scoreboard columns cannot — a 0.79 K/D means one thing from
    the player who opened half the rounds and another from the one who never
    took a duel.

    Key names are verbatim from a real response, not from the documentation,
    which declares `player_stats` a free-form map and lists no keys at all.
    Anything absent stays None: older matches predate CS2's richer stats block,
    and a missing figure must not read as a zero.
    """
    r = _to_int(rounds) or 0

    entry_count = _to_int(ps.get("Entry Count"))
    entry_wins = _to_int(ps.get("Entry Wins"))
    v1_count = _to_int(ps.get("1v1Count"))
    v1_wins = _to_int(ps.get("1v1Wins"))
    v2_count = _to_int(ps.get("1v2Count"))
    v2_wins = _to_int(ps.get("1v2Wins"))
    flash_count = _to_int(ps.get("Flash Count"))
    flash_ok = _to_int(ps.get("Flash Successes"))
    util_count = _to_int(ps.get("Utility Count"))
    util_ok = _to_int(ps.get("Utility Successes"))
    sniper = _to_int(ps.get("Sniper Kills"))

    return {
        # Opening duels: who takes the first fight, and how it goes.
        "entries": entry_count,
        "entry_wins": entry_wins,
        "entry_rate": _rate(entry_wins, entry_count),
        # Share of the team's rounds this player opened.
        "entry_share": round(entry_count / r * 100) if r and entry_count else None,
        "first_kills": _to_int(ps.get("First Kills")),

        # Clutches. Kept split, because 1v1 and 1v2 are not the same ask.
        "clutch_kills": _to_int(ps.get("Clutch Kills")),
        "v1_count": v1_count,
        "v1_wins": v1_wins,
        "v2_count": v2_count,
        "v2_wins": v2_wins,
        "clutch_count": (v1_count or 0) + (v2_count or 0) or None,
        "clutch_wins": (v1_wins or 0) + (v2_wins or 0) if (v1_count or v2_count) else None,

        # Utility. `enemies` is people hurt, `damage` is the total dealt.
        "util_damage": _to_int(ps.get("Utility Damage")),
        "util_count": util_count,
        "util_successes": util_ok,
        "util_enemies": _to_int(ps.get("Utility Enemies")),
        "util_dpr": _num(ps.get("Utility Damage per Round in a Match")),

        # Flashes — the clearest support signal in the whole block.
        "flashes": flash_count,
        "flash_successes": flash_ok,
        "enemies_flashed": _to_int(ps.get("Enemies Flashed")),
        "flashes_pr": _num(ps.get("Flashes per Round in a Match")),

        # Only what identifies the AWPer. FACEIT also sends pistol, knife and
        # Zeus kills, and a precomputed success rate for both utility and
        # flashes; none are here, because the UI shows successes over attempts
        # instead of a percentage, and the novelty kills answer no question
        # anyone asks. They are one line away in `ps` if that changes.
        "sniper_kills": sniper,
        "sniper_rate": _num(ps.get("Sniper Kill Rate per Round")),
    }


# --- ESEA / league placement ---------------------------------------------- #
#
# The chain FACEIT makes you walk to answer "what division is this player in":
#
#     match.competition_id  ->  /matchmakings/{id}      -> league_id
#     league_id             ->  /leagues/{id}           -> current season number
#     league + season + pid ->  .../players/{pid}       -> division, tier, points
#
# Three hops before the first useful byte, and the last one is per player, so a
# ten-player room is twelve requests on top of everything else the page already
# makes. That is the whole reason for the cache TTLs below rather than one
# blanket value: the first two hops describe the competition and change once a
# season, while a player's standing moves after every match they play.
#
# Every function here returns None instead of raising. A missing division is a
# blank badge; a raised exception is a broken match room, and the division is
# the least important thing on the page.

LEAGUE_TTL = 12 * 60 * 60      # matchmaking -> league, league -> season
PLACEMENT_TTL = 30 * 60        # a player's division and points


def _league_for_matchmaking(matchmaking_id):
    """The league behind a matchmaking queue, or None if it has no league."""
    if not matchmaking_id:
        return None
    key = f"faceit:mm-league:{matchmaking_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        mm = _get(f"/matchmakings/{matchmaking_id}")
    except Exception:
        return None
    league_id = (mm or {}).get("league_id") or ""
    # Cached even when empty: most queues are plain matchmaking with no league,
    # and re-asking on every page load would be twelve wasted requests a minute.
    cache.set(key, league_id, LEAGUE_TTL)
    return league_id or None


def _current_season(league_id):
    """The season number currently running in a league, or None."""
    if not league_id:
        return None
    key = f"faceit:league-season:{league_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        league = _get(f"/leagues/{league_id}")
    except Exception:
        return None
    season = ((league or {}).get("season") or {}).get("number")
    cache.set(key, season or "", LEAGUE_TTL)
    return season or None


def _placement(league_id, season, player_id):
    """One player's standing in a league season, or None if unplaced.

    A 404 here is the normal case, not an error: it means the player never
    entered this league, which is true of most of any given lobby.
    """
    if not (league_id and season and player_id):
        return None
    key = f"faceit:placement:{league_id}:{season}:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        p = _get(f"/leagues/{league_id}/seasons/{season}/players/{player_id}")
    except Exception:
        cache.set(key, "", PLACEMENT_TTL)
        return None

    out = {
        "division": p.get("division_name"),
        "tier": p.get("division_tier"),
        "type": p.get("division_type"),
        "points": p.get("points"),
        "position": p.get("position"),
    }
    # A row with no division name is a placement in name only.
    if not out["division"]:
        cache.set(key, "", PLACEMENT_TTL)
        return None
    cache.set(key, out, PLACEMENT_TTL)
    return out


def _match_role(x, kills, rounds):
    """A role read off what the player actually did, not what they call it.

    This is the thing the raw columns can't say. Two players both finish 0.79
    K/D; one opened a fifth of the rounds and died doing it, the other never
    took a duel and threw flashes. The scoreboard prints the same number for
    both, and the number is the least interesting thing about either.

    Returns one role, strongest signal first, or None. None is the common and
    correct answer: most players in most matches are just riflers, and labelling
    everyone would make the label worthless.

    The thresholds are judgement, not measurement — the data brackets them but
    doesn't fix them. They are set where a human watching the demo would agree:

      awp     a third of their kills with the AWP, and at least three of them,
              so one lucky pickup off the ground doesn't make someone an AWPer.
      entry   opens at least three rounds in ten, and at least five rounds
              outright.
      support two flashes every three rounds, or eight utility damage per
              round.

    The entry and support marks were both raised after seeing them on a real
    room: at a fifth of the rounds, five of ten players came back "entry",
    which is not a reading of anything. Opening four rounds of sixteen is what
    an ordinary rifler does by accident. The badge has to mean the player went
    in first as a job, so the bar is where only one or two on a side clear it.
    """
    if not x:
        return None

    k = _to_int(kills) or 0
    sniper = x.get("sniper_kills") or 0
    if sniper >= 3 and k and sniper / k >= 0.30:
        return "awp"

    if (x.get("entry_share") or 0) >= 30 and (x.get("entries") or 0) >= 5:
        return "entry"

    if (x.get("flashes_pr") or 0) >= 0.66 or (x.get("util_dpr") or 0) >= 8:
        return "support"

    return None


def _match_damage(ps, rounds):
    """Total damage in a match.

    FACEIT does publish the real total, as `Damage` — an earlier version of
    this said it didn't and multiplied ADR by the rounds instead. That was
    wrong twice over: it is a guess standing in for a fact, and it disagrees
    with the fact. On a 16-round map, ADR 69.8 x 16 rounds to 1117 where the
    API says 1116, because the published ADR is itself rounded to one decimal.

    The derivation stays as a fallback, since older matches in a player's
    history predate the richer stats block and carry ADR but no `Damage`.
    """
    real = ps.get("Damage")
    try:
        return int(float(real))
    except (TypeError, ValueError):
        pass

    adr = ps.get("ADR") or ps.get("Average Damage per Round")
    try:
        return int(round(float(adr) * int(rounds)))
    except (TypeError, ValueError):
        return None


def build_multikills(items):
    """
    Aggregate multi-kills over recent matches IF the API exposes them.
    Returns totals + per-match averages, or None when unavailable.
    """
    if not items:
        return None
    found = False
    totals = {k: 0.0 for k in MULTIKILL_FIELDS}
    for it in items:
        s = it.get("stats", {})
        for key, field in MULTIKILL_FIELDS.items():
            v = s.get(field)
            if v is not None:
                found = True
                try:
                    totals[key] += float(v)
                except (TypeError, ValueError):
                    pass
    if not found:
        return None
    n = len(items)
    return {
        "matches": n,
        "triple_total": int(totals["triple"]),
        "quadro_total": int(totals["quadro"]),
        "penta_total": int(totals["penta"]),
        "triple_avg": round(totals["triple"] / n, 2),
        "quadro_avg": round(totals["quadro"] / n, 2),
        "penta_avg": round(totals["penta"] / n, 2),
    }


LEGACY_GAME = "csgo"
GAME_LABELS = {"cs2": "CS2", "csgo": "CS:GO"}
GAME_HISTORY_TTL = 6 * 60 * 60


def build_game_history(player, player_id):
    """Matches played per Counter-Strike title, newest game first.

    FACEIT kept CS:GO as a separate game after the CS2 migration rather than
    folding the records together, so a veteran's real match count is split
    across two ids and a profile showing only `cs2` understates them — 1,686
    matches where the account has 4,059.

    The lifetime totals live behind /players/{id}/stats/{game}, one call per
    game, so only the games actually present on the profile are fetched and the
    result is cached for hours: a retired CS:GO total never changes again.
    """
    games = (player or {}).get("games") or {}
    present = [g for g in (GAME, LEGACY_GAME) if g in games]
    if not present:
        return []

    key = f"gamehist:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit

    def one(game_id):
        entry = games.get(game_id) or {}
        try:
            raw = _get(f"/players/{player_id}/stats/{game_id}")
            # Segments, not lifetime.Matches — see segment_totals. On a checked
            # account the CS2 lifetime counter read 270 where the real split is
            # 240 CS2 and 30 CS:GO, so a per-game panel fed from lifetime shows
            # the whole career under CS2 and then lists CS:GO again beneath it.
            totals = segment_totals(raw)
            matches = (totals or {}).get("matches")
            if matches is None:
                matches = _to_int((raw.get("lifetime") or {}).get("Matches"))
        except FaceitError:
            matches = None
        return {
            "game": game_id,
            "label": GAME_LABELS.get(game_id, game_id.upper()),
            "matches": matches,
            "level": _as_level(entry.get("skill_level")),
            "elo": _to_int(entry.get("faceit_elo")),
            "region": entry.get("region"),
            "current": game_id == GAME,
        }

    with ThreadPoolExecutor(max_workers=len(present)) as pool:
        rows = list(pool.map(one, present))

    rows = [r for r in rows if r["matches"] or r["level"]]
    cache.set(key, rows, GAME_HISTORY_TTL)
    return rows


def get_player_stats(player_id):
    """Lifetime + per-map stats for CS2."""
    return _get(f"/players/{player_id}/stats/{GAME}")


def get_player_history(player_id, limit=10, offset=0):
    """The player's most recent matches."""
    data = _get(f"/players/{player_id}/history", params={"game": GAME, "offset": offset, "limit": limit})
    return data.get("items", [])


# What FACEIT's history endpoint reports while a match is still open.
#
# Split by meaning rather than lumped together, because they are not the same
# claim. ONGOING is the only one that means "this person is in a server right
# now"; READY means the room exists and the map veto is happening, which is
# worth showing but is not yet play; MANUAL_RESULT is a finished match waiting
# on an admin, which overlay.py used to count as live and should not — a badge
# that stays lit for an hour after the game ended discredits every other number
# on the page.
LIVE_STATUS = "ONGOING"
STARTING_STATUS = "READY"


def find_live_match(items):
    """The match this player is in right now, or None.

    Reads the history list the profile already fetched, so this costs no extra
    FACEIT call — an open match is simply the newest entry, carrying a status
    other than FINISHED.
    """
    for m in items or []:
        status = (m.get("status") or "").upper()
        if status not in (LIVE_STATUS, STARTING_STATUS):
            continue

        teams = m.get("teams") or {}
        picks = ((m.get("voting") or {}).get("map") or {}).get("pick") or []
        started = _to_int(m.get("started_at"))

        return {
            "match_id": m.get("match_id"),
            "state": "live" if status == LIVE_STATUS else "starting",
            # The veto has not run yet on a READY match, so there is often no
            # map to name. Saying "starting" with no map beats inventing one.
            "map": picks[0] if picks else None,
            "competition": m.get("competition_name"),
            "teams": [t.get("nickname") for t in teams.values() if t and t.get("nickname")],
            "started_at": started,
            "faceit_url": (m.get("faceit_url") or "").replace("{lang}", "en") or None,
        }
    return None


def get_recent_history(player_id, total=250):
    """History for `total` matches, paginated 100 at a time.

    The stats endpoint carries the numbers but not which hub or championship a
    match belonged to; the history endpoint carries the competition but no
    stats. Neither is enough alone, so both are fetched over the same window
    and joined on match id.
    """
    items = []
    offset = 0
    while len(items) < total:
        batch = get_player_history(player_id, limit=min(100, total - len(items)), offset=offset)
        if not batch:
            break
        items.extend(batch)
        if len(batch) < 100:
            break
        offset += 100
    return items[:total]


# Approximate ELO gained/lost per match (FACEIT does not expose the real value).
ELO_PER_MATCH = 25


def get_match_stats(player_id, limit=30, offset=0, to=None):
    """Per-match stats (contain the win/loss result and the date)."""
    params = {"offset": offset, "limit": limit}
    if to:
        params["to"] = int(to)
    data = _get(f"/players/{player_id}/games/{GAME}/stats", params=params)
    return data.get("items", [])


def get_recent_match_stats(player_id, total=200):
    """Fetch up to `total` recent matches, paginating 100 at a time."""
    key = f"rms:{player_id}"
    hit = cache.get(key)
    if hit and (hit.get("complete") or len(hit.get("items") or []) >= total):
        return hit["items"][:total]
    def ms(it):
        ts = _to_int((it.get("stats") or {}).get("Match Finished At"))
        if ts is not None and ts < 1_000_000_000_000:
            ts *= 1000
        return ts

    items = []
    seen = set()
    to = None
    complete = False
    while len(items) < total:
        batch = get_match_stats(player_id, limit=100, to=to)
        if to and batch and any((ms(it) or 0) > to for it in batch):
            batch = get_match_stats(player_id, limit=100, to=to // 1000)
            if batch and any((ms(it) or 0) > to for it in batch):
                break
        if not batch:
            complete = True
            break
        oldest = None
        for it in batch:
            st = it.get("stats") or {}
            mid = st.get("Match Id") or st.get("Match ID")
            ts = ms(it)
            if ts is not None and (oldest is None or ts < oldest):
                oldest = ts
            if mid and mid in seen:
                continue
            if mid:
                seen.add(mid)
            items.append(it)
        if len(batch) < 100 or oldest is None or (to is not None and oldest >= to):
            complete = len(batch) < 100
            break
        to = oldest - 1
    if not hit or complete or len(items) >= len(hit.get("items") or []):
        cache.set(key, {"items": items, "complete": complete}, MATCH_STATS_TTL)
    return items[:total]


def _to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _ts_seconds(value):
    """
    Normalize a timestamp to seconds. FACEIT per-match stats give some
    timestamps in milliseconds (13 digits), which would overflow datetime.
    """
    ts = _to_int(value)
    if ts is None:
        return None
    if ts > 1_000_000_000_000:  # 13+ digits -> milliseconds
        ts //= 1000
    return ts


def build_elo_history(player_id, current_elo, limit=30, items=None):
    """
    Reconstruct the ELO curve by walking backwards from the current ELO.
    Each match moves the ELO by ~ELO_PER_MATCH (approximate).
    Returns a chronological list: [{date, elo, result}].
    """
    if current_elo is None:
        return []

    if items is None:
        items = get_match_stats(player_id, limit=limit)

    # Extract (date, result) for each match.
    matches = []
    for item in items:
        s = item.get("stats", {})
        date = _ts_seconds(s.get("Match Finished At") or s.get("Updated At") or s.get("Created At"))
        result = _to_int(s.get("Result"))  # 1 = win, 0 = loss
        if date is None or result is None:
            continue
        matches.append({"date": date, "result": result})

    if not matches:
        return []

    # The API returns newest-first; reorder chronologically.
    matches.sort(key=lambda m: m["date"])

    # Walk backwards from the current ELO to find the ELO before each match.
    deltas = [ELO_PER_MATCH if m["result"] == 1 else -ELO_PER_MATCH for m in matches]
    elo_before_first = current_elo - sum(deltas)

    history = []
    running = elo_before_first
    for m, delta in zip(matches, deltas):
        running += delta
        history.append({"date": m["date"], "elo": running, "result": m["result"]})

    return history


# How deep into each region's ladder the world map looks. 1,000 is the
# Challenger cutoff FACEIT itself uses, so "in the map" and "is a Challenger"
# mean the same thing. 10 pages per region, 50 requests per rebuild.
MAP_DEPTH = 1000

# A country needs this many ranked players before its average ELO is shown as
# a real number. Below it the average is one or two players wide and swings
# hundreds of points, which would paint a random country as the world's best.
MIN_FOR_AVG = 5


def get_country_stats():
    """Per-country breakdown of the Challenger pool, for the world map.

    FACEIT publishes no "players per country" endpoint, so this walks the top
    MAP_DEPTH of every region and tallies the `country` each row carries. One
    pass yields both map metrics: how many elite players a country has, and how
    strong they are on average.

    Cached for 6h — the top of the ladder moves slowly and a rebuild costs 50
    requests, which is far too much to spend per visitor.
    """
    hit = cache.get("countrymap")
    if hit is not None:
        return hit

    def page(args):
        region, offset = args
        try:
            items = get_leaderboard(region, offset=offset, limit=LEADERBOARD_PAGE)["items"]
        except FaceitError:
            # One dead page shouldn't sink the whole map; the countries in it
            # simply come up a little short this round.
            return []
        return [(region, p) for p in items]

    jobs = [
        (region, offset)
        for region in REGIONS
        for offset in range(0, MAP_DEPTH, LEADERBOARD_PAGE)
    ]
    with ThreadPoolExecutor(max_workers=10) as pool:
        pages = list(pool.map(page, jobs))

    tally = {}
    for items in pages:
        for region, p in items:
            code = (p.get("country") or "").strip().lower()
            elo = p.get("elo")
            # Rows without a country or an ELO can't be placed or scored.
            if len(code) != 2 or not elo:
                continue
            c = tally.setdefault(code, {"count": 0, "elo_sum": 0, "top": None, "regions": {}})
            c["count"] += 1
            c["elo_sum"] += elo
            # Players emigrate, so a country shows up in more than one region's
            # ladder. Remember where each was seen and keep the busiest as the
            # one the map links to.
            c["regions"][region] = c["regions"].get(region, 0) + 1
            if not c["top"] or elo > c["top"]["elo"]:
                c["top"] = {
                    "nickname": p.get("nickname"),
                    "player_id": p.get("player_id"),
                    "elo": elo,
                }

    countries = [
        {
            "country": code,
            "count": c["count"],
            "avg_elo": round(c["elo_sum"] / c["count"]),
            # Kept separate from avg_elo so the map can grey out a thin sample
            # instead of colouring it like a verified result.
            "thin": c["count"] < MIN_FOR_AVG,
            "region": max(c["regions"], key=c["regions"].get),
            "top": c["top"],
        }
        for code, c in tally.items()
    ]
    countries.sort(key=lambda c: -c["count"])

    challengers = {}
    for items in pages:
        for region, p in items:
            if p.get("player_id"):
                challengers[p["player_id"]] = {
                    "nickname": p.get("nickname"), "elo": p.get("elo"),
                    "region": region, "position": p.get("position"),
                }
    cache.set("challengers", challengers, 24 * 60 * 60)

    result = {
        "countries": countries,
        "depth": MAP_DEPTH,
        "total": sum(c["count"] for c in countries),
        "min_for_avg": MIN_FOR_AVG,
    }
    cache.set("countrymap", result, 6 * 60 * 60)
    return result


# How many ranked players a region could conceivably hold. The binary search
# below never probes past this, and a result that lands ON it is treated as
# "the API capped us", not as a real population.
POPULATION_CEILING = 4_000_000
POPULATION_TTL = 24 * 60 * 60
POPULATION_LOCK_TTL = 5 * 60


def get_region_population(region, compute=False):
    """How many players are ranked in a region, or None if we don't know.

    FACEIT publishes no total — `get_leaderboard` says so a few lines up — so
    the only way to learn it is to find the last offset that still returns a
    player. That's a doubling probe followed by a bisection: measured at 41
    requests for a pool the size of Europe's, for a number that changes by
    fractions of a percent per day. (Roughly 20 to overshoot a million, then
    21 to close the gap — it is NOT ~22 total, which is what this comment
    claimed before anyone counted.)

    `compute=False` (the default, and what the profile uses) reads the cache
    and nothing else. A profile request must never pay for forty round-trips,
    and a missing percentile is a missing line, not a broken page.

    Exactly one caller at a time may compute, guarded by a short-lived lock:
    without it, five people hitting a cold cache would fire a hundred requests
    at the same endpoint.
    """
    region = (region or "").upper()
    if region not in REGIONS:
        return None

    key = f"faceit:pop:{region}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    if not compute:
        return None

    lock = f"{key}:lock"
    if not cache.add(lock, "1", POPULATION_LOCK_TTL):
        return None  # someone else is already doing it

    try:
        def occupied(offset):
            """Is there a player at this offset?"""
            try:
                page = get_leaderboard(region, offset=offset, limit=1)
            except FaceitError:
                return False
            return bool(page.get("items"))

        if not occupied(0):
            return None

        # Grow until we overshoot, then bisect. Doubling first means an empty
        # region costs two requests instead of twenty-two.
        lo, hi = 0, 1
        while hi < POPULATION_CEILING and occupied(hi):
            lo, hi = hi, hi * 2
        if hi >= POPULATION_CEILING:
            # Either a region with four million ranked players or, far more
            # likely, an offset cap. Refuse to guess.
            return None

        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if occupied(mid):
                lo = mid
            else:
                hi = mid

        total = lo + 1  # offsets are zero-based
        cache.set(key, total, POPULATION_TTL)
        return total
    finally:
        cache.delete(lock)


def build_percentile(position, population):
    """"Better than 93.4% of EU" — the sentence a bare rank cannot say.

    #52,240 means nothing without a denominator; the same number is elite in
    one region and mid-table in another. Returns None rather than a figure
    whenever either half is missing or nonsensical, because a percentile is
    exactly the kind of number people quote and it has to be right.
    """
    try:
        pos = int(position)
        pop = int(population)
    except (TypeError, ValueError):
        return None
    if pos < 1 or pop < 1 or pos > pop:
        return None
    # Players BELOW you, over the whole pool. Rank 1 of 100 is better than 99%,
    # not 100% — nobody is better than everyone including themselves.
    better_than = (pop - pos) / pop * 100
    return {
        "position": pos,
        "population": pop,
        "better_than": round(better_than, 2),
        "top_percent": round(100 - better_than, 2),
    }


def get_player_ranking(player_id, region, country=None):
    """Player's position on a region's ladder, or on their country's slice of
    it when `country` is given. Returns the position or None."""
    if not region:
        return None
    params = {"country": country} if country else None
    try:
        data = _get(
            f"/rankings/games/{GAME}/regions/{region}/players/{player_id}",
            params=params,
        )
    except FaceitError:
        return None
    return data.get("position")


def segment_totals(stats):
    """Match and win totals rebuilt from the per-map segments.

    Needed because the CS2 `lifetime.Matches` figure is not a count of CS2
    matches. Measured against FACEIT's own segment breakdown on three accounts:

        s1mplecsgod   lifetime 5719   segments 1263   CS:GO lifetime 4477
        donk666       lifetime 7250   segments 2541   CS:GO lifetime 4747
        dziugss       lifetime 6296   segments 3151   CS:GO lifetime 3200

    The gap is the player's CS:GO career each time, to within a few dozen
    matches. The control is the CS:GO endpoint itself, where lifetime and
    segments agree (4477/4472, 4747/4747, 3200/3224) — so segments are sound
    and the CS2 lifetime counter is the outlier. Reading it literally told a
    player with 1,263 CS2 matches that they had 5,719.

    Summing segments is also what faceitanalyser does: their figure for
    s1mplecsgod is 1259, which is this sum restricted to 5v5, exactly.

    Every mode is counted here, not just 5v5 — 1v1 and Wingman are still
    matches the player played in CS2. Returns None when there are no segments,
    so the caller can fall back rather than publish a zero.
    """
    matches = wins = 0
    has_wins = False
    for seg in (stats or {}).get("segments") or []:
        if seg.get("type") != "Map":
            continue
        s = seg.get("stats") or {}
        n = _to_int(s.get("Matches")) or 0
        if n <= 0:
            continue
        matches += n
        w = _to_int(s.get("Wins"))
        if w is not None:
            has_wins = True
            wins += w

    if matches <= 0:
        return None

    # `Wins` is not guaranteed on a segment. Treating a missing key as zero
    # would hand every player a 0% win rate — a silent, total corruption of the
    # headline number — so the win fields are simply absent unless at least one
    # segment actually reported them, and the caller falls back to lifetime.
    out = {"matches": matches}
    if has_wins:
        out["wins"] = wins
        out["losses"] = matches - wins
        out["win_rate"] = round(100.0 * wins / matches, 1)
    return out


def extract_map_stats(stats):
    """
    Pull per-map win rates out of the 'segments' block of player stats.
    Returns a list sorted by matches played (desc).

    FACEIT emits one segment per (map x mode), so a map played in both 5v5 and
    Wingman arrives twice and used to render as two rows for the same map —
    confirmed on real accounts (dziugss has Inferno, Nuke and Vertigo in both;
    an old CS:GO account has eight maps split across 5v5 and 5v5ECS). Rows are
    merged per map here: matches add up, and the rates are averaged weighted by
    matches rather than naively, so a 3-match Wingman cameo cannot move a
    900-match Mirage win rate.
    """
    merged = {}
    for seg in stats.get("segments", []):
        if seg.get("type") != "Map":
            continue
        s = seg.get("stats", {})
        matches = _to_int(s.get("Matches")) or 0
        if matches == 0:
            continue
        label = seg.get("label", "")
        key = label.lower()
        row = merged.setdefault(key, {
            "map": label.replace("de_", "").title(),
            "matches": 0,
            "_w": {},
        })
        row["matches"] += matches
        for field, source in (
            ("win_rate", s.get("Win Rate %")),
            ("avg_kd", s.get("Average K/D Ratio")),
            # Only on segments FACEIT recorded after CS2's advanced stats
            # landed; the cards that show it fall back to hiding the figure.
            ("adr", s.get("ADR") or s.get("Average Damage per Round")),
            ("avg_hs", s.get("Average Headshots %")),
        ):
            value = _num(source)
            if value is None:
                continue
            acc = row["_w"].setdefault(field, [0.0, 0])
            acc[0] += value * matches
            acc[1] += matches

    maps = []
    for row in merged.values():
        weights = row.pop("_w")
        for field, (total, n) in weights.items():
            row[field] = round(total / n, 2) if n else None
        for field in ("win_rate", "avg_kd", "adr", "avg_hs"):
            row.setdefault(field, None)
        maps.append(row)

    maps.sort(key=lambda m: m["matches"], reverse=True)
    return maps


# A retired game's record cannot change, so this is cached for a day rather
# than the minutes a live profile gets.
CSGO_STATS_TTL = 24 * 60 * 60

# CS:GO ended before FACEIT's advanced stats landed, so there is no ADR, no
# entry or clutch counts, no utility — the ten basics below are the whole of
# it. Laid out explicitly to fix the reading order; anything FACEIT returns
# that is not listed still reaches the UI through `extra`.
CSGO_LIFETIME = [
    ("Matches", "Matches", ""),
    ("Wins", "Wins", ""),
    ("Win Rate %", "Win Rate", "%"),
    ("Average K/D Ratio", "Avg K/D", ""),
    ("Average Headshots %", "Avg Headshots", "%"),
    ("Longest Win Streak", "Longest Win Streak", ""),
    ("Current Win Streak", "Current Win Streak", ""),
]

# Deliberately NOT shown, and not left to fall through into `extra` either.
#
# Despite the names, "K/D Ratio" and "Total Headshots %" are not a lifetime
# ratio and not a percentage — they are running SUMS of the per-match figures,
# the accumulators FACEIT divides by match count to produce the two "Average"
# fields above. Measured on a real account: 6150.19 / 4747 matches = 1.2956,
# which is exactly the reported Average K/D of 1.30, and 280519 / 4747 = 59.09
# against a reported Average Headshots of 59%. Rendered literally they read as
# "Lifetime K/D 6150.19" and "Total Headshots 280,519%".
#
# A true lifetime K/D would be total kills over total deaths, and CS:GO's
# lifetime block carries neither, so there is nothing to compute here.
_CSGO_ACCUMULATORS = {"K/D Ratio", "Total Headshots %"}

_CSGO_KNOWN = (
    {k for k, _, _ in CSGO_LIFETIME} | _CSGO_ACCUMULATORS | {"Recent Results"}
)


def build_csgo_stats(player_id):
    """The player's frozen CS:GO record, or None if they never played it.

    FACEIT kept CS:GO as its own game rather than merging the history into
    CS2, so this is a second career sitting behind a second game id — often
    the larger of the two on an older account.
    """
    if not player_id:
        return None

    key = f"csgo:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit or None

    try:
        raw = _get(f"/players/{player_id}/stats/{LEGACY_GAME}")
    except FaceitError:
        cache.set(key, {}, 10 * 60)
        return None

    lifetime = raw.get("lifetime") or {}
    if not lifetime:
        cache.set(key, {}, CSGO_STATS_TTL)
        return None

    cards = [
        {"key": k, "label": label, "value": lifetime[k], "unit": unit}
        for k, label, unit in CSGO_LIFETIME
        if lifetime.get(k) not in (None, "")
    ]

    # "Recent Results" is a list of "1"/"0" oldest-first. Reversed here so the
    # strip reads the way every other form strip on the site does: latest left.
    form = [
        _to_int(v) == 1
        for v in reversed(lifetime.get("Recent Results") or [])
        if v is not None
    ]

    out = {
        "available": True,
        "cards": cards,
        "form": form,
        "maps": extract_map_stats(raw),
        "extra": {
            k: v for k, v in lifetime.items()
            if k not in _CSGO_KNOWN and isinstance(v, (str, int, float))
        },
    }
    cache.set(key, out, CSGO_STATS_TTL)
    return out


def get_player_bans(player_id):
    """Return a list of active bans/cooldowns for the player (may be empty)."""
    try:
        data = _get(f"/players/{player_id}/bans")
    except FaceitError:
        return []
    bans = []
    for b in data.get("items", []):
        bans.append({
            "reason": b.get("reason"),
            "type": b.get("type"),
            "starts_at": b.get("starts_at"),
            "ends_at": b.get("ends_at"),
        })
    return bans


def build_recent_averages(items, n=30, map_filter=None):
    """
    Average performance over the last `n` matches (FACEIT profile style):
    K/D, K/R, ADR, HS%, kills. Optionally filter by map (e.g. 'de_mirage').
    `items` are per-match stats already fetched.
    """
    if map_filter:
        items = [it for it in items if it.get("stats", {}).get("Map") == map_filter]
    items = items[:n]

    def mean(key_name, ndigits=2):
        vals = []
        for it in items:
            try:
                vals.append(float(it.get("stats", {}).get(key_name)))
            except (TypeError, ValueError):
                pass
        return round(sum(vals) / len(vals), ndigits) if vals else None

    return {
        "matches": len(items),
        "kd": mean("K/D Ratio"),
        "kr": mean("K/R Ratio"),
        "adr": mean("ADR", 0) or mean("Average Damage per Round", 0),
        "hs": mean("Headshots %", 0),
        "kills": mean("Kills", 1),
        "deaths": mean("Deaths", 1),
        "assists": mean("Assists", 1),
        # Win rate over the same window, so the overview can offer "all time"
        # and "last 30" as one switch instead of mixing the two on screen.
        # `Result` is FACEIT's own 1/0 per match; counted only where present,
        # so a run of older matches without it yields None rather than 0%.
        "win_rate": _recent_win_rate(items),
    }


def _recent_win_rate(items):
    seen = [
        _to_int((it.get("stats") or {}).get("Result"))
        for it in items
    ]
    seen = [r for r in seen if r is not None]
    if not seen:
        return None
    return round(sum(1 for r in seen if r == 1) / len(seen) * 100)


def build_recent_roles(items, n=30):
    """Entry, clutch and utility over the last `n` matches.

    Why this exists next to FACEIT's lifetime figures rather than instead of
    them: lifetime hides the only thing worth knowing. FACEIT publishes
    ``Entry Rate`` and ``1v1 Win Rate`` over a player's whole career, so
    somebody who entried for two years and now plays support reads as an entry
    fragger forever. The career number answers "what have they been"; this one
    answers "what are they now", and the gap between the two is the story.

    Nothing is modelled here. Every figure is a sum of counts FACEIT reports
    per match — ``Entry Count``, ``Entry Wins``, ``1v1Count``, ``1v1Wins`` and
    so on — divided by another such sum. Contrast the match rating, which is a
    fitted regression and labelled an estimate wherever it appears.

    Rates are None rather than 0 when the denominator is zero: a player who
    took no entry duels has no entry win rate, and printing 0% would read as
    "lost them all".
    """
    items = (items or [])[:n]
    if not items:
        return None

    def total(key):
        out = 0
        seen = False
        for it in items:
            v = _to_int((it.get("stats") or {}).get(key))
            if v is not None:
                out += v
                seen = True
        return out if seen else None

    def pct(won, count):
        if not count:
            return None
        return round((won or 0) / count * 100)

    rounds = total("Rounds")
    entries, entry_wins = total("Entry Count"), total("Entry Wins")
    v1c, v1w = total("1v1Count"), total("1v1Wins")
    v2c, v2w = total("1v2Count"), total("1v2Wins")
    flashes, flash_ok = total("Flash Count"), total("Flash Successes")
    util_c, util_ok = total("Utility Count"), total("Utility Successes")

    clutch_c = (v1c or 0) + (v2c or 0)
    clutch_w = (v1w or 0) + (v2w or 0)

    return {
        "matches": len(items),
        "rounds": rounds,
        # Entry: how often they take the opening duel, and how it goes.
        "entries": entries,
        "entry_wins": entry_wins,
        "entry_success": pct(entry_wins, entries),
        # `entries` None means the field is absent from these matches, not that
        # the player took no duels. Dividing that by rounds gave a confident
        # 0%, which is a different and false claim — seen on a live profile
        # where every other figure here came back None and this one said zero.
        "entry_rate": pct(entries, rounds) if (rounds and entries is not None) else None,
        "first_kills": total("First Kills"),
        # Clutch, split because 1v1 and 1v2 are different asks.
        "clutch_kills": total("Clutch Kills"),
        "v1_count": v1c, "v1_wins": v1w, "v1_rate": pct(v1w, v1c),
        "v2_count": v2c, "v2_wins": v2w, "v2_rate": pct(v2w, v2c),
        "clutch_rate": pct(clutch_w, clutch_c) if clutch_c else None,
        # Support work.
        "flashes": flashes,
        "flash_success": pct(flash_ok, flashes),
        "enemies_flashed": total("Enemies Flashed"),
        "util_damage": total("Utility Damage"),
        "util_success": pct(util_ok, util_c),
    }


def _find_self(match, player_id, fallback_nickname=None):
    """The searched player's own roster entry in a match, and which side.

    Matched on player id, not nickname. Every roster records the name the
    player was using WHEN THAT MATCH WAS PLAYED, so matching by the name they
    use today silently drops every match from before a rename — which is
    exactly the history this function exists to reconstruct.

    Falls back to the nickname only when a roster carries no id at all.
    """
    for side, team in (match.get("teams") or {}).items():
        for p in team.get("players") or []:
            pid = p.get("player_id") or p.get("user_id")
            if pid and player_id and pid == player_id:
                return p, side
            if not pid and fallback_nickname and p.get("nickname") == fallback_nickname:
                return p, side
    return None, None


def build_nickname_history(history, player_id, current_nickname=None):
    """Every name this account has played under, from the matches themselves.

    The `NicknameHistory` table only knows what FaceitLens itself has seen
    since the player was first searched here, so for most accounts it holds a
    single row and no history at all. The match rosters know better: each one
    records the name in use at the time, so 250 matches is 250 dated samples of
    what this account was called.

    No ELO column. FACEIT publishes no historical ELO, and the curve on this
    page is a flat ±25 reconstruction — fine as a trend, useless as "they were
    3,204 under this name". A number that precise and that wrong is worse than
    an absent column.
    """
    history = history or []
    if not history or not player_id:
        return None

    groups = {}
    for m in history:
        me, _ = _find_self(m, player_id, current_nickname)
        if not me:
            continue
        nick = (me.get("nickname") or "").strip()
        if not nick:
            continue
        when = m.get("finished_at") or m.get("started_at")
        if not when:
            continue
        mid = m.get("match_id")
        g = groups.setdefault(nick, {"matches": 0, "first": None, "last": None})
        g["matches"] += 1
        if g["first"] is None or when < g["first"]["date"]:
            g["first"] = {"match_id": mid, "date": when}
        if g["last"] is None or when > g["last"]["date"]:
            g["last"] = {"match_id": mid, "date": when}

    if not groups:
        return None

    rows = [
        {
            "nickname": nick,
            "matches": g["matches"],
            "is_current": nick == current_nickname,
            "first_match": g["first"],
            "last_match": g["last"],
            "date_from": g["first"]["date"] if g["first"] else None,
            "date_to": g["last"]["date"] if g["last"] else None,
        }
        for nick, g in groups.items()
    ]
    # Most recently used first, so the current name leads and renames read
    # backwards in time the way the rest of the profile does.
    rows.sort(key=lambda r: r["date_to"] or 0, reverse=True)

    # One name over the whole window is not a history, it is a fact already on
    # the page. Returning None lets the UI say "no changes recorded" instead of
    # printing a one-row table that looks like a bug.
    return rows if len(rows) > 1 else None


def build_full_matches(history, stat_items, limit=250):
    """One flat row per match, over the whole 250 we already hold.

    `recent_matches` stays what it is — ten rows, expandable, with teams and
    scoreboards. This is the other thing a match list is for: scanning a long
    run to see where the good and bad stretches were, and filtering it.

    Deliberately without an ELO column. FACEIT does not publish per-match ELO
    in the Data API; the chart on this page reconstructs it by assuming a flat
    ±25 per match. That assumption is fine for a trend line, where the errors
    cancel, and useless per row, where every win would print "+25" and look
    like a measurement. A column that is always the same number is not data.
    """
    from . import performance as _perf

    history = history or []
    stat_items = stat_items or []
    if not stat_items:
        return None

    meta = {}
    for m in history:
        mid = m.get("match_id")
        if mid:
            meta[mid] = m

    rows = []
    for it in stat_items[:limit]:
        s = it.get("stats") or {}
        mid = s.get("Match Id") or s.get("Match ID") or it.get("match_id")
        h = meta.get(mid) or {}
        perf = _perf.match_performance(s) or {}
        kills = _to_int(s.get("Kills"))
        deaths = _to_int(s.get("Deaths"))
        # Published where FACEIT sends it, derived where it doesn't. A ratio of
        # two numbers sitting right there in the same row should never render
        # as a dash. Deaths of 0 stays None rather than becoming infinity.
        kd = _num(s.get("K/D Ratio"))
        if kd is None and kills is not None and deaths:
            kd = round(kills / deaths, 2)
        rows.append({
            "match_id": mid,
            "finished_at": _match_finished_seconds(s) or h.get("finished_at"),
            "map": s.get("Map"),
            "competition": (h.get("competition_name") or "").strip() or None,
            "competition_type": (h.get("competition_type") or "").lower() or None,
            "won": _to_int(s.get("Result")) == 1,
            "score": s.get("Final Score") or s.get("Score"),
            "kills": kills,
            "deaths": deaths,
            "assists": _to_int(s.get("Assists")),
            "kd": kd,
            "hs": _num(s.get("Headshots %")),
            "adr": perf.get("adr"),
            "rating": perf.get("rating"),
            # +/- for one match, which people read before anything else.
            "diff": (kills - deaths) if (kills is not None and deaths is not None) else None,
        })

    rows.sort(key=lambda r: r.get("finished_at") or 0, reverse=True)
    return rows or None


def build_competition_stats(history, stat_items, min_matches=3):
    """Per-hub / per-competition breakdown, joined on match id.

    A single career K/D hides the thing people most want to know: whether the
    number comes from a 10-man pug hub or from ranked matchmaking. Those are
    different games with different opponents, and averaging them together
    produces a figure that describes neither.

    Rating is `aggregate_performance`, the same round-weighted estimate the
    rest of the profile uses, so a hub row and the overview can be compared
    directly instead of being two different scales that happen to look alike.

    Groups under `min_matches` are dropped rather than shown: a hub with one
    match reports a 0% or 100% win rate, which is noise wearing a statistic's
    clothes.
    """
    from . import performance as _perf

    history = history or []
    stat_items = stat_items or []
    if not history or not stat_items:
        return None

    # match_id -> which competition it belonged to
    meta = {}
    for m in history:
        mid = m.get("match_id")
        if not mid:
            continue
        name = (m.get("competition_name") or "").strip()
        if not name:
            continue
        meta[mid] = {
            "name": name,
            "kind": (m.get("competition_type") or "").lower() or None,
            "competition_id": m.get("competition_id"),
        }

    groups = {}
    for it in stat_items:
        s = it.get("stats") or {}
        mid = s.get("Match Id") or s.get("Match ID") or it.get("match_id")
        info = meta.get(mid)
        if not info:
            continue  # outside the history window, or a match with no competition
        g = groups.setdefault(
            info["name"],
            {"info": info, "items": [], "w": 0, "l": 0, "k": 0, "d": 0, "a": 0,
             "rounds": 0.0, "hs": 0},
        )
        g["items"].append(it)

        won = _to_int(s.get("Result")) == 1
        g["w" if won else "l"] += 1
        g["k"] += _to_int(s.get("Kills")) or 0
        g["d"] += _to_int(s.get("Deaths")) or 0
        g["a"] += _to_int(s.get("Assists")) or 0
        g["hs"] += _to_int(s.get("Headshots")) or 0

        # Rounds, for the per-round figures. Same fallback as everywhere else:
        # prefer the published field, reconstruct from K/R only if it's absent.
        r = _num(s.get("Rounds"))
        if not r or r <= 0:
            kpr = _num(s.get("K/R Ratio"))
            k = _to_int(s.get("Kills")) or 0
            r = (k / kpr) if kpr else 0
        g["rounds"] += r or 0

    rows = []
    for name, g in groups.items():
        n = g["w"] + g["l"]
        if n < min_matches:
            continue
        rounds = g["rounds"] or 0
        perf = _perf.aggregate_performance(g["items"]) or {}
        rows.append({
            "name": name,
            "kind": g["info"]["kind"],
            "competition_id": g["info"]["competition_id"],
            "matches": n,
            "wins": g["w"],
            "losses": g["l"],
            "win_rate": round(100.0 * g["w"] / n, 1),
            "kills": g["k"],
            "deaths": g["d"],
            "assists": g["a"],
            # The +/- people actually quote — total kills over total deaths,
            # not an average of per-match differences.
            "diff": g["k"] - g["d"],
            "kd": round(g["k"] / g["d"], 2) if g["d"] else None,
            "kpr": round(g["k"] / rounds, 2) if rounds else None,
            "hs_pct": round(100.0 * g["hs"] / g["k"], 1) if g["k"] else None,
            "adr": perf.get("adr"),
            "rating": perf.get("rating"),
        })

    rows.sort(key=lambda r: r["matches"], reverse=True)
    return rows or None


HIGHLIGHT_METRICS = {
    # key           label            stat field            higher is better
    "kills":     ("Most kills",     "Kills",               True),
    "kd":        ("Best K/D",       "K/D Ratio",           True),
    "adr":       ("Best ADR",       "ADR",                 True),
    "hs":        ("Best HS%",       "Headshots %",         True),
    "worst_kd":  ("Worst K/D",      "K/D Ratio",           False),
}


def build_highlights(items, n=5):
    """Best and worst matches by each metric, over everything we already hold.

    This costs nothing new. `get_player_profile` already pulls up to 250
    matches with full per-match stats and then uses only the first 50; the
    other 200 sit in memory unread. Career bests are exactly the question a
    long tail answers well and a 30-match average answers badly.

    Every row carries enough to be clickable and checkable — match id, map,
    score, date — because a "95 kills" with nothing behind it is a claim, not
    a statistic.
    """
    items = items or []
    if not items:
        return None

    def row(it):
        s = it.get("stats") or {}
        return {
            "match_id": s.get("Match Id") or s.get("Match ID") or it.get("match_id"),
            "map": s.get("Map"),
            "score": s.get("Final Score") or s.get("Score"),
            "kills": _to_int(s.get("Kills")),
            "deaths": _to_int(s.get("Deaths")),
            "assists": _to_int(s.get("Assists")),
            "kd": _num(s.get("K/D Ratio")),
            "adr": _num(s.get("ADR") or s.get("Average Damage per Round")),
            "hs": _num(s.get("Headshots %")),
            "won": _to_int(s.get("Result")) == 1,
            "finished_at": _match_finished_seconds(s),
        }

    out = {}
    for key, (label, field, higher) in HIGHLIGHT_METRICS.items():
        scored = []
        for it in items:
            v = _num((it.get("stats") or {}).get(field))
            if v is None:
                continue
            scored.append((v, it))
        if not scored:
            continue
        scored.sort(key=lambda p: p[0], reverse=higher)
        out[key] = {
            "label": label,
            "rows": [dict(row(it), value=v) for v, it in scored[:n]],
        }

    return out or None


def _match_finished_seconds(s):
    """`Match Finished At` in seconds. FACEIT sends it in milliseconds."""
    v = _num(s.get("Match Finished At"))
    if not v:
        return None
    # Anything past the year 2100 in seconds is really milliseconds.
    return int(v / 1000) if v > 4102444800 else int(v)


def get_match_demo_url(match_id):
    """Return the first demo download URL for a FACEIT match, or None."""
    try:
        meta = _get(f"/matches/{match_id}")
    except FaceitError:
        return None
    urls = meta.get("demo_url")
    if isinstance(urls, list):
        return urls[0] if urls else None
    return urls or None


def get_match_detail(match_id):
    """
    Simplified scoreboard for a single match (per-player in-match stats).
    Cached 6h since a finished match never changes.
    """
    # Versioned: entries cached before avatars were added have no `avatar` key,
    # and a 6h TTL would have served scoreboards without pictures for the rest
    # of the day.
    cache_key = f"match:v2:{match_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    detail = {"match_id": match_id, "map": None, "score": None, "teams": []}

    try:
        meta = _get(f"/matches/{match_id}")
    except FaceitError:
        meta = {}
    results = meta.get("results", {})
    score = results.get("score", {})
    if score:
        detail["score"] = " - ".join(str(v) for v in score.values())

    # Match context, all of it already in the meta response the score came
    # from. Duration is derived rather than reported: FACEIT gives the two
    # timestamps and nothing else.
    started = _ts_seconds(meta.get("started_at"))
    finished = _ts_seconds(meta.get("finished_at"))
    detail.update({
        "competition": meta.get("competition_name"),
        "competition_type": meta.get("competition_type"),
        "region": meta.get("region"),
        "game_mode": meta.get("game_mode"),
        "best_of": meta.get("best_of"),
        "status": meta.get("status"),
        "started_at": started,
        "finished_at": finished,
        "duration": (finished - started) if (started and finished) else None,
        "faceit_url": (meta.get("faceit_url") or "").replace("{lang}", "en") or None,
        # Present on some matches, absent on most — the UI shows a dash rather
        # than hiding the field, so the row keeps its shape.
        "server": meta.get("server") or None,
    })

    try:
        stats = _get(f"/matches/{match_id}/stats")
    except FaceitError:
        return detail

    rounds = stats.get("rounds", [])
    if not rounds:
        return detail

    # The stats endpoint carries no avatars, but /matches/<id> — already
    # fetched above for the score — ships a roster that does, so the pictures
    # cost no extra request. Keyed on player_id, with the nickname as a second
    # key for the odd row where the two endpoints disagree on the id.
    avatars = {}
    for faction in (meta.get("teams") or {}).values():
        for member in (faction or {}).get("roster") or []:
            avatar = member.get("avatar") or None
            if not avatar:
                continue
            if member.get("player_id"):
                avatars[member["player_id"]] = avatar
            if member.get("nickname"):
                avatars[member["nickname"].lower()] = avatar

    rnd = rounds[0]
    rstats = rnd.get("round_stats", {})
    detail["map"] = rstats.get("Map")
    detail["score"] = rstats.get("Score") or detail["score"]

    # Rounds played in this map (for the estimated rating). Prefer the explicit
    # field; otherwise derive it from the score, e.g. "13 - 7" -> 20.
    from . import performance as _perf
    map_rounds = _to_int(rstats.get("Rounds"))
    if not map_rounds:
        _parts = [
            _to_int(x)
            for x in str(rstats.get("Score") or detail["score"] or "")
            .replace("-", " ").replace("/", " ").replace(":", " ").split()
        ]
        _parts = [x for x in _parts if x is not None]
        map_rounds = sum(_parts[:2]) if len(_parts) >= 2 else None

    for team in rnd.get("teams", []):
        tstats = team.get("team_stats", {})
        players = []
        for p in team.get("players", []):
            ps = p.get("player_stats", {})
            perf = _perf.match_performance(ps, rounds=map_rounds)
            extras = _match_extras(ps, map_rounds)
            pid = p.get("player_id")
            players.append({
                "player_id": pid,
                "nickname": p.get("nickname"),
                "avatar": avatars.get(pid)
                or avatars.get((p.get("nickname") or "").lower()),
                "kills": ps.get("Kills"),
                "deaths": ps.get("Deaths"),
                "assists": ps.get("Assists"),
                "kd": ps.get("K/D Ratio"),
                "kr": ps.get("K/R Ratio"),
                "hs": ps.get("Headshots %"),
                "mvps": _to_int(ps.get("MVPs")),
                "adr": ps.get("ADR") or ps.get("Average Damage per Round"),
                "rating": perf["rating"] if perf else None,
                "firepower": perf["firepower"] if perf else None,
                "kast": perf["kast"] if perf else None,
                # Multikills and total damage cost nothing: they are already in
                # the stats block this loop is reading. FACEIT's own scoreboard
                # shows them, and "who got the 4k" is the first question anyone
                # asks about a round.
                "k2": _to_int(ps.get("Double Kills")),
                "k3": _to_int(ps.get("Triple Kills")),
                "k4": _to_int(ps.get("Quadro Kills")),
                "k5": _to_int(ps.get("Penta Kills")),
                "damage": _match_damage(ps, map_rounds),
                # Entry, clutch, utility, flash and weapon flavour — all of it
                # already in `ps`, none of it costing a request.
                **extras,
                "role": _match_role(extras, ps.get("Kills"), map_rounds),
            })
        players.sort(key=lambda x: float(x["kd"] or 0), reverse=True)
        detail["teams"].append({
            "name": tstats.get("Team"),
            "score": _to_int(tstats.get("Final Score")),
            "win": tstats.get("Team Win") == "1",
            # Halves are what turn a 13-11 into a story — a team that went 3-9
            # down and won didn't play the same match as one that cruised.
            "half1": _to_int(tstats.get("First Half Score")),
            "half2": _to_int(tstats.get("Second Half Score")),
            "overtime": _to_int(tstats.get("Overtime score")) or None,
            "players": players,
        })

    cache.set(cache_key, detail, 6 * 60 * 60)
    return detail


def _extract_match_id(raw):
    """Pull a FACEIT match id out of a room URL or accept a bare id.
    Handles .../room/1-<uuid>, .../room/<uuid>, or the id pasted directly."""
    import re
    s = (raw or "").strip()
    # room links: /room/<id> (optionally with query/hash after)
    m = re.search(r"/room/([0-9A-Za-z-]+)", s)
    if m:
        return m.group(1)
    # a bare "1-<uuid>" style id
    m = re.search(r"\b(1-[0-9a-fA-F-]{30,})\b", s)
    if m:
        return m.group(1)
    # last resort: a lone token that looks like an id
    if re.fullmatch(r"[0-9A-Za-z-]{6,}", s):
        return s
    return None


def _player_elo_level(player_id):
    """Current CS2 ELO + skill level for one player (cached 5 min).

    Also returns the player's SteamID64, which rides along in the same
    response: FACEIT stores it as `games.cs2.game_player_id`. Nothing extra is
    fetched for it, and it is what lets a match room be looked up against
    Steam-keyed sources in one batch instead of ten round-trips.
    """
    # Versioned: entries cached before steam_id was added lack the key, and a
    # room scouted inside the 5-minute window would silently miss half its
    # roster. Same reason get_match_detail carries a v2 key.
    ck = f"pel:v2:{player_id}"
    hit = cache.get(ck)
    if hit is not None:
        return hit
    try:
        p = _get(f"/players/{player_id}")
    except FaceitError:
        return {"elo": None, "level": None, "country": None, "avatar": None,
                "steam_id": None}
    cs2 = (p.get("games", {}) or {}).get("cs2", {}) or {}
    out = {
        "elo": cs2.get("faceit_elo"),
        "level": cs2.get("skill_level"),
        "country": p.get("country"),
        "avatar": p.get("avatar") or None,
        "steam_id": cs2.get("game_player_id") or None,
    }
    cache.set(ck, out, 300)
    return out


def _player_recent(player_id, n=30):
    """
    How this player has actually been playing lately: averages over their last
    `n` matches, plus the last 10 results for a form strip.

    Separate from _player_elo_level because it costs a different request and is
    worth a different cache life — ELO moves every match, a 30-match average
    barely moves at all, so this is held four times as long.

    Never raises: a scout with nine players and one gap is still useful, and the
    room view is not the place to fail on one API hiccup.
    """
    ck = f"prec:{player_id}:{n}"
    hit = cache.get(ck)
    if hit is not None:
        return hit

    try:
        items = get_match_stats(player_id, limit=n)
    except FaceitError:
        return None
    if not items:
        return None

    avg = build_recent_averages(items, n=n)
    form = build_form_and_trend(items)

    results = []
    for it in items[:10]:
        s = it.get("stats", {}) or {}
        r = _to_int(s.get("Result"))
        results.append({
            "match_id": s.get("Match Id") or it.get("match_id"),
            "won": None if r is None else bool(r),
            "finished_at": _ts_seconds(
                s.get("Match Finished At") or s.get("Updated At") or s.get("Created At")
            ),
            "map": s.get("Map"),
        })

    wins = sum(1 for it in items if _to_int(it.get("stats", {}).get("Result")) == 1)
    out = {
        "matches": avg["matches"],
        "kd": avg["kd"],
        "kr": avg["kr"],
        "adr": avg["adr"],
        "hs": avg["hs"],
        "kills": avg["kills"],
        # Win rate over the same window the averages come from, so the card
        # never mixes a lifetime figure with a recent one.
        "win_rate": round(wins / len(items) * 100) if items else None,
        "form": form["form"],
        "kd_trend": form["kd_trend"],
        "results": results,
    }
    cache.set(ck, out, 20 * 60)
    return out


def _match_awards(t1, t2):
    """Superlatives for a finished room, computed from data already in hand.

    Two kinds of award here, and the difference is the point of this page.

    The first kind — most kills, most damage, best KAST — is what FACEIT's own
    scoreboard shows. Worth having, but it is a solved problem.

    The second kind is not: `overperformer` and `underperformer` compare each
    player's match against their own last-30 average. FACEIT cannot show this,
    because a match room only knows about the match. "Top fragger" tells you who
    is good; "played 0.6 K/D above their own average" tells you what actually
    happened tonight, which is a different and more interesting question.
    """
    people = []
    for team in (t1, t2):
        for p in team["players"]:
            m = p.get("match") or {}
            if not m:
                continue
            people.append({
                "player_id": p.get("player_id"),
                "nickname": p.get("nickname"),
                "avatar": p.get("avatar"),
                "level": p.get("level"),
                "country": p.get("country"),
                "team": team.get("name"),
                "win": team.get("win"),
                "match": m,
                "recent": p.get("recent") or {},
            })
    if not people:
        return None

    def _f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    def best(key, source="match"):
        ranked = [(p, _f((p[source] or {}).get(key))) for p in people]
        ranked = [(p, v) for p, v in ranked if v is not None]
        if not ranked:
            return None
        p, v = max(ranked, key=lambda x: x[1])
        return {"player": _award_player(p), "value": v}

    def swing(direction):
        """Biggest gap between this match and the player's own baseline.

        Measured in K/D because it is the stat every player already knows their
        own number for. Needs both halves; a player with no recent data is not
        a candidate rather than a zero.
        """
        ranked = []
        for p in people:
            now = _f((p["match"] or {}).get("kd"))
            base = _f((p["recent"] or {}).get("kd"))
            if now is None or not base:
                continue
            ranked.append((p, round(now - base, 2), base, now))
        if not ranked:
            return None
        pick = (max if direction > 0 else min)(ranked, key=lambda x: x[1])
        p, delta, base, now = pick
        # A swing inside the noise of a 30-match average is not a story.
        if abs(delta) < 0.25:
            return None
        return {"player": _award_player(p), "value": delta, "base": base, "now": now}

    mvp = best("rating")
    return {
        "mvp": mvp,
        "kills": best("kills"),
        "damage": best("damage"),
        "kast": best("kast"),
        "overperformer": swing(1),
        "underperformer": swing(-1),
    }


def _award_player(p):
    return {
        "player_id": p["player_id"],
        "nickname": p["nickname"],
        "avatar": p["avatar"],
        "level": p["level"],
        "country": p["country"],
        "team": p["team"],
        "win": p["win"],
        "match": p["match"],
    }


def get_match_room(raw):
    """
    Scout a FACEIT match room: both teams' rosters with current ELO/level and
    recent form, team averages and a simple ELO-based win probability. Works for
    upcoming, live or finished matches (anything /matches/<id> returns).
    """
    match_id = _extract_match_id(raw)
    if not match_id:
        raise FaceitError("Couldn't read a match id. Paste a faceit.com room link.")

    meta = _get(f"/matches/{match_id}")
    teams_in = meta.get("teams", {}) or {}

    # Every player id in the room, both factions.
    rosters = {
        faction: (teams_in.get(faction, {}) or {}).get("roster", []) or []
        for faction in ("faction1", "faction2")
    }
    ids = [r.get("player_id") for rs in rosters.values() for r in rs if r.get("player_id")]

    # Two lookups for each of ten players, fetched together.
    #
    # These used to run one after another inside the team loop: ten round-trips
    # to FACEIT, in series, before the page could show anything. Adding the
    # recent-form call would have made it twenty. Both are cached, so a warm
    # room costs nothing either way — this is about the cold one, which is the
    # only one anybody waits for.
    #
    # max_workers is capped at 10 rather than len(ids)*2 so a malformed room
    # with a huge roster can't open an unbounded number of sockets.
    # If this room belongs to a league, resolve it once before the fan-out.
    #
    # Sequential on purpose: the per-player placement calls need the league and
    # season, so there is nothing to parallelise until both are known. Both are
    # cached for twelve hours, so this is two requests on the first room of the
    # season and zero on every room after it.
    league_id = None
    season = None
    if str(meta.get("competition_type") or "").lower() == "matchmaking":
        league_id = _league_for_matchmaking(meta.get("competition_id"))
        season = _current_season(league_id) if league_id else None

    elo_by_id, recent_by_id, placement_by_id, internal_by_id = {}, {}, {}, {}
    nick_by_id = {r.get("player_id"): r.get("nickname") for rs in rosters.values() for r in rs if r.get("player_id")}
    if ids:
        with ThreadPoolExecutor(max_workers=min(16, len(ids) * 3)) as pool:
            elo_futs = {pid: pool.submit(_player_elo_level, pid) for pid in ids}
            rec_futs = {pid: pool.submit(_player_recent, pid) for pid in ids}
            int_futs = {pid: pool.submit(get_internal_profile, nick_by_id.get(pid)) for pid in ids if nick_by_id.get(pid)}
            for pid, fut in int_futs.items():
                try:
                    internal_by_id[pid] = fut.result() or {}
                except Exception:
                    internal_by_id[pid] = {}
            plc_futs = (
                {pid: pool.submit(_placement, league_id, season, pid) for pid in ids}
                if (league_id and season) else {}
            )
            for pid, fut in elo_futs.items():
                try:
                    elo_by_id[pid] = fut.result()
                except Exception:
                    elo_by_id[pid] = {}
            for pid, fut in rec_futs.items():
                try:
                    recent_by_id[pid] = fut.result()
                except Exception:
                    recent_by_id[pid] = None
            for pid, fut in plc_futs.items():
                try:
                    placement_by_id[pid] = fut.result()
                except Exception:
                    placement_by_id[pid] = None

    def build_team(faction):
        f = teams_in.get(faction, {}) or {}
        players = []
        for r in rosters[faction]:
            pid = r.get("player_id")
            info = elo_by_id.get(pid) or {}
            players.append({
                "player_id": pid,
                # Both rosters carry it, so prefer whichever source has it.
                "steam_id": info.get("steam_id") or r.get("game_player_id") or None,
                "nickname": r.get("nickname"),
                "elo": info.get("elo"),
                "level": info.get("level") or r.get("game_skill_level"),
                "country": info.get("country"),
                "avatar": info.get("avatar") or r.get("avatar") or None,
                "faceit_url": (r.get("faceit_url") or "").replace("{lang}", "en") or None,
                "recent": recent_by_id.get(pid),
                # ESEA division and standing, when this room is part of a
                # league. None for the plain matchmaking most rooms are.
                "placement": placement_by_id.get(pid),
            })
        players.sort(key=lambda x: (x["elo"] or 0), reverse=True)

        elos = [p["elo"] for p in players if p["elo"]]
        avg = round(sum(elos) / len(elos)) if elos else None

        # Team-level recent form, averaged over whoever actually has data —
        # a roster where two players are unrated still gets a usable number.
        kds = [p["recent"]["kd"] for p in players if p.get("recent") and p["recent"].get("kd")]
        adrs = [p["recent"]["adr"] for p in players if p.get("recent") and p["recent"].get("adr")]
        wrs = [
            p["recent"]["win_rate"] for p in players
            if p.get("recent") and p["recent"].get("win_rate") is not None
        ]

        # FACEIT's own numbers for this faction, which the site was ignoring.
        # `stats` carries their win probability and the skill-level spread of
        # the roster; `substitutes` says who is a stand-in, and which of them
        # is actually playing.
        fstats = f.get("stats") or {}
        skill = fstats.get("skillLevel") or {}
        srange = skill.get("range") or {}

        subs = []
        for s in f.get("substitutes") or []:
            subs.append({
                "player_id": s.get("player_id"),
                "nickname": s.get("nickname"),
                "level": s.get("game_skill_level"),
                "playing": bool(s.get("playing")),
            })
        playing_subs = [s["player_id"] for s in subs if s["playing"]]
        for p in players:
            p["stand_in"] = p["player_id"] in playing_subs

        return {
            "name": f.get("name") or faction,
            "players": players,
            "avg_elo": avg,
            "avg_kd": round(sum(kds) / len(kds), 2) if kds else None,
            "avg_adr": round(sum(adrs) / len(adrs)) if adrs else None,
            "avg_win_rate": round(sum(wrs) / len(wrs)) if wrs else None,
            "leader": f.get("leader"),
            # The team picture FACEIT itself shows. On a matchmaking room this
            # is the leader's own avatar, which is why the roster fallback
            # below still exists — but when FACEIT names one, use theirs.
            "avatar": f.get("avatar") or None,
            # Their probability, not ours. See the note at prob1 below.
            "win_probability": fstats.get("winProbability"),
            "skill_avg": skill.get("average"),
            "skill_min": srange.get("min"),
            "skill_max": srange.get("max"),
            "substitutes": subs,
            "substituted": bool(f.get("substituted")),
        }

    t1 = build_team("faction1")
    t2 = build_team("faction2")
    cross_friends = _annotate_social(t1, t2, internal_by_id)

    # Win probability: FACEIT's if they published one, ours only as a fallback.
    #
    # They expose `stats.winProbability` per faction on the match object, and
    # theirs is the better number — it is the one their own matchmaker used, so
    # it knows things a logistic curve over average ELO cannot. The estimate
    # below stays because the field is absent on plenty of rooms (custom games,
    # older matches, some competitions), and a missing forecast is worse than
    # an approximate one as long as the page says which it is.
    prob_source = None
    prob1 = None
    p_faceit = t1.get("win_probability")
    if isinstance(p_faceit, (int, float)) and 0 <= p_faceit <= 1:
        prob1 = round(p_faceit * 100)
        prob_source = "faceit"
    elif t1["avg_elo"] and t2["avg_elo"]:
        prob1 = round(1 / (1 + 10 ** ((t2["avg_elo"] - t1["avg_elo"]) / 400)) * 100)
        prob_source = "elo"

    # Per-map scores on a best-of series.
    #
    # `detailed_results` is one entry per map played, each with both factions'
    # scores and the winner. The banner shows a single score, which on a Bo3 is
    # the series count — "2 – 1" — and says nothing about how the maps went. A
    # 2-1 built on 13-11, 4-13, 13-12 is a different match from one built on
    # 13-2, 6-13, 13-3, and only this field can tell them apart.
    map_scores = []
    for r in meta.get("detailed_results") or []:
        fx = r.get("factions") or {}
        s1 = (fx.get("faction1") or {}).get("score")
        s2 = (fx.get("faction2") or {}).get("score")
        if s1 is None and s2 is None:
            continue
        map_scores.append({
            "t1": s1,
            "t2": s2,
            "winner": 1 if r.get("winner") == "faction1"
            else 2 if r.get("winner") == "faction2" else None,
        })
    # One entry is just the match score the banner already shows.
    if len(map_scores) < 2:
        map_scores = []

    status = meta.get("status")
    voting = meta.get("voting", {}) or {}
    picked_map = None
    mp = (voting.get("map", {}) or {}).get("pick")
    if isinstance(mp, list) and mp:
        picked_map = mp[0]

    finished = str(status or "").upper() in {"FINISHED", "COMPLETED", "CANCELLED", "ABORTED"}
    awards = None

    # A finished room is a different page from an upcoming one.
    #
    # Before the match there is nothing to report but form, so the scout view is
    # all there is. Afterwards the scoreboard exists, and the interesting number
    # stops being "how good is this player" — FACEIT shows that — and becomes
    # "did they play like themselves tonight". That comparison needs both
    # halves, which is the one thing FACEIT's own scoreboard cannot show,
    # because it only knows about this match.
    #
    # get_match_detail already parses the scoreboard and caches it for 6h, so
    # this is a merge, not a second implementation.
    if finished:
        try:
            detail = get_match_detail(match_id)
        except FaceitError:
            detail = None

        if detail and detail.get("teams"):
            by_id = {}
            for dteam in detail["teams"]:
                for dp in dteam.get("players", []):
                    if dp.get("player_id"):
                        by_id[dp["player_id"]] = dp

            # Team rows are matched on name; the two endpoints agree on it in
            # practice, and a wrong pairing would silently swap the scores, so
            # a missed match leaves the team without a score rather than
            # guessing by position.
            by_name = {(d.get("name") or "").lower(): d for d in detail["teams"]}

            for team in (t1, t2):
                dteam = by_name.get((team["name"] or "").lower())
                if dteam:
                    team["score"] = dteam.get("score")
                    team["win"] = dteam.get("win")
                    team["half1"] = dteam.get("half1")
                    team["half2"] = dteam.get("half2")
                    team["overtime"] = dteam.get("overtime")

                for p in team["players"]:
                    p["match"] = by_id.get(p["player_id"])

                # Scoreboard order once the match is played: what happened beats
                # what was expected, so rating leads and ELO stops deciding.
                team["players"].sort(
                    key=lambda x: float((x.get("match") or {}).get("rating") or 0),
                    reverse=True,
                )

            if not picked_map:
                picked_map = detail.get("map")

            awards = _match_awards(t1, t2)

    return {
        "match_id": match_id,
        "status": status,
        "finished": finished,
        "competition": meta.get("competition_name"),
        "competition_type": meta.get("competition_type"),
        "region": meta.get("region"),
        "map": picked_map,
        "best_of": meta.get("best_of"),
        "started_at": _ts_seconds(meta.get("started_at")),
        "finished_at": _ts_seconds(meta.get("finished_at")),
        "faceit_url": (meta.get("faceit_url") or "").replace("{lang}", "en") or None,
        "team1": t1,
        "team2": t2,
        # An ELO forecast for a match that has already been played is a
        # curiosity, not a prediction — the UI hides it, but it stays in the
        # payload so "was the favourite right" is still answerable.
        "prob1": prob1,
        # "faceit" when the figure is theirs, "elo" when it is our fallback.
        # The UI has to say which, or the number is a claim we can't support.
        "prob_source": prob_source,
        # Per-map scores on a series; empty on a single map.
        "map_scores": map_scores,
        # Present only when the room belongs to a league (ESEA and friends).
        "league_id": league_id,
        "season": season,
        "prob2": (100 - prob1) if prob1 is not None else None,
        "awards": awards,
        "cross_friends": cross_friends,
    }


REGION_RECENT_DAYS = 45


def _annotate_social(t1, t2, internal_by_id):
    friends = {pid: set(v.get("friends") or []) for pid, v in internal_by_id.items()}

    def linked(a, b):
        return b in friends.get(a, ()) or a in friends.get(b, ())

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for team in (t1, t2):
        players = team["players"]
        parent = {p["player_id"]: p["player_id"] for p in players if p.get("player_id")}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, a in enumerate(players):
            for b in players[i + 1:]:
                pa, pb = a.get("player_id"), b.get("player_id")
                if pa and pb and linked(pa, pb):
                    parent[find(pa)] = find(pb)

        groups = {}
        for p in players:
            if p.get("player_id"):
                groups.setdefault(find(p["player_id"]), []).append(p)
        parties = [g for g in groups.values() if len(g) > 1]
        parties.sort(key=len, reverse=True)
        team["parties"] = [[m["nickname"] for m in g] for g in parties]
        for idx, g in enumerate(parties, start=1):
            for m in g:
                m["party"] = idx
                m["party_with"] = [o["nickname"] for o in g if o is not m]

        for p in players:
            info = internal_by_id.get(p.get("player_id")) or {}
            changed = info.get("region_updated_at")
            created = info.get("created_at")
            p["region_changed_at"] = changed
            recent = False
            try:
                if changed and created:
                    c = datetime.strptime(changed, "%Y-%m-%dT%H:%M:%SZ")
                    a = datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ")
                    recent = (now - c).days <= REGION_RECENT_DAYS and (c - a).days > 7
            except ValueError:
                recent = False
            p["region_recent"] = recent

    cross = []
    for a in t1["players"]:
        for b in t2["players"]:
            pa, pb = a.get("player_id"), b.get("player_id")
            if pa and pb and linked(pa, pb):
                cross.append([a["nickname"], b["nickname"]])
    return cross


def build_squad_stats(nicknames):
    """
    For a list of nicknames, find matches they played in together and the
    group's win rate. Heuristic: a shared match where every selected player
    has the same win/loss result is treated as 'played together'.
    """
    players = []
    # match_id -> result, per player
    per_player = []
    for nick in nicknames:
        try:
            p = get_player_by_nickname(nick)
        except FaceitError:
            continue
        pid = p["player_id"]
        cs2 = p.get("games", {}).get(GAME, {})
        players.append({
            "player_id": pid,
            "nickname": p.get("nickname"),
            "avatar": p.get("avatar"),
            "elo": cs2.get("faceit_elo"),
            "skill_level": cs2.get("skill_level"),
        })
        results = {}
        for item in get_match_stats(pid, limit=100):
            s = item.get("stats", {})
            mid = s.get("Match Id") or s.get("Match ID")
            res = _to_int(s.get("Result"))
            if mid is not None and res is not None:
                results[mid] = res
        per_player.append(results)

    together = 0
    wins = 0
    if len(per_player) >= 2:
        common = set(per_player[0])
        for r in per_player[1:]:
            common &= set(r)
        for mid in common:
            outcomes = {pp[mid] for pp in per_player}
            if len(outcomes) == 1:  # same result for everyone -> same team
                together += 1
                if outcomes.pop() == 1:
                    wins += 1

    win_rate = round(wins / together * 100) if together else None
    return {
        "players": players,
        "matches_together": together,
        "wins_together": wins,
        "win_rate_together": win_rate,
    }


SEARCH_TTL = 5 * 60
SEARCH_LEVEL_TTL = 60 * 60


def search_players(query, limit=6):
    """Autocomplete: return up to `limit` players matching a nickname prefix."""
    if not query:
        return []

    cache_key = f"search:{GAME}:{query.strip().lower()}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    try:
        data = _get("/search/players", params={"nickname": query, "game": GAME, "limit": limit})
    except FaceitError:
        return []

    out = []
    for item in data.get("items", []):
        out.append({
            "nickname": item.get("nickname"),
            "avatar": item.get("avatar"),
            "country": item.get("country"),
            "player_id": item.get("player_id"),
            "level": _search_skill_level(item),
            "elo": None,
            "verified": bool(item.get("verified")),
        })

    _fill_real_levels(out)
    cache.set(cache_key, out, SEARCH_TTL)
    return out


def _player_badge(player_id):
    """Real level, ELO and verified flag, from the endpoint that reports them.

    /search/players advertises a `skill_level` per game, but it is a placeholder
    — every result comes back as 1, including accounts that are demonstrably 10.
    It carries no ELO at all. Only /players/{id} has the real figures, so they
    have to be resolved per player. One call answers all three, and it is cached
    hard: they move at most once per match, while an autocomplete list is
    re-requested on every keystroke.
    """
    if not player_id:
        return {}

    key = f"pbadge:{player_id}"
    hit = cache.get(key)
    if hit is not None:
        return hit

    try:
        data = _get(f"/players/{player_id}")
    except FaceitError:
        return {}

    game = (data.get("games") or {}).get(GAME) or {}
    try:
        elo = int(game.get("faceit_elo"))
    except (TypeError, ValueError):
        elo = None

    badge = {
        "level": _as_level(game.get("skill_level")),
        "elo": elo,
        "verified": bool(data.get("verified")),
    }
    # Cached even when empty so an account without CS2 is not looked up again
    # on every keystroke.
    cache.set(key, badge, SEARCH_LEVEL_TTL)
    return badge


def _fill_real_levels(rows):
    """Replace the placeholder levels in-place, in parallel, and attach ELO.

    A failed lookup keeps whatever search reported rather than blanking the
    badge: a stale level reads better than a hole, and the fallback is only
    reached when FACEIT is already failing.
    """
    pending = [r for r in rows if r.get("player_id")]
    if not pending:
        return

    with ThreadPoolExecutor(max_workers=min(6, len(pending))) as pool:
        badges = list(pool.map(lambda r: _player_badge(r["player_id"]), pending))

    for row, badge in zip(pending, badges):
        if badge.get("level") is not None:
            row["level"] = badge["level"]
        if badge.get("elo") is not None:
            row["elo"] = badge["elo"]
        if badge.get("verified"):
            row["verified"] = True


def _as_level(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 10 else None


def _search_skill_level(item):
    """Skill level out of a /search/players item, whatever shape it arrives in.

    /players/{id} keys `games` by game id; /search/players has historically
    sent a LIST of game objects instead, and the identifying key is `name` on
    some responses and `game_id` on others. Indexing one shape blindly is how
    every suggestion ended up rendering as level 1: a miss returns None and the
    badge falls back to its minimum, so a lookup bug is indistinguishable from
    a genuine level-1 player.
    """
    games = item.get("games")

    if isinstance(games, dict):
        entry = games.get(GAME)
        if isinstance(entry, dict):
            return _as_level(entry.get("skill_level"))
        return _as_level(entry)

    if isinstance(games, list):
        fallback = None
        for g in games:
            if not isinstance(g, dict):
                continue
            level = _as_level(g.get("skill_level"))
            if level is None:
                continue
            if GAME in (g.get("name"), g.get("game_id"), g.get("game")):
                return level
            # Only one game on the account and no id matched: it is the level
            # we were looking for under a key this code does not know yet.
            if fallback is None and len(games) == 1:
                fallback = level
        return fallback

    return _as_level(item.get("skill_level"))


SESSION_GAP = 3 * 60 * 60  # 3h gap starts a new session


def build_sessions_and_streak(player_id, limit=50, items=None):
    """
    From recent matches compute:
      - current streak (e.g. 3 wins in a row),
      - the most recent play session (matches, W-L, approx ELO change, tilt).
    """
    if items is None:
        items = get_match_stats(player_id, limit=limit)
    matches = []
    for item in items:
        s = item.get("stats", {})
        date = _ts_seconds(s.get("Match Finished At") or s.get("Updated At") or s.get("Created At"))
        result = _to_int(s.get("Result"))
        if date is not None and result is not None:
            matches.append({"date": date, "result": result})
    if not matches:
        return {"streak": None, "last_session": None}

    matches.sort(key=lambda m: m["date"])  # chronological

    # Current streak = trailing run of identical results.
    last_result = matches[-1]["result"]
    streak_count = 0
    for m in reversed(matches):
        if m["result"] == last_result:
            streak_count += 1
        else:
            break
    streak = {"type": "W" if last_result == 1 else "L", "count": streak_count}

    # Split into sessions by time gap; take the most recent one.
    sessions = [[matches[0]]]
    for prev, cur in zip(matches, matches[1:]):
        if cur["date"] - prev["date"] > SESSION_GAP:
            sessions.append([cur])
        else:
            sessions[-1].append(cur)
    last = sessions[-1]
    wins = sum(1 for m in last if m["result"] == 1)
    losses = len(last) - wins

    # Tilt = 3+ losses in a row at the end of the session.
    tilt_run = 0
    for m in reversed(last):
        if m["result"] == 0:
            tilt_run += 1
        else:
            break

    last_session = {
        "matches": len(last),
        "wins": wins,
        "losses": losses,
        "elo_change": (wins - losses) * ELO_PER_MATCH,
        "tilt": tilt_run >= 3,
    }
    return {"streak": streak, "last_session": last_session}


def _score_pair(raw):
    """The two round totals out of a FACEIT score string, e.g. '13 / 7'."""
    cleaned = str(raw or "").replace("/", " ").replace("-", " ").replace(":", " ")
    nums = [n for n in (_to_int(x) for x in cleaned.split()) if n is not None]
    return nums[:2] if len(nums) >= 2 else None


def match_line(stats, perf=None):
    """One match seen from this player's side: map, score and their scoreline.

    Everything a collapsed row in the match list shows, pulled out of the
    per-match stats we already fetch for the ELO curve — so the list costs no
    extra request.
    """
    s = stats or {}

    # FACEIT's "Score" is the scoreboard as played, not as this player lived
    # it: a loss can read "13 / 7". "Final Score" is their own team's total, so
    # put that first and the opponent second, and the column always reads
    # "us / them".
    score = None
    pair = _score_pair(s.get("Score"))
    if pair:
        ours = _to_int(s.get("Final Score"))
        if ours is not None and ours in pair:
            theirs = pair[1] if pair[0] == ours else pair[0]
            score = f"{ours} / {theirs}"
        else:
            score = f"{pair[0]} / {pair[1]}"

    adr = s.get("ADR") or s.get("Average Damage per Round")
    adr_estimated = adr is None
    if adr is None and perf:
        adr = perf.get("adr")

    return {
        "map": s.get("Map"),
        "score": score,
        "rounds": _to_int(s.get("Rounds")),
        "kills": _to_int(s.get("Kills")),
        "deaths": _to_int(s.get("Deaths")),
        "assists": _to_int(s.get("Assists")),
        "kd": s.get("K/D Ratio"),
        "kr": s.get("K/R Ratio"),
        "hs": _to_int(s.get("Headshots %")),
        "mvps": _to_int(s.get("MVPs")),
        "adr": round(float(adr)) if adr is not None else None,
        # Older matches predate FACEIT's ADR field; the UI marks a modelled
        # number rather than passing it off as measured.
        "adr_estimated": adr_estimated,
    }


def build_form_and_trend(items):
    """Recent form (last 10 W-L) and K/D trend (recent 10 vs previous 10)."""
    results, kds = [], []
    for item in items:
        s = item.get("stats", {})
        r = _to_int(s.get("Result"))
        if r is not None:
            results.append(r)
        try:
            kds.append(float(s.get("K/D Ratio")))
        except (TypeError, ValueError):
            pass

    last10 = results[:10]
    form = None
    if last10:
        w = sum(last10)
        form = f"{w}-{len(last10) - w}"

    trend = None
    if len(kds) >= 6:
        half = min(10, len(kds) // 2)
        recent = sum(kds[:half]) / half
        prev = sum(kds[half:half * 2]) / half
        if recent > prev + 0.03:
            trend = "up"
        elif recent < prev - 0.03:
            trend = "down"
        else:
            trend = "flat"
    return {"form": form, "kd_trend": trend}


def build_best_teammates(history_items, player_nickname, top=3, min_games=3, player_id=None):
    """
    From match history, find who the player wins with most often.
    Returns up to `top` teammates with >= `min_games` games together.
    """
    tally = {}  # nickname -> [games, wins]
    meta = {}   # nickname -> {avatar, player_id}
    for m in history_items:
        teams = m.get("teams", {})
        winner = (m.get("results", {}) or {}).get("winner")
        # By id, not by name. A roster records the nickname in use at the time,
        # so matching on today's name drops every match played before a rename
        # — silently, and only for the players who rename most.
        _me, my_faction = _find_self(m, player_id, player_nickname)
        if my_faction is None:
            continue
        my_names = {player_nickname, (_me or {}).get("nickname")}
        won = winner == my_faction
        for p in teams[my_faction].get("players", []):
            nick = p.get("nickname")
            # Skip every name this account has used, not just the current one.
            if not nick or nick in my_names:
                continue
            entry = tally.setdefault(nick, [0, 0])
            entry[0] += 1
            if won:
                entry[1] += 1
            # match-history player objects carry avatar + id; keep the first seen
            if nick not in meta:
                meta[nick] = {
                    "avatar": p.get("avatar") or None,
                    "player_id": p.get("player_id") or p.get("user_id"),
                }

    mates = [
        {
            "nickname": nick,
            "games": g,
            "wins": w,
            "win_rate": round(w / g * 100),
            "avatar": meta.get(nick, {}).get("avatar"),
            "player_id": meta.get(nick, {}).get("player_id"),
        }
        for nick, (g, w) in tally.items()
        if g >= min_games
    ]
    mates.sort(key=lambda x: (x["games"], x["win_rate"]), reverse=True)
    return mates[:top]


def build_nemeses(history_items, player_nickname, top=3, min_games=2, player_id=None):
    """
    The mirror of best teammates: opponents faced most often, and how the player
    fares against them. `win_rate` here is the PLAYER's win rate vs that rival —
    a low number means they own you. Sorted by games faced, then by how badly
    the player loses to them.
    """
    tally = {}  # nickname -> [games, player_wins]
    meta = {}
    for m in history_items:
        teams = m.get("teams", {})
        winner = (m.get("results", {}) or {}).get("winner")
        # Same reason as build_best_teammates: match on id, not on a name that
        # may have changed since the match was played.
        _me, my_faction = _find_self(m, player_id, player_nickname)
        if my_faction is None or not winner:
            continue
        i_won = winner == my_faction
        for side, t in teams.items():
            if side == my_faction:
                continue
            for p in t.get("players", []):
                nick = p.get("nickname")
                if not nick:
                    continue
                entry = tally.setdefault(nick, [0, 0])
                entry[0] += 1
                if i_won:
                    entry[1] += 1
                if nick not in meta:
                    meta[nick] = {
                        "avatar": p.get("avatar") or None,
                        "player_id": p.get("player_id") or p.get("user_id"),
                    }

    nemeses = [
        {
            "nickname": nick,
            "games": g,
            "wins": w,                       # player's wins vs them
            "win_rate": round(w / g * 100),  # player's win rate vs them
            "avatar": meta.get(nick, {}).get("avatar"),
            "player_id": meta.get(nick, {}).get("player_id"),
        }
        for nick, (g, w) in tally.items()
        if g >= min_games
    ]
    # most-faced first, then the ones you lose to most (lowest win rate)
    nemeses.sort(key=lambda x: (x["games"], -x["win_rate"]), reverse=True)
    return nemeses[:top]


def search_hubs(query, limit=8):
    """Search FACEIT hubs by name.

    These were written against `/search/clubs` and `/clubs/{id}`, which do not
    exist in the Data API — FACEIT's term is "hub". Every call 404'd and the
    error was swallowed, so the feature looked like it simply found nothing.
    Errors now propagate so a broken query says so instead of going quiet.
    """
    cache_key = f"hubsearch:{query.lower()}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    data = _get(
        "/search/hubs",
        params={"name": query, "game": GAME, "offset": 0, "limit": limit},
    )
    out = []
    for it in data.get("items", []):
        out.append({
            # Search results identify a hub as `competition_id`, NOT `hub_id`
            # — the detail endpoint is the one that calls it hub_id.
            "hub_id": it.get("competition_id"),
            "name": it.get("name"),
            # Not in the documented schema, but take it if the API sends it
            # anyway; _fill_hub_avatars covers the case where it doesn't.
            "avatar": it.get("avatar") or it.get("logo") or None,
            "game": it.get("game"),
            "region": it.get("region"),
            "members": it.get("number_of_members") or it.get("players_joined"),
            "organizer": it.get("organizer_name") or None,
        })
    hubs = [h for h in out if h["hub_id"] and h["name"]][:limit]
    _fill_hub_avatars(hubs)
    cache.set(cache_key, hubs, 10 * 60)
    return hubs


def _fill_hub_avatars(hubs):
    """Backfill avatars that hub *search* doesn't return but hub *detail* does.

    Hubs do have artwork — it just isn't in the search payload, so results
    would otherwise be a wall of initials. One small detail call per result,
    in parallel, and each is cached on its own so repeat searches are free.
    """
    missing = [h for h in hubs if not h.get("avatar")]
    if not missing:
        return

    def one(h):
        ck = f"hubava:{h['hub_id']}"
        hit = cache.get(ck)
        if hit is None:
            try:
                data = _get(f"/hubs/{h['hub_id']}")
                hit = data.get("avatar") or ""
            except FaceitError:
                hit = ""          # cache the miss too; don't retry every search
            cache.set(ck, hit, 24 * 60 * 60)
        h["avatar"] = hit or None

    with ThreadPoolExecutor(max_workers=min(8, len(missing))) as pool:
        list(pool.map(one, missing))


# FACEIT has no "list all hubs" endpoint — /search/hubs requires a name. So a
# "popular" list has to be assembled from real searches. These seeds are broad
# terms that big public hubs tend to have in their names; results are merged,
# deduped and ranked by actual member count, so the ordering is real data even
# though the candidate pool is seeded by hand.
POPULAR_HUB_SEEDS = [
    "FACEIT", "ESEA", "CS2", "Premier", "Community",
    "League", "Europe", "Hub", "Elite", "Pro",
]


def popular_hubs(limit=10):
    """A browsable list of busy CS2 hubs, for when nobody has searched yet."""
    cache_key = f"hubspopular:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    found = {}

    def seed(term):
        try:
            return search_hubs(term, limit=8)
        except FaceitError:
            return []

    with ThreadPoolExecutor(max_workers=5) as pool:
        for batch in pool.map(seed, POPULAR_HUB_SEEDS):
            for h in batch:
                # Keep whichever copy reports the most members; different
                # searches can return the same hub with stale counts.
                cur = found.get(h["hub_id"])
                if cur is None or (h.get("members") or 0) > (cur.get("members") or 0):
                    found[h["hub_id"]] = h

    ranked = sorted(found.values(), key=lambda h: h.get("members") or 0, reverse=True)[:limit]
    _fill_hub_avatars(ranked)
    # Membership barely moves hour to hour, and this costs ~10 API calls.
    cache.set(cache_key, ranked, 6 * 60 * 60)
    return ranked


def get_hub(hub_id):
    """One hub's profile + members."""
    hub = _get(f"/hubs/{hub_id}")
    members = []
    try:
        mdata = _get(f"/hubs/{hub_id}/members", params={"offset": 0, "limit": 40})
        for m in mdata.get("items", []):
            members.append({
                "player_id": m.get("user_id") or m.get("player_id"),
                "nickname": m.get("nickname"),
                "avatar": m.get("avatar") or None,
            })
    except FaceitError:
        # Some hubs hide their member list; the profile is still worth showing.
        pass

    return {
        "hub_id": hub_id,
        "name": hub.get("name"),
        "description": hub.get("description") or "",
        "avatar": hub.get("avatar") or None,
        "cover": hub.get("cover_image") or None,
        "background": hub.get("background_image") or None,
        "game": hub.get("game_id"),
        "region": hub.get("region"),
        "organizer": (hub.get("organizer_data") or {}).get("name") or None,
        "players": hub.get("players_joined"),
        "faceit_url": (hub.get("faceit_url") or "").replace("{lang}", "en") or None,
        "min_level": hub.get("min_skill_level"),
        "max_level": hub.get("max_skill_level"),
        "member_count": len(members),
        "members": members,
    }


def search_teams(query, limit=10):
    """Search FACEIT teams by name.

    This is what people actually mean when they type "NAVI" or "FaZe" — those
    are teams, not hubs, and until now the site had nowhere to put them.
    Unlike hub search, this one does return an avatar.
    """
    cache_key = f"teamsearch:{query.lower()}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    data = _get(
        "/search/teams",
        params={"nickname": query, "game": GAME, "offset": 0, "limit": limit},
    )
    out = []
    for it in data.get("items", []):
        out.append({
            "team_id": it.get("team_id"),
            "name": it.get("name"),
            "avatar": it.get("avatar") or None,
            "verified": bool(it.get("verified")),
            "game": it.get("game"),
        })
    out = [t for t in out if t["team_id"] and t["name"]][:limit]
    cache.set(cache_key, out, 10 * 60)
    return out


def get_team(team_id):
    """A team's profile, roster and CS2 stats."""
    cache_key = f"team:{team_id}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    team = _get(f"/teams/{team_id}")

    members = []
    for m in team.get("members") or []:
        members.append({
            "player_id": m.get("user_id") or m.get("player_id"),
            "nickname": m.get("nickname"),
            "avatar": m.get("avatar") or None,
        })

    # Stats are a separate call and many teams have never played a match, so a
    # miss here must not take the profile down with it.
    stats = None
    try:
        raw = _get(f"/teams/{team_id}/stats/{GAME}")
        life = raw.get("lifetime") or {}
        stats = {
            "matches": _to_int(life.get("Matches")),
            "wins": _to_int(life.get("Wins")),
            "win_rate": _to_int(life.get("Win Rate %")),
            "recent": (life.get("Recent Results") or [])[:5],
            "longest_streak": _to_int(life.get("Longest Win Streak")),
            "current_streak": _to_int(life.get("Current Win Streak")),
        }
        maps = []
        for seg in raw.get("segments") or []:
            if (seg.get("type") or "").lower() != "map":
                continue
            st = seg.get("stats") or {}
            maps.append({
                "map": seg.get("label"),
                "matches": _to_int(st.get("Matches")),
                "win_rate": _to_int(st.get("Win Rate %")),
            })
        maps.sort(key=lambda m: m["matches"] or 0, reverse=True)
        stats["maps"] = maps[:8]
    except FaceitError:
        pass

    result = {
        "team_id": team_id,
        "name": team.get("name"),
        "nickname": team.get("nickname"),
        "avatar": team.get("avatar") or None,
        "cover": team.get("cover_image") or None,
        "description": team.get("description") or "",
        "game": team.get("game"),
        "verified": bool(team.get("verified")),
        "faceit_url": (team.get("faceit_url") or "").replace("{lang}", "en") or None,
        "leader": team.get("leader"),
        "members": members,
        "stats": stats,
    }
    cache.set(cache_key, result, 15 * 60)
    return result


# --------------------------------------------------------------------------- #
#  Hub leaderboards
# --------------------------------------------------------------------------- #

def get_hub_leaderboards(hub_id):
    """The ladders a hub runs: an all-time one plus a season each."""
    try:
        data = _get("/leaderboards/hubs/" + hub_id, params={"offset": 0, "limit": 20})
    except FaceitError:
        return []
    out = []
    for it in data.get("items", []):
        out.append({
            "leaderboard_id": it.get("leaderboard_id"),
            "name": it.get("leaderboard_name"),
            "mode": it.get("leaderboard_mode"),
            "season": it.get("season"),
            "min_matches": it.get("min_matches"),
            "end_date": it.get("end_date"),
        })
    return [l for l in out if l["leaderboard_id"]]


def _rank_rows(data):
    """Shared row shape — every ranking endpoint returns the same object."""
    rows = []
    for it in data.get("items", []):
        pl = it.get("player") or {}
        rows.append({
            "position": it.get("position"),
            "nickname": pl.get("nickname"),
            "player_id": pl.get("player_id") or pl.get("user_id"),
            "avatar": pl.get("avatar") or None,
            "points": it.get("points"),
            "played": it.get("played"),
            "won": it.get("won"),
            "lost": it.get("lost"),
            "win_rate": it.get("win_rate"),
            "streak": it.get("current_streak"),
        })
    return rows


def get_hub_ranking(hub_id, season=None, offset=0, limit=50):
    """A hub's ranking - all-time by default, or one season."""
    limit = max(1, min(int(limit or 50), 100))
    offset = max(0, int(offset or 0))
    cache_key = "hubrank:%s:%s:%s:%s" % (hub_id, season or "general", offset, limit)
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    if season:
        path = "/leaderboards/hubs/%s/seasons/%s" % (hub_id, season)
    else:
        path = "/leaderboards/hubs/%s/general" % hub_id
    data = _get(path, params={"offset": offset, "limit": limit})
    result = {"items": _rank_rows(data), "offset": offset, "limit": limit}
    result["has_more"] = len(result["items"]) == limit
    cache.set(cache_key, result, 5 * 60)
    return result


def get_player_rank(leaderboard_id, player_id):
    """One player's row in one leaderboard, fetched directly.

    The alternative was paging the whole board until the player turned up —
    fine at position 12, useless at position 4,000, and a request per hundred
    rows either way. This is one call regardless of where they sit.

    Returns None rather than raising when the player is not ranked: absence is
    the ordinary answer here, not a failure.
    """
    if not leaderboard_id or not player_id:
        return None

    cache_key = f"prank:{leaderboard_id}:{player_id}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit or None

    try:
        d = _get(f"/leaderboards/{leaderboard_id}/players/{player_id}")
    except FaceitError:
        # Cached as a miss so an unranked player does not re-ask on every view.
        cache.set(cache_key, {}, 5 * 60)
        return None

    # The single-player response carries the same fields as a row of the full
    # board, so it goes through the shared shaper rather than a second one that
    # would drift from it.
    rows = _rank_rows({"items": [d]})
    result = rows[0] if rows else None
    cache.set(cache_key, result or {}, 5 * 60)
    return result


def get_player_teams(player_id, limit=20):
    """The FACEIT teams a player is a member of.

    These are FACEIT's own team objects — overwhelmingly `premade` squads that
    somebody created and invited people into, NOT a roster spot at the
    organisation whose name the team happens to carry. s1mple's list comes back
    with TWO teams called "Natus Vincere", which is the tell: anyone may name a
    premade anything.

    There is no way to identify a CURRENT team here, and this deliberately does
    not guess at one. The Team schema publishes no `current`, `active`,
    `joined` or `status` field, the list is a history, and an earlier attempt
    to infer it from the team's own roster failed against real data: FACEIT
    leaves former members on a premade until somebody removes them, so every
    team a player ever joined reports them as still on it.

    Best-effort like get_player_hubs: a profile is not broken because the team
    list failed, so a failure is an empty list rather than an exception.
    """
    if not player_id:
        return []
    cache_key = f"pteams:v3:{player_id}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    try:
        data = _get(f"/players/{player_id}/teams",
                    params={"offset": 0, "limit": max(1, min(int(limit or 20), 50))})
    except Exception:
        return []

    out = []
    for t in data.get("items", []):
        out.append({
            "team_id": t.get("team_id"),
            "name": t.get("name") or t.get("nickname"),
            "avatar": t.get("avatar") or None,
            "game": t.get("game"),
            "type": t.get("team_type"),
            "faceit_url": (t.get("faceit_url") or "").replace("{lang}", "en") or None,
        })

    cache.set(cache_key, out, 30 * 60)
    return out


def get_player_tournaments(player_id, limit=20):
    """Tournaments the player has entered, newest first."""
    if not player_id:
        return []
    cache_key = f"ptourneys:{player_id}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    try:
        data = _get(f"/players/{player_id}/tournaments",
                    params={"offset": 0, "limit": max(1, min(int(limit or 20), 50))})
    except Exception:
        return []

    out = []
    for t in data.get("items", []):
        out.append({
            "tournament_id": t.get("tournament_id"),
            "name": t.get("name"),
            "game": t.get("game_id"),
            "region": t.get("region"),
            "status": t.get("status"),
            "started_at": t.get("started_at"),
            "players": t.get("number_of_players"),
            "team_size": t.get("team_size"),
            "prize": t.get("total_prize") or None,
            "image": t.get("featured_image") or None,
            "faceit_url": (t.get("faceit_url") or "").replace("{lang}", "en") or None,
        })
    # Newest first. `started_at` is epoch seconds and can be missing on an
    # unscheduled tournament, which sorts to the bottom rather than crashing.
    out.sort(key=lambda x: x.get("started_at") or 0, reverse=True)
    cache.set(cache_key, out, 30 * 60)
    return out


def get_hub_stats(hub_id, offset=0, limit=20):
    """Per-player statistics inside one hub.

    `stats` is a free-form object whose keys differ per game, so it is passed
    through untouched — inventing a fixed field list here would silently drop
    whatever a game reports that CS2 does not.
    """
    if not hub_id:
        return {"items": [], "offset": 0, "limit": 0, "has_more": False}

    limit = max(1, min(int(limit or 20), 100))
    offset = max(0, int(offset or 0))
    cache_key = f"hubstats:{hub_id}:{offset}:{limit}"
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    try:
        data = _get(f"/hubs/{hub_id}/stats", params={"offset": offset, "limit": limit})
    except FaceitError:
        return {"items": [], "offset": offset, "limit": limit, "has_more": False}

    items = [
        {
            "player_id": p.get("player_id"),
            "nickname": p.get("nickname"),
            "stats": p.get("stats") or {},
        }
        for p in (data.get("players") or [])
    ]
    result = {
        "game": data.get("game_id"),
        "items": items,
        "offset": offset,
        "limit": limit,
        "has_more": len(items) == limit,
    }
    cache.set(cache_key, result, 10 * 60)
    return result


# --------------------------------------------------------------------------- #
#  Leagues - a player's division and standing
# --------------------------------------------------------------------------- #

def get_player_league(player_id, league_id, season_id):
    """Where a player sits in one season of a league."""
    try:
        d = _get("/leagues/%s/seasons/%s/players/%s" % (league_id, season_id, player_id))
    except FaceitError:
        return None
    return {
        "division": d.get("division_name"),
        "tier": d.get("division_tier"),
        "type": d.get("division_type"),
        "position": d.get("position"),
        "points": d.get("points"),
        "leaderboard_id": d.get("leaderboard_id"),
    }


# --------------------------------------------------------------------------- #
#  Competitions - championships and tournaments share one search shape
# --------------------------------------------------------------------------- #

def _competition_rows(items):
    out = []
    for it in items:
        out.append({
            "id": it.get("competition_id") or it.get("championship_id") or it.get("tournament_id"),
            "name": it.get("name"),
            "kind": (it.get("competition_type") or "").lower() or None,
            "region": it.get("region"),
            "status": it.get("status"),
            "organizer": it.get("organizer_name") or None,
            "organizer_id": it.get("organizer_id"),
            "players": it.get("players_joined") or it.get("number_of_members"),
            "slots": it.get("slots"),
            "prize": it.get("total_prize") or None,
            "starts_at": it.get("started_at"),
        })
    return [c for c in out if c["id"] and c["name"]]


def browse_championships(limit=20, offset=0, ctype="all"):
    """List CS2 championships. Unlike hubs, this needs no search term - it is
    the only browsable competition endpoint FACEIT exposes."""
    limit = max(1, min(int(limit or 20), 50))
    offset = max(0, int(offset or 0))
    cache_key = "champs:%s:%s:%s" % (ctype, offset, limit)
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    data = _get("/championships", params={"game": GAME, "type": ctype,
                                          "offset": offset, "limit": limit})
    items = []
    for it in data.get("items", []):
        items.append({
            "id": it.get("championship_id") or it.get("id"),
            "name": it.get("name"),
            "kind": "championship",
            "avatar": it.get("avatar") or None,
            "cover": it.get("cover_image") or None,
            "description": (it.get("description") or "")[:200],
            "region": it.get("region"),
            "status": it.get("status"),
            "starts_at": it.get("championship_start"),
            "subscriptions": it.get("current_subscriptions"),
            "slots": it.get("total_slots") or it.get("slots"),
            "featured": bool(it.get("featured")),
            "faceit_url": (it.get("faceit_url") or "").replace("{lang}", "en") or None,
        })
    result = {"items": [c for c in items if c["id"] and c["name"]],
              "offset": offset, "limit": limit}
    result["has_more"] = len(result["items"]) == limit
    cache.set(cache_key, result, 10 * 60)
    return result


def search_competitions(query, limit=10):
    """Search championships and tournaments together - one box, both kinds."""
    cache_key = "compsearch:%s:%s" % (query.lower(), limit)
    hit = cache.get(cache_key)
    if hit is not None:
        return hit

    def one(path):
        try:
            d = _get(path, params={"name": query, "game": GAME,
                                   "offset": 0, "limit": limit})
            return _competition_rows(d.get("items", []))
        except FaceitError:
            return []

    with ThreadPoolExecutor(max_workers=2) as pool:
        champs, tours = list(pool.map(one, ("/search/championships", "/search/tournaments")))

    for c in champs:
        c["kind"] = c["kind"] or "championship"
    for t in tours:
        t["kind"] = t["kind"] or "tournament"

    merged = champs + tours
    cache.set(cache_key, merged, 10 * 60)
    return merged


def get_championship(cid):
    """One championship, with its final placements if it has any."""
    c = _get("/championships/" + cid)
    results = []
    try:
        r = _get("/championships/%s/results" % cid, params={"offset": 0, "limit": 30})
        for row in r.get("items", []):
            for place in (row.get("placements") or []):
                results.append({
                    "position": place.get("position"),
                    "name": (place.get("team") or {}).get("name") or place.get("nickname"),
                })
    except FaceitError:
        pass

    return {
        "id": cid,
        "kind": "championship",
        "name": c.get("name"),
        "description": c.get("description") or "",
        "avatar": c.get("avatar") or None,
        "cover": c.get("cover_image") or None,
        "region": c.get("region"),
        "status": c.get("status"),
        "starts_at": c.get("championship_start"),
        "subscriptions": c.get("current_subscriptions"),
        "slots": c.get("total_slots") or c.get("slots"),
        "organizer_id": c.get("organizer_id"),
        "faceit_url": (c.get("faceit_url") or "").replace("{lang}", "en") or None,
        "results": results[:16],
    }


def get_tournament(tid):
    """One tournament, plus its bracket if one has been drawn."""
    t = _get("/tournaments/" + tid)

    rounds = []
    try:
        b = _get("/tournaments/%s/brackets" % tid)
        for rnd in b.get("rounds") or []:
            matches = []
            for m in rnd.get("matches") or []:
                fac = m.get("factions") or {}
                score = (m.get("results") or {}).get("score") or {}

                def side(key):
                    f = fac.get(key) or {}
                    return {"name": f.get("name"), "score": score.get(key)}

                matches.append({
                    "a": side("faction1"),
                    "b": side("faction2"),
                    "status": m.get("status"),
                })
            rounds.append({"name": rnd.get("name") or rnd.get("label"), "matches": matches})
    except FaceitError:
        pass

    return {
        "id": tid,
        "kind": "tournament",
        "name": t.get("name"),
        "description": t.get("description") or "",
        "cover": t.get("cover_image") or t.get("featured_image") or None,
        "region": t.get("region"),
        "status": t.get("status"),
        "players": t.get("number_of_players"),
        "best_of": t.get("best_of"),
        "match_type": t.get("match_type"),
        "min_skill": t.get("min_skill"),
        "max_skill": t.get("max_skill"),
        "organizer_id": t.get("organizer_id"),
        "faceit_url": (t.get("faceit_url") or "").replace("{lang}", "en") or None,
        "rounds": rounds,
    }


def get_organizer(organizer_id):
    """An organizer plus everything they run."""
    o = _get("/organizers/" + organizer_id)

    def hubs_of():
        try:
            d = _get("/organizers/%s/hubs" % organizer_id, params={"offset": 0, "limit": 12})
            return [{"hub_id": h.get("hub_id"), "name": h.get("name"),
                     "avatar": h.get("avatar") or None,
                     "players": h.get("players_joined")}
                    for h in d.get("items", []) if h.get("hub_id")]
        except FaceitError:
            return []

    def comps_of(kind):
        try:
            d = _get("/organizers/%s/%s" % (organizer_id, kind),
                     params={"offset": 0, "limit": 12})
            return _competition_rows(d.get("items", []))
        except FaceitError:
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_hubs = pool.submit(hubs_of)
        f_champs = pool.submit(comps_of, "championships")
        f_tours = pool.submit(comps_of, "tournaments")
        hubs, champs, tours = f_hubs.result(), f_champs.result(), f_tours.result()

    return {
        "organizer_id": organizer_id,
        "name": o.get("name"),
        "description": o.get("description") or "",
        "avatar": o.get("avatar") or None,
        "cover": o.get("cover") or None,
        "followers": o.get("followers_count"),
        "faceit_url": (o.get("faceit_url") or "").replace("{lang}", "en") or None,
        "links": dict((k, o.get(k)) for k in ("website", "twitch", "twitter", "youtube") if o.get(k)),
        "hubs": hubs,
        "championships": champs,
        "tournaments": tours,
    }


def get_player_hubs(player_id):
    """FACEIT hubs the player belongs to."""
    try:
        data = _get(f"/players/{player_id}/hubs", params={"offset": 0, "limit": 20})
    except Exception:
        return []
    out = []
    for h in data.get("items", []):
        out.append({
            "name": h.get("name"),
            "game": h.get("game_id"),
            "players": h.get("players_joined"),
        })
    return out


def build_have_we_met(nick1, nick2, depth=500):
    """Matches two players share: together (same team) vs against (opposing).

    Walks up to `depth` recent matches of each player (FACEIT pages 100 at a
    time) and lists every shared match, newest first.
    """
    key = f"met:{nick1.lower()}:{nick2.lower()}:{depth}"
    hit = cache.get(key)
    if hit is not None:
        return hit

    def results_map(nick):
        p = get_player_by_nickname(nick)
        pid = p["player_id"]
        res = {}
        items = get_recent_match_stats(pid, total=depth)
        for it in items:
            s = it.get("stats", {})
            mid = s.get("Match Id") or s.get("Match ID")
            r = _to_int(s.get("Result"))
            if mid is not None and r is not None:
                res[mid] = {
                    "won": r,
                    "map": s.get("Map"),
                    "score": s.get("Score"),
                    "kills": _to_int(s.get("Kills")),
                    "deaths": _to_int(s.get("Deaths")),
                    "finished_at": _ts_seconds(s.get("Match Finished At")),
                }
        return p.get("nickname"), res, len(items)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1, f2 = pool.submit(results_map, nick1), pool.submit(results_map, nick2)
        n1, r1, c1 = f1.result()
        n2, r2, c2 = f2.result()
    common = set(r1) & set(r2)
    rows = []
    for mid in common:
        a, b = r1[mid], r2[mid]
        rows.append({
            "match_id": mid,
            "finished_at": a["finished_at"] or b["finished_at"],
            "map": a["map"],
            "score": a["score"],
            "together": a["won"] == b["won"],
            "p1_won": a["won"] == 1,
            "p1": f"{a['kills']}-{a['deaths']}" if a["kills"] is not None else None,
            "p2": f"{b['kills']}-{b['deaths']}" if b["kills"] is not None else None,
        })
    rows.sort(key=lambda r: -(r["finished_at"] or 0))
    together = [r for r in rows if r["together"]]
    against = [r for r in rows if not r["together"]]
    out = {
        "p1": n1, "p2": n2,
        "encounters": len(rows),
        "together": len(together),
        "against": len(against),
        "together_wins": sum(1 for r in together if r["p1_won"]),
        "p1_wins_against": sum(1 for r in against if r["p1_won"]),
        "checked": [c1, c2],
        "matches": rows[:60],
    }
    cache.set(key, out, 15 * 60)
    return out


def get_steam_info(steam_id):
    """Steam context (CS2 hours, VAC, profile). Needs STEAM_API_KEY. Cached 1h."""
    key = os.environ.get("STEAM_API_KEY", "")
    if not key or not steam_id:
        return None
    cache_key = f"steam:{steam_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    info = {"hours_cs2": None, "vac_banned": None, "vac_count": None,
            "game_ban_count": None, "economy_ban": None,
            "profile_url": None, "created": None, "persona": None,
            "avatar": None, "country": None}
    base = "https://api.steampowered.com"
    # Shares steam.py's GET helper so the STEAM_INSECURE corporate-proxy
    # escape hatch applies to these Web API calls too.
    from .steam import _get as steam_get
    try:
        r = steam_get(f"{base}/ISteamUser/GetPlayerSummaries/v2/",
                      params={"key": key, "steamids": steam_id}, timeout=10)
        players = r.json().get("response", {}).get("players", [])
        if players:
            p = players[0]
            info["persona"] = p.get("personaname")
            info["profile_url"] = p.get("profileurl")
            info["created"] = p.get("timecreated")
            info["avatar"] = p.get("avatarfull")
            info["country"] = p.get("loccountrycode")
    except (requests.RequestException, ValueError):
        pass
    try:
        r = steam_get(f"{base}/ISteamUser/GetPlayerBans/v1/",
                      params={"key": key, "steamids": steam_id}, timeout=10)
        arr = r.json().get("players", [])
        if arr:
            info["vac_banned"] = arr[0].get("VACBanned")
            info["vac_count"] = arr[0].get("NumberOfVACBans")
            # Same response, previously unread. A game ban is a developer-issued
            # ban (Valve Anti-Cheat is separate), and the two are shown as
            # separate lines everywhere, so they are read separately here.
            info["game_ban_count"] = arr[0].get("NumberOfGameBans")
            info["economy_ban"] = arr[0].get("EconomyBan")
    except (requests.RequestException, ValueError):
        pass
    try:
        r = steam_get(f"{base}/IPlayerService/GetOwnedGames/v1/",
                      params={"key": key, "steamid": steam_id,
                              "include_played_free_games": 1,
                              "appids_filter[0]": 730}, timeout=10)
        games = r.json().get("response", {}).get("games", [])
        for g in games:
            if g.get("appid") == 730:
                info["hours_cs2"] = round(g.get("playtime_forever", 0) / 60)
                break
    except (requests.RequestException, ValueError):
        pass

    cache.set(cache_key, info, 3600)
    return info


def _player_won(match, player_nickname):
    """True if the player's faction won this history match, else False/None."""
    teams = match.get("teams", {})
    winner = (match.get("results", {}) or {}).get("winner")
    for side, t in teams.items():
        names = [p.get("nickname") for p in t.get("players", [])]
        if player_nickname in names:
            return winner == side if winner else None
    return None


def build_hltv_stats(items, n=30):
    """
    HLTV-style performance over the last `n` matches.
    NOTE: a true HLTV Rating 2.0 needs per-round data (KAST, impact) that the
    FACEIT API does not expose, so the rating here is an APPROXIMATION derived
    from per-match kills/deaths/assists/ADR. Labelled 'approx' in the UI.
    """
    items = items[:n]
    kpr_l, dpr_l, apr_l, adr_l, hs_l, kd_l = [], [], [], [], [], []

    for it in items:
        s = it.get("stats", {})
        try:
            kills = float(s.get("Kills"))
            deaths = float(s.get("Deaths"))
            kpr = float(s.get("K/R Ratio"))
        except (TypeError, ValueError):
            continue
        if kpr <= 0:
            continue

        # Rounds: the published field first, the division only as a fallback.
        #
        # This used to always compute kills / K/R. FACEIT reports K/R rounded to
        # two decimals, so that division inherits the rounding — 20 kills at a
        # true 0.833 comes back as 0.83 and yields 24.1 rounds instead of 24.
        # Small, but DPR and APR are both divided by it, and KAST, Impact and
        # the rating are all built on those, so the error propagates into every
        # figure on the panel. `Rounds` is in the same stats block, exact.
        rounds = None
        try:
            rounds = float(s.get("Rounds"))
        except (TypeError, ValueError):
            rounds = None
        if not rounds or rounds <= 0:
            rounds = kills / kpr
        if rounds <= 0:
            continue
        kpr_l.append(kpr)
        dpr_l.append(deaths / rounds)
        try:
            apr_l.append(float(s.get("Assists", 0)) / rounds)
        except (TypeError, ValueError):
            pass
        for key, lst in (("ADR", adr_l), ("Average Damage per Round", adr_l)):
            v = s.get(key)
            if v is not None:
                try:
                    lst.append(float(v)); break
                except (TypeError, ValueError):
                    pass
        try:
            hs_l.append(float(s.get("Headshots %")))
        except (TypeError, ValueError):
            pass
        try:
            kd_l.append(float(s.get("K/D Ratio")))
        except (TypeError, ValueError):
            pass

    if not kpr_l:
        return None

    def avg(lst):
        return sum(lst) / len(lst) if lst else 0.0

    kpr, dpr, apr, adr = avg(kpr_l), avg(dpr_l), avg(apr_l), avg(adr_l)
    hs, kd = avg(hs_l), avg(kd_l)

    # Estimate KAST (no round data) from kill output + survival.
    kast = max(0.0, min(100.0, (1 - dpr) * 100 * 0.55 + kpr * 100 * 0.45))
    impact = 2.13 * kpr + 0.42 * apr - 0.41
    rating = (
        0.0073 * kast + 0.3591 * kpr - 0.5329 * dpr
        + 0.2372 * impact + 0.0032 * adr + 0.1587
    )

    # faceitperf-style aggregate adds Firepower (round-weighted over the same n).
    from . import performance as _perf
    agg = _perf.aggregate_performance(items)

    return {
        "matches": len(kpr_l),
        "rating": round(max(0, rating), 2),
        "kpr": round(kpr, 2),
        "dpr": round(dpr, 2),
        "apr": round(apr, 2),
        "adr": round(adr, 0),
        "kast": round(kast, 0),
        "impact": round(max(0, impact), 2),
        "hs": round(hs, 0),
        "kd": round(kd, 2),
        "firepower": agg["firepower"] if agg else None,
    }


def build_elo_extremes(elo_history):
    """Highest / lowest / average ELO from the (approx) ELO history."""
    elos = [p["elo"] for p in elo_history if p.get("elo") is not None]
    if not elos:
        return None
    return {
        "high": max(elos),
        "low": min(elos),
        "avg": round(sum(elos) / len(elos)),
    }


def build_activity(items, days=90):
    """Matches-per-day for the last `days` days (for a contribution heatmap)."""
    from datetime import datetime, timezone, timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    counts = {}
    for it in items:
        s = it.get("stats", {})
        ts = _ts_seconds(s.get("Match Finished At") or s.get("Updated At") or s.get("Created At"))
        if ts is None:
            continue
        d = datetime.fromtimestamp(ts, tz=timezone.utc)
        if d < cutoff:
            continue
        key = d.strftime("%Y-%m-%d")
        counts[key] = counts.get(key, 0) + 1
    return [{"date": k, "count": v} for k, v in sorted(counts.items())]


def _build_insights(recent_all, history_all, player, player_id, current_elo, snapshots, total, game_history):
    from . import insights
    try:
        csgo = 0
        for g in (game_history or {}).get("games", []) if isinstance(game_history, dict) else (game_history or []):
            if (g.get("game") or g.get("id")) == LEGACY_GAME:
                csgo = g.get("matches") or 0
        out = insights.build(
            recent_all, history_all, player_id, current_elo, snapshots,
            {"level": (player.get("games", {}).get(GAME, {}) or {}).get("skill_level"),
             "total_matches": total, "csgo_matches": csgo, "verified": player.get("verified")},
        )
    except Exception:
        logger.exception("insights build failed for %s", player_id)
        return None
    rep = out.get("season_report")
    try:
        from .models import SeasonSnapshot
        stored = SeasonSnapshot.objects.filter(player_id=player_id, season=insights.REPORT_SEASON).first()
        if rep and rep.get("matches"):
            if stored and (stored.data or {}).get("matches", 0) > rep["matches"] and rep.get("ended"):
                out["season_report"] = stored.data
            else:
                SeasonSnapshot.objects.update_or_create(
                    player_id=player_id, season=insights.REPORT_SEASON,
                    defaults={"nickname": player.get("nickname") or "", "data": rep},
                )
        elif stored:
            out["season_report"] = stored.data
    except Exception:
        logger.warning("could not store season snapshot for %s", player_id, exc_info=True)
    return out


def build_player_summary(nickname):
    """
    Aggregate everything the frontend needs into a single dict:
    profile + lifetime stats + match history + ELO history + maps + ranking + bans.
    Result is cached for CACHE_TTL seconds.
    """
    from . import privacy
    privacy.check(nickname=nickname)
    cache_key = f"summary:{nickname.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        privacy.check(player_id=cached.get("player_id"))
        return cached

    player = get_player_by_nickname(nickname)
    player_id = player["player_id"]

    cs2 = player.get("games", {}).get(GAME, {})
    current_elo = cs2.get("faceit_elo")
    region = cs2.get("region")
    steam_id = cs2.get("game_player_id")
    privacy.check(player_id=player_id, steamid=steam_id, nickname=player.get("nickname"))

    # Everything below needs only player_id / region / steam_id, so fetch it in
    # parallel instead of paying ~10 round-trips back to back. None of these
    # touch the ORM, so no per-thread DB connections are opened. A failing call
    # still raises out of .result(), same as when these ran sequentially.
    # One worker per submitted call, plus headroom. These are all I/O-bound and
    # spend their lives waiting on FACEIT, so a thread costs nothing; sizing
    # the pool below the number of tasks just makes the last one queue behind
    # a call that takes three round-trips.
    with ThreadPoolExecutor(max_workers=16) as pool:
        f_stats = pool.submit(get_player_stats, player_id)
        # 250 rather than 30, to match the stats window: the hub breakdown
        # joins these two on match id, and a stat with no history row beside it
        # can't be attributed to a competition. Costs two extra calls, run in
        # this same pool. Every existing consumer still reads history[:30] —
        # widening their window would quietly change teammate and nemesis
        # thresholds that were tuned against thirty matches.
        f_history = pool.submit(get_recent_history, player_id, total=250)
        f_recent = pool.submit(get_recent_match_stats, player_id, total=250)
        f_ranking = pool.submit(get_player_ranking, player_id, region)
        # Same ladder, filtered to the player's own country. FACEIT has no
        # worldwide table — the "global" ranking in its docs is this region
        # one — so the honest pair to show is region and country, not
        # world and country.
        f_ranking_country = pool.submit(
            get_player_ranking, player_id, region, player.get("country")
        )
        f_bans = pool.submit(get_player_bans, player_id)
        f_hubs = pool.submit(get_player_hubs, player_id)
        # Rides along in the same pool, so it costs no wall clock, and the
        # header badges and the Overview section both read one result instead
        # of asking twice. Cached 30 minutes; most accounts have no teams.
        f_teams = pool.submit(get_player_teams, player_id)
        f_steam = pool.submit(get_steam_info, steam_id)
        # One call, two fields: the Twitch channel and the account's creation
        # date. Both come from the same internal endpoint, so asking twice
        # would be two round-trips for one response.
        f_internal = pool.submit(get_internal_profile, player.get("nickname"))
        f_cosmetics = pool.submit(get_cosmetics, player_id)
        f_tone = pool.submit(cover_tone, player.get("cover_featured_image") or player.get("cover_image"))

        stats = f_stats.result()
        history_all = f_history.result()
        # Everything downstream of `history` was written and tuned against the
        # last 30, so that is what it keeps getting. `history_all` is used only
        # where the wider window is the point.
        history = history_all[:30]
        recent_all = f_recent.result()
        ranking = f_ranking.result()
        ranking_country = f_ranking_country.result()
        bans = f_bans.result()
        hubs = f_hubs.result()
        teams = f_teams.result()
        steam = f_steam.result()
        internal = f_internal.result() or {}
        twitch = internal.get("twitch")
        cosmetics = f_cosmetics.result()
        cover_tone_value = f_tone.result()

    # The first page of recent_all is the same data a separate
    # get_match_stats(limit=50) would return, so slice it instead of re-asking.
    match_items = recent_all[:50]

    lifetime = stats.get("lifetime", {})
    map_stats = extract_map_stats(stats)
    seg_totals = segment_totals(stats)
    game_history = build_game_history(player, player_id)
    total_matches = sum(
        g["matches"] for g in game_history if g.get("matches")
    ) or None

    elo_history = build_elo_history(player_id, current_elo, items=match_items)
    session_info = build_sessions_and_streak(player_id, items=match_items)
    form_trend = build_form_and_trend(match_items)
    best_teammates = build_best_teammates(history, player.get("nickname"), player_id=player_id)
    teammates_full = build_best_teammates(history, player.get("nickname"), top=25, min_games=2, player_id=player_id)
    nemeses = build_nemeses(history, player.get("nickname"), player_id=player_id)
    # Newest first, by `finished_at` — the same field the list prints.
    #
    # FACEIT returns history ordered by start time, and the two orders differ:
    # a match that starts earlier can finish later, and an abandoned one keeps
    # a finish stamp from whenever an admin closed it. One on this profile
    # started 3.9 days ago and was closed 11 hours ago, 85 hours apart.
    #
    # Sort on `finished_at` and not on `started_at`, even though the latter is
    # closer to "when was this played". The column renders
    # relTime(finished_at), so sorting by anything else puts a row reading
    # "11h ago" between "4d ago" and "8d ago" — the list has to be ordered by
    # the number it shows, or it reads as broken no matter which field is
    # philosophically righter. If that display ever changes, this changes with
    # it; the two are one decision, not two.
    #
    # Sorted on a copy: `history` is also what the teammate and nemesis
    # builders walk, and they have no business being reordered from here.
    recent_history = sorted(
        history,
        key=lambda m: (m.get("finished_at") or m.get("started_at") or 0),
        reverse=True,
    )[:10]

    nicknames = []
    recent_avg = build_recent_averages(match_items, n=30)
    hltv = build_hltv_stats(match_items, n=30)
    elo_extremes = build_elo_extremes(elo_history)
    activity = build_activity(recent_all)
    multikills = build_multikills(match_items)
    # Per-match estimated rating, keyed by match id, so the collapsed match list
    # can show a rating without expanding each row.
    from . import performance as _perf
    perf_by_match = {}
    line_by_match = {}
    for _it in match_items:
        _s = _it.get("stats", {})
        _mid = _s.get("Match Id") or _it.get("match_id")
        if _mid:
            _p = _perf.match_performance(_s)
            if _p:
                perf_by_match[_mid] = _p["rating"]
            # The history endpoint knows who played; only this one knows how it
            # went. Joined on match id so a row can show both.
            line_by_match[_mid] = match_line(_s, _p)
    # distinct maps in recent matches (for the filter dropdown)
    maps_played = sorted({
        it.get("stats", {}).get("Map")
        for it in match_items
        if it.get("stats", {}).get("Map")
    })

    # Remember this player for the daily ELO snapshot cron, and pull any
    # real snapshots we've already collected.
    elo_snapshots = []
    try:
        from django.utils import timezone
        from .models import TrackedPlayer, EloSnapshot, NicknameHistory
        TrackedPlayer.objects.update_or_create(
            player_id=player_id,
            defaults={"nickname": player.get("nickname")},
        )
        if player.get("nickname"):
            NicknameHistory.objects.get_or_create(
                player_id=player_id, nickname=player.get("nickname")
            )
        nicknames = [
            {"nickname": n.nickname, "first_seen": n.first_seen.isoformat()}
            for n in NicknameHistory.objects.filter(player_id=player_id).order_by("first_seen")
        ]
        elo_snapshots = [
            {"date": s.date.isoformat(), "elo": s.elo}
            for s in EloSnapshot.objects.filter(player_id=player_id).order_by("date")
        ]
    except Exception:
        logger.warning("could not record tracked player %s", player_id, exc_info=True)

    from . import allstar as _allstar
    from . import badges as _badges
    from . import skills as _skills
    result = {
        "player_id": player_id,
        "nickname": player.get("nickname"),
        "allstar_enabled": _allstar.is_configured(),
        "avatar": player.get("avatar"),
        # FACEIT lets players set a profile banner. The Data API exposes it as
        # cover_image, with cover_featured_image as the (rarer) editorial one.
        # Both are often "" rather than absent, so normalise to None.
        "cover": player.get("cover_featured_image") or player.get("cover_image") or None,
        "cover_tone": cover_tone_value,
        # The API hands back faceit_url with a literal "{lang}" placeholder,
        # so it 404s if passed through untouched.
        "faceit_url": (player.get("faceit_url") or "").replace("{lang}", "en") or None,
        "country": player.get("country"),
        "region": region,
        "elo": current_elo,
        "skill_level": cs2.get("skill_level"),
        "verified": player.get("verified", False),
        # When the FACEIT account was made. Not in the Data API at all — it
        # rides along on the same internal call as the Twitch handle. Sent as
        # the raw ISO instant and aged on the client, so a cached profile can't
        # serve a stale "13 years" the day after a birthday.
        "created_at": internal.get("created_at"),
        "steam_id": steam_id,
        "memberships": player.get("memberships", []),
        "cosmetics": cosmetics,
        "badges": _badges.from_tags(internal.get("tags"), cs2.get("skill_level")),
        # Linked third-party accounts, from two different places because FACEIT
        # splits them: `steam` comes from the public API, `twitch` only exists
        # on the internal one (see get_internal_profile). Merged into one map so
        # the frontend reads `platforms.twitch` without knowing or caring that
        # the two halves travelled different roads.
        "platforms": _merge_platforms(player.get("platforms"), twitch),
        "ranking": ranking,
        # Position among players from the same country on that same ladder.
        "ranking_country": ranking_country,
        # "Better than 93.4% of EU". Cache-only: if the region population has
        # never been measured, this is simply absent rather than making the
        # profile wait on twenty-two ranking requests.
        "percentile": build_percentile(ranking, get_region_population(region)),
        "bans": bans,
        "streak": session_info["streak"],
        "last_session": session_info["last_session"],
        "form": form_trend["form"],
        "kd_trend": form_trend["kd_trend"],
        "recent_avg": recent_avg,
        "hltv": hltv,
        "elo_extremes": elo_extremes,
        "activity": activity,
        "multikills": multikills,
        "maps_played": maps_played,
        "best_teammates": best_teammates,
        "teammates_full": teammates_full,
        "nemeses": nemeses,
        "hubs": hubs,
        "teams": teams,
        "steam": steam,
        "nicknames": nicknames,
        "elo_history": elo_history,
        "elo_snapshots": elo_snapshots,
        "map_stats": map_stats,
        "stats": {
            # From the segments, not lifetime.Matches — see segment_totals for
            # the measurements. Win rate rides along from the same source so
            # the two numbers describe the same set of games; taking one from
            # each would put a CS2 match count beside a CS2+CS:GO win rate.
            "matches": (seg_totals or {}).get("matches") or lifetime.get("Matches"),
            "wins": (seg_totals or {}).get("wins"),
            "losses": (seg_totals or {}).get("losses"),
            "win_rate": (seg_totals or {}).get("win_rate") or lifetime.get("Win Rate %"),
            "avg_kd": lifetime.get("Average K/D Ratio"),
            "avg_kr": lifetime.get("Average K/R Ratio"),
            "avg_hs": lifetime.get("Average Headshots %"),
            "adr": lifetime.get("ADR") or lifetime.get("Average Damage per Round"),
            "total_kills": lifetime.get("Total Kills with extended stats")
            or lifetime.get("Total Kills"),
            # Deliberately NOT forwarding "Total Headshots": FACEIT returns a
            # number there that exceeds the player's total kills (177k headshots
            # against 24k kills on the account this was checked with), so it is
            # a sum of per-match percentages, not a count. The honest headshot
            # figure is avg_hs above.
            "longest_win_streak": lifetime.get("Longest Win Streak"),
            "current_win_streak": lifetime.get("Current Win Streak"),
            # CS2-era fields. Accounts that stopped playing before FACEIT
            # started recording them simply have nothing here, which is why
            # every consumer treats a missing key as "unknown" and not as zero.
            "entry_rate": lifetime.get("Entry Rate"),
            "entry_success": lifetime.get("Entry Success Rate"),
            "total_entry_count": lifetime.get("Total Entry Count"),
            "total_entry_wins": lifetime.get("Total Entry Wins"),
            "clutch_1v1": lifetime.get("1v1 Win Rate"),
            "clutch_1v2": lifetime.get("1v2 Win Rate"),
            "total_1v1_count": lifetime.get("Total 1v1 Count"),
            "total_1v1_wins": lifetime.get("Total 1v1 Wins"),
            "total_1v2_count": lifetime.get("Total 1v2 Count"),
            "total_1v2_wins": lifetime.get("Total 1v2 Wins"),
            "util_damage_per_round": lifetime.get("Utility Damage per Round"),
            "util_success": lifetime.get("Utility Success Rate"),
            "flash_success": lifetime.get("Flash Success Rate"),
            "flashes_per_round": lifetime.get("Flashes per Round"),
            "enemies_flashed_per_round": lifetime.get("Enemies Flashed per Round"),
            "sniper_kill_rate": lifetime.get("Sniper Kill Rate"),
        },
        # Five 0-100 ratings from the block above. None when the account
        # predates every stat they're built from.
        "skills": _skills.build_skill_profile(lifetime, recent_avg),
        # The same entry/clutch/utility questions as the lifetime block above,
        # asked of the last 30 matches instead of the whole career. Sums of
        # FACEIT's own per-match counts — no model, nothing estimated. The
        # point is the comparison: a career entry rate of 34% against 12% over
        # the last thirty is a player who changed roles, and the lifetime
        # figure alone will never say so.
        "recent_roles": build_recent_roles(match_items),
        # Career bests, from `recent_all` rather than `match_items`: the whole
        # point is the long tail, and match_items is the first 50 of it.
        "highlights": build_highlights(recent_all),
        "insights": _build_insights(recent_all, history_all, player, player_id, current_elo,
                                    elo_snapshots, total_matches, game_history),
        # Both Counter-Strike titles the account played. CS:GO is still served
        # by the API, so a veteran's full record is available — see
        # build_game_history.
        # Costs nothing: an open match is the newest entry of the history this
        # profile already pulled. No CS2 tracker shows this today.
        "live": find_live_match(history_all[:3]),
        "game_history": game_history,
        # Every Counter-Strike match on the account, both titles. The
        # header answers "who is this account", the tabs answer "how do
        # they play CS2" — so the total belongs up there and the
        # per-game split belongs in the sidebar panel.
        "total_matches": total_matches,
        # Where the numbers came from: ranked matchmaking against the hubs and
        # championships, side by side, over the same 250 matches.
        "competitions": build_competition_stats(history_all, recent_all),
        # The long scannable list, paginated and filtered on the client. Flat
        # rows, no teams — `recent_matches` above is the expandable one.
        "all_matches": build_full_matches(history_all, recent_all),
        # Every name this account has played under, reconstructed from the
        # match rosters. Separate from `nicknames` below, which is only what
        # this site has observed since the player was first searched here.
        "nickname_history": build_nickname_history(
            history_all, player_id, player.get("nickname")
        ),
        # When this payload was actually assembled. Written before the cache
        # write, so a cached hit reports when the data was FETCHED, not when it
        # was served — which is the whole point of showing it. Without this the
        # refresh button would be a button with nothing to say.
        "fetched_at": int(time.time()),
        "fetched_at_iso": _now_iso(),
        "recent_matches": [
            {
                "match_id": m.get("match_id"),
                "started_at": m.get("started_at"),
                "finished_at": m.get("finished_at"),
                "competition": m.get("competition_name"),
                "won": _player_won(m, player.get("nickname")),
                "rating": perf_by_match.get(m.get("match_id")),
                **(line_by_match.get(m.get("match_id")) or {}),
                "teams": {
                    side: {
                        "nickname": t.get("nickname"),
                        "players": [p.get("nickname") for p in t.get("players", [])],
                    }
                    for side, t in m.get("teams", {}).items()
                },
            }
            for m in recent_history
        ],
    }

    cache.set(cache_key, result, CACHE_TTL)
    return result
