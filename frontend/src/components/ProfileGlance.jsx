import { useId } from "react";
import { MapThumb, MapIcon, mapLabel } from "../map-art.jsx";
import { tier } from "../rating-scale.js";
import { aboutText } from "../../lib/about.js";
import "../styles/profile-v2.css";

const DAY = 86400;
const SESSION_GAP = 3 * 3600;
const ELO_PER_MATCH = 25;

function toSec(v) {
  if (v == null) return null;
  if (typeof v === "number") return v > 1e12 ? Math.floor(v / 1000) : v;
  const t = Date.parse(v);
  return Number.isFinite(t) ? Math.floor(t / 1000) : null;
}

export function eloWindow(player, days = 30) {
  const snaps = (player.elo_snapshots || []).map((s) => ({ t: toSec(s.date), elo: s.elo }));
  const hist = (player.elo_history || []).map((h) => ({ t: toSec(h.date), elo: h.elo }));
  const src = snaps.length >= 2 ? snaps : hist;
  const pts = src.filter((p) => p.t && Number.isFinite(p.elo)).sort((a, b) => a.t - b.t);
  if (player.elo != null && pts.length) pts.push({ t: Math.floor(Date.now() / 1000), elo: player.elo });
  const cut = Math.floor(Date.now() / 1000) - days * DAY;
  let win = pts.filter((p) => p.t >= cut);
  if (win.length < 2) win = pts.slice(-20);
  return win;
}

