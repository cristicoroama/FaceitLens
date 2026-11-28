import re
import time

import requests
from django.core.cache import cache

from . import faceit, useragent
from .models import ProPlayer

API = "https://liquipedia.net/counterstrike/api.php"
WIKI = "https://liquipedia.net/counterstrike/"
INDEX_KEY = "pros:index:v1"
DELAY = 2.2
TEAMS = [
    "Team Vitality", "Team Spirit", "MOUZ", "Team Falcons", "Natus Vincere", "FaZe Clan", "G2 Esports",
    "The MongolZ", "Aurora Gaming", "Astralis", "Team Liquid", "FURIA Esports", "Heroic", "Ninjas in Pyjamas",
    "Eternal Fire", "Virtus.pro", "3DMAX", "paiN Gaming", "MIBR", "GamerLegion", "PARIVISION", "B8",
    "BC.Game Esports", "BetBoom Team", "Complexity Gaming", "FlyQuest", "Lynn Vision Gaming", "TYLOO",
    "Imperial Esports", "100 Thieves", "M80", "Wildcard Gaming", "9z Team", "FUT Esports", "Nemiga Gaming",
    "ENCE", "Fnatic", "Monte", "SAW", "Legacy", "HOTU", "Passion UA", "Sangal Esports", "Rare Atom",
]
STAFF = ("coach", "analyst", "manager", "director", "substitute coach", "staff")


def index():
    hit = cache.get(INDEX_KEY)
    if hit is not None:
        return hit
    by_id, by_nick = {}, {}
    for p in ProPlayer.objects.filter(active=True):
        row = {"name": p.name, "team": p.team or None,
               "liquipedia": f"{WIKI}{p.liquipedia.replace(' ', '_')}" if p.liquipedia else None}
        if p.faceit_player_id:
            by_id[p.faceit_player_id] = row
        if p.faceit_nickname:
            by_nick[p.faceit_nickname.lower()] = row
    hit = {"id": by_id, "nick": by_nick}
    cache.set(INDEX_KEY, hit, 30 * 60)
    return hit


def refresh():
    cache.delete(INDEX_KEY)


def lookup(player_id=None, nickname=None):
    try:
        idx = index()
    except Exception:
        return None
    if player_id and player_id in idx["id"]:
        return idx["id"][player_id]
    if nickname:
        return idx["nick"].get(nickname.lower())
    return None


def _templates(text, names):
    wanted = {n.lower().replace(" ", "") for n in names}
    out = []
    i = 0
    n = len(text)
    while True:
        i = text.find("{{", i)
        if i < 0:
            return out
        depth, j = 0, i
        while j < n - 1:
            if text.startswith("{{", j):
                depth += 1
                j += 2
            elif text.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        body = text[i + 2:j - 2]
        head = body.split("|", 1)[0].strip().lower().replace(" ", "").replace("_", "")
        if head in wanted:
            out.append(_params(body))
            i = j
        else:
            i += 2


def _params(body):
    parts, buf, depth = [], [], 0
    k = 0
    while k < len(body):
        two = body[k:k + 2]
        if two in ("{{", "[["):
            depth += 1
            buf.append(two)
            k += 2
            continue
        if two in ("}}", "]]"):
            depth -= 1
            buf.append(two)
            k += 2
            continue
        ch = body[k]
        if ch == "|" and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        k += 1
    parts.append("".join(buf))
    out = {}
    for p in parts[1:]:
        if "=" in p:
            key, val = p.split("=", 1)
            out[key.strip().lower()] = val.strip()
    return out


def _clean(v):
    v = re.sub(r"<!--.*?-->", "", v or "", flags=re.S)
    v = re.sub(r"<ref.*?(/>|</ref>)", "", v, flags=re.S)
    v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", v)
    return v.strip()


def _faceit_nick(v):
    v = _clean(v)
    if not v:
        return ""
    m = re.search(r"faceit\.com/[a-z-]*/?players?/([^/?#\s]+)", v, re.I)
    return (m.group(1) if m else v.split("/")[-1]).strip()


