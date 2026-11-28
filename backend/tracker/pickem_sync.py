import os
import re

import requests

from . import useragent
from .models import PickemEvent, PickemStage, PickemTeam

LPDB = "https://api.liquipedia.net/api/v3/match"
EVENT_PAGES = {"singapore-2026": "PGL/2026/Singapore"}
DROP = {"team", "esports", "esport", "gaming", "clan", "club", "gg"}


def norm(name):
    words = re.findall(r"[a-z0-9]+", (name or "").lower())
    core = [w for w in words if w not in DROP] or words
    return "".join(core)


def match_team(name, teams):
    n = norm(name)
    for t in teams:
        if norm(t.name) == n:
            return t
    for t in teams:
        tn = norm(t.name)
        if tn and n and (tn.startswith(n) or n.startswith(tn)):
            return t
    return None


def stage_page(stage):
    base = EVENT_PAGES.get(stage.event.slug)
    return f"{base}/Stage_{stage.order}" if base else None


def fetch_matches(page):
    key = os.environ.get("LIQUIPEDIA_API_KEY", "")
    if not key:
        raise RuntimeError("LIQUIPEDIA_API_KEY is not set")
    headers = dict(useragent.HEADERS)
    headers["Authorization"] = f"Apikey {key}"
    r = requests.get(LPDB, headers=headers, timeout=20, params={
        "wiki": "counterstrike",
        "conditions": f"[[pagename::{page}]]",
        "query": "match2id,match2opponents,winner,finished,date",
        "order": "date ASC",
        "limit": 200,
    })
    if r.status_code != 200:
        raise RuntimeError(f"Liquipedia answered {r.status_code}: {r.text[:200]}")
    out = []
    for m in r.json().get("result") or []:
        opps = m.get("match2opponents") or []
        if len(opps) != 2:
            continue
        names = [(o.get("name") or o.get("template") or "").strip() for o in opps]
        if not all(names) or any(n.upper() == "TBD" for n in names):
            continue
        w = str(m.get("winner") or "")
        out.append({
            "id": m.get("match2id"),
            "a": names[0],
            "b": names[1],
            "winner": names[0] if w == "1" else names[1] if w == "2" else None,
            "finished": str(m.get("finished")) in ("1", "True", "true"),
            "date": m.get("date") or "",
        })
    out.sort(key=lambda x: (x["date"], x["id"] or ""))
    return out


def first_round(matches):
    seen, r1 = set(), []
    for m in matches:
        if m["a"] in seen or m["b"] in seen:
            break
        r1.append(m)
        seen.update((m["a"], m["b"]))
    return r1


def outcome(w, l):
    if w >= 3:
        return "30" if l == 0 else "adv"
    if l >= 3:
        return "03" if w == 0 else "elim"
    return ""


def apply_records(stage, records):
    log = []
    teams = list(stage.teams.all())
    for name, (w, l) in records.items():
        t = match_team(name, teams)
        if not t:
            log.append(f"  ? no team on the site matches '{name}'")
            continue
        res = outcome(w, l)
        if (t.wins, t.losses, t.result) != (w, l, res):
            t.wins, t.losses, t.result = w, l, res
            t.save(update_fields=["wins", "losses", "result"])
            log.append(f"  {t.name}: {w}-{l} {res or '(in progress)'}")
    return log


def sync_stage(stage, create=True, page=None):
    page = page or stage_page(stage)
    if not page:
        return [f"{stage}: no Liquipedia page known for event '{stage.event.slug}'"]
    matches = fetch_matches(page)
    log = [f"{stage} ← {page}: {len(matches)} matches"]
    if not matches:
        return log
    if create and not stage.teams.exists():
        r1 = first_round(matches)
        if len(r1) * 2 == 16:
            for i, m in enumerate(r1):
                PickemTeam.objects.create(stage=stage, name=m["a"], seed=i + 1)
                PickemTeam.objects.create(stage=stage, name=m["b"], seed=i + 1 + len(r1))
            log.append(f"  created {len(r1) * 2} teams from the round 1 pairings")
        else:
            log.append(f"  round 1 not drawn yet ({len(r1)} matches found)")
            return log
    rec = {}
    for m in matches:
        for n in (m["a"], m["b"]):
            rec.setdefault(n, [0, 0])
        if m["finished"] and m["winner"]:
            loser = m["b"] if m["winner"] == m["a"] else m["a"]
            rec[m["winner"]][0] += 1
            rec[loser][1] += 1
    log += apply_records(stage, {k: tuple(v) for k, v in rec.items()})
    return log


def sync_event(slug=None, create=True):
    qs = PickemEvent.objects.filter(active=True)
    if slug:
        qs = qs.filter(slug=slug)
    log = []
    for ev in qs:
        for st in PickemStage.objects.filter(event=ev).order_by("order"):
            try:
                log += sync_stage(st, create=create)
            except Exception as exc:
                log.append(f"{st}: {exc}")
    return log


def parse_manual(text):
    out = {}
    for part in re.split(r"[,\n;]+", text or ""):
        m = re.match(r"\s*(.+?)\s*[=:]\s*(\d)\s*-\s*(\d)\s*$", part)
        if m:
            out[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return out