export function Sparkline({ points, width = 170, height = 40, tone }) {
  const uid = useId().replace(/:/g, "");
  if (!points || points.length < 2) return null;
  const vals = points.map((p) => p.elo);
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const span = max - min || 1;
  const xy = points.map((p, i) => [
    (i / (points.length - 1)) * width,
    height - 3 - ((p.elo - min) / span) * (height - 6),
  ]);
  const line = xy.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const area = `0,${height} ${line} ${width},${height}`;
  const color = tone === "neg" ? "var(--loss)" : "var(--win)";
  return (
    <svg className="pg-spark" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient id={`sg${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.35" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={area} fill={`url(#sg${uid})`} />
      <polyline points={line} fill="none" stroke={color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function EloTrend({ player, lang }) {
  const pts = eloWindow(player, 30);
  if (pts.length < 2) return null;
  const delta = pts[pts.length - 1].elo - pts[0].elo;
  const peak = Math.max(...pts.map((p) => p.elo));
  const tone = delta < 0 ? "neg" : "pos";
  return (
    <div className="pg-elotrend">
      <div className="pg-elotrend-top">
        <span className={`pg-delta ${tone}`}>{delta >= 0 ? "▲" : "▼"} {Math.abs(delta).toLocaleString(lang)}</span>
        <span className="pg-dim">30d</span>
      </div>
      <Sparkline points={pts} tone={tone} />
      <div className="pg-dim">30-day peak: <b>{peak.toLocaleString(lang)}</b></div>
    </div>
  );
}

export function currentSession(matches) {
  const list = (matches || [])
    .map((m) => ({ ...m, _t: toSec(m.finished_at || m.started_at) }))
    .filter((m) => m._t)
    .sort((a, b) => b._t - a._t);
  if (!list.length) return null;
  const out = [list[0]];
  for (let i = 1; i < list.length; i += 1) {
    if (out[out.length - 1]._t - list[i]._t > SESSION_GAP) break;
    out.push(list[i]);
  }
  const chron = out.slice().reverse();
  const wins = chron.filter((m) => m.won === true).length;
  const losses = chron.filter((m) => m.won === false).length;
  const rated = chron.filter((m) => typeof m.rating === "number");
  const avg = rated.length ? rated.reduce((a, m) => a + m.rating, 0) / rated.length : null;
  const best = rated.slice().sort((a, b) => b.rating - a.rating)[0] || null;
  const live = Date.now() / 1000 - list[0]._t < 12 * 3600;
  return { matches: chron, wins, losses, avg, best, live, start: chron[0]._t, elo: (wins - losses) * ELO_PER_MATCH };
}

function clock(sec, lang) {
  return new Date(sec * 1000).toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
}

function day(sec, lang) {
  return new Date(sec * 1000).toLocaleDateString(lang, { day: "numeric", month: "short" });
}

export function Glance({ player, lang }) {
  const maps = (player.map_stats || []).filter((m) => m.matches >= 5);
  const best = maps.slice().sort((a, b) => (b.win_rate || 0) - (a.win_rate || 0))[0];
  const ses = currentSession(player.recent_matches);
  const eloSign = ses ? (ses.elo > 0 ? `+${ses.elo}` : ses.elo === 0 ? "±0" : `${ses.elo}`) : null;
  return (
    <section className="pg-glance">
      <h2 className="pg-glance-title">{player.nickname} at a glance</h2>
      <p className="pg-glance-line">
        <span>Level <b>{player.skill_level ?? "—"}</b></span>
        <span className="pg-dot">·</span>
        <span><b>{player.elo != null ? player.elo.toLocaleString(lang) : "—"}</b> ELO</span>
        {best && (
          <>
            <span className="pg-dot">·</span>
            <span className="pg-glance-map">
              best map <MapIcon map={best.map} size={18} /> <b>{mapLabel(best.map)}</b> ({Math.round(best.win_rate)}%)
            </span>
          </>
        )}
      </p>

      {ses && (
        <div className="pg-card pg-session">
          <div className="pg-card-head">
            <b>{ses.live ? "Current session" : "Last session"}</b>
            <span className="pg-dim">
              {ses.live ? `since ${clock(ses.start, lang)}` : day(ses.start, lang)} · {ses.matches.length} {ses.matches.length === 1 ? "match" : "matches"}
            </span>
          </div>
          <div className="pg-tiles">
            <div className="pg-tile">
              <span className="pg-tile-l">Record</span>
              <span className="pg-tile-v"><i className="pos">{ses.wins}</i> : <i className="neg">{ses.losses}</i></span>
            </div>
            <div className="pg-tile">
              <span className="pg-tile-l">ELO change</span>
              <span className={`pg-tile-v ${ses.elo > 0 ? "pos" : ses.elo < 0 ? "neg" : ""}`}>≈ {eloSign}</span>
            </div>
            <div className="pg-tile">
              <span className="pg-tile-l">ELO now</span>
              <span className="pg-tile-v">{player.elo != null ? player.elo.toLocaleString(lang) : "—"}</span>
            </div>
            <div className="pg-tile">
              <span className="pg-tile-l">Avg. rating</span>
              <span className={`pg-tile-v ${tier("rating", ses.avg)}`}>{ses.avg != null ? ses.avg.toFixed(2) : "—"}</span>
            </div>
          </div>
          <div className="pg-chips">
            {ses.matches.map((m) => (
              <div key={m.match_id} className={`pg-chip ${m.won === true ? "w" : m.won === false ? "l" : ""}`}>
                <div className="pg-chip-top">
                  <span>{mapLabel(m.map)}</span>
                  {typeof m.rating === "number" && <b className={tier("rating", m.rating)}>{m.rating.toFixed(2)}</b>}
                </div>
                <div className="pg-chip-res">
                  {m.won === true ? "W" : m.won === false ? "L" : "—"} {m.score ? m.score.replace(" / ", ":") : ""}
                </div>
                <div className="pg-chip-sub">
                  {m.kills != null && m.deaths != null ? `${m.kills}-${m.deaths}` : ""}
                  {m.adr != null ? ` · ${m.adr} ADR` : ""}
                </div>
              </div>
            ))}
          </div>
          {ses.best && (
            <div className="pg-dim pg-best">
              Best match: <b>{mapLabel(ses.best.map)} {ses.best.score ? ses.best.score.replace(" / ", ":") : ""}</b> · Rating <b>{ses.best.rating.toFixed(2)}</b>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export function MapCards({ player }) {
  const maps = (player.map_stats || []).filter((m) => m.matches > 0).slice(0, 9);
  if (!maps.length) return null;
  const withEnough = maps.filter((m) => m.matches >= 10);
  const strongest = withEnough.slice().sort((a, b) => (b.win_rate || 0) - (a.win_rate || 0))[0];
  const weakest = withEnough.slice().sort((a, b) => (a.win_rate || 0) - (b.win_rate || 0))[0];
  return (
    <section className="pg-maps-wrap">
      <h3 className="pg-h3">Maps</h3>
      <div className="pg-maps">
        {maps.map((m) => {
          const wr = Math.round(m.win_rate || 0);
          const tag = strongest && m.map === strongest.map ? "strongest map" : weakest && m.map === weakest.map && withEnough.length > 1 ? "weakest map" : null;
          return (
            <div key={m.map} className="pg-map">
              <MapThumb map={m.map} className="pg-map-bg" />
              <div className="pg-map-body">
                <div className="pg-map-head">
                  <span className="pg-map-name"><MapIcon map={m.map} size={20} /> {mapLabel(m.map)}</span>
                  <span className="pg-dim">{m.matches.toLocaleString()} matches</span>
                </div>
                <div className="pg-map-wr">
                  <b className={wr >= 50 ? "pos" : "neg"}>{wr}%</b>
                  <span className="pg-dim">Win rate</span>
                  {tag && <span className={`pg-map-tag ${tag.startsWith("strong") ? "pos" : "neg"}`}>{tag}</span>}
                </div>
                <div className="pg-map-bar"><i className={wr >= 50 ? "pos" : "neg"} style={{ width: `${Math.min(100, wr)}%` }} /><em /></div>
                <div className="pg-map-foot pg-dim">
                  {m.avg_kd != null && <>K/D <b>{Number(m.avg_kd).toFixed(2)}</b></>}
                  {m.adr != null && <> · ADR <b>{Math.round(m.adr)}</b></>}
                  {m.avg_hs != null && <> · HS <b>{Math.round(m.avg_hs)}%</b></>}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function AboutPlayer({ player }) {
  const text = aboutText(player);
  if (!text) return null;
  return (
    <section className="pg-card pg-about">
      <h3 className="pg-h3">About {player.nickname}</h3>
      <p>{text}</p>
    </section>
  );
}