def _fetch(titles, log):
    pages = {}
    redirects = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        r = requests.get(API, headers=useragent.headers(**{"Accept-Encoding": "gzip"}), timeout=30, params={
            "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
            "titles": "|".join(chunk), "redirects": 1, "format": "json", "formatversion": 2,
        })
        time.sleep(DELAY)
        if r.status_code != 200:
            log.append(f"  Liquipedia answered {r.status_code}")
            continue
        q = r.json().get("query") or {}
        for m in q.get("normalized") or []:
            redirects[m["from"]] = m["to"]
        for m in q.get("redirects") or []:
            redirects[m["from"]] = m["to"]
        for p in q.get("pages") or []:
            revs = p.get("revisions") or []
            if revs:
                pages[p["title"]] = (revs[0].get("slots") or {}).get("main", {}).get("content", "")
    return pages, redirects


def _resolve(title, redirects):
    seen = 0
    while title in redirects and seen < 5:
        title = redirects[title]
        seen += 1
    return title


def _roster(text):
    out = []
    for p in _templates(text, ["SquadPlayer", "Squad Player"]):
        if _clean(p.get("leavedate")) or _clean(p.get("inactivedate")):
            continue
        role = (_clean(p.get("role")) + " " + _clean(p.get("position"))).lower()
        if any(s in role for s in STAFF):
            continue
        link = _clean(p.get("link")) or _clean(p.get("id"))
        if link:
            out.append(link)
    return out


def team_names():
    names = list(TEAMS)
    try:
        from .models import PickemTeam
        names += list(PickemTeam.objects.values_list("name", flat=True).distinct())
    except Exception:
        pass
    return list(dict.fromkeys(n.strip() for n in names if n and n.strip()))


def sync(teams=None, dry=False, resolve_ids=True):
    log = []
    teams = teams or team_names()
    team_pages, redirects = _fetch(teams, log)
    log.append(f"{len(team_pages)}/{len(teams)} team pages read")
    candidates = {}
    for title, text in team_pages.items():
        for link in _roster(text):
            candidates.setdefault(link, title)
    known = list(ProPlayer.objects.filter(locked=False).exclude(liquipedia="").values_list("liquipedia", flat=True))
    titles = list(dict.fromkeys(list(candidates) + known))
    player_pages, pred = _fetch(titles, log)
    log.append(f"{len(player_pages)} player pages read")
    by_page = {}
    for t in titles:
        by_page[_resolve(t, pred)] = t
    changed = 0
    for title, text in player_pages.items():
        boxes = _templates(text, ["Infobox player"])
        if not boxes:
            continue
        box = boxes[0]
        nick = _faceit_nick(box.get("faceit"))
        if not nick:
            continue
        name = _clean(box.get("id")) or title
        status = _clean(box.get("status")).lower()
        src = by_page.get(title)
        team = _clean(box.get("team")) or (candidates.get(src) if src else "") or ""
        if status in ("retired", "inactive") and not candidates.get(src):
            team = ""
        pid = ""
        if resolve_ids:
            try:
                pid = faceit.get_player_by_nickname(nick).get("player_id") or ""
            except faceit.FaceitError:
                pid = ""
        row = (ProPlayer.objects.filter(faceit_player_id=pid).first() if pid else None) \
            or ProPlayer.objects.filter(faceit_nickname__iexact=nick).first() \
            or ProPlayer.objects.filter(liquipedia=title).first()
        if row and row.locked:
            continue
        new = {"name": name, "faceit_nickname": nick, "team": team, "liquipedia": title, "active": True}
        if pid:
            new["faceit_player_id"] = pid
        if row and all(getattr(row, k) == v for k, v in new.items()):
            continue
        changed += 1
        log.append(f"  {name}: {nick} → {team or '(no team)'}")
        if dry:
            continue
        if row:
            for k, v in new.items():
                setattr(row, k, v)
            row.save()
        else:
            ProPlayer.objects.create(**new)
    log.append(f"{changed} players updated{' (dry run)' if dry else ''}")
    if not dry:
        refresh()
    return log
