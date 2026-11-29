import { useEffect, useMemo, useState } from "react";
import { getJson, isAbort } from "../api.js";
import { Flag, FaceitLevel } from "./RankIcons.jsx";
import { Icon } from "../icons.jsx";
import { localePath } from "../i18n.js";
import { isPlainClick } from "../shell-utils.js";
import "../styles/home-players.css";

export function useMiniPlayers(nicks) {
  const [map, setMap] = useState({});
  const key = nicks.map((n) => n.toLowerCase()).sort().join(",");
  useEffect(() => {
    if (!key) return undefined;
    const ctrl = new AbortController();
    getJson(`/api/players/mini/?nicks=${encodeURIComponent(nicks.join(","))}`, { ttl: 600000, signal: ctrl.signal, retry: 0 })
      .then((j) => {
        const next = {};
        for (const p of j.players || []) next[p.nickname.toLowerCase()] = p;
        setMap(next);
      })
      .catch((err) => { if (!isAbort(err)) setMap({}); });
    return () => ctrl.abort();
  }, [key]);
  return map;
}

export function PlayerChip({ nick, info, onPick }) {
  return (
    <button className="recent-chip hp-chip" onClick={() => onPick(nick)}>
      {info?.avatar
        ? <img className="hp-av" src={info.avatar} alt="" loading="lazy" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} />
        : <span className="hp-av hp-av-empty" aria-hidden="true">{nick.slice(0, 1).toUpperCase()}</span>}
      <span>{nick}</span>
      {info?.country && <Flag country={info.country} size={16} />}
      {info?.level ? <FaceitLevel level={info.level} size={24} /> : null}
    </button>
  );
}

export function PopularPlayers({ lang, onPick, label }) {
  const [players, setPlayers] = useState([]);
  useEffect(() => {
    const ctrl = new AbortController();
    getJson("/api/popular/", { ttl: 600000, signal: ctrl.signal, retry: 0 })
      .then((j) => setPlayers(j.players || []))
      .catch(() => {});
    return () => ctrl.abort();
  }, []);
  const list = useMemo(() => players.slice(0, 10), [players]);
  if (!list.length) return null;
  return (
    <div className="recent hp-popular">
      <div className="recent-label hp-label">{Icon.star} {label}</div>
      <div className="recent-chips">
        {list.map((p) => (
          <a
            key={p.nickname}
            className="hp-pop"
            href={localePath(lang, `/player/${encodeURIComponent(p.nickname)}`)}
            onClick={(e) => { if (isPlainClick(e)) { e.preventDefault(); onPick(p.nickname); } }}
          >
            {p.avatar ? <img className="hp-av" src={p.avatar} alt="" loading="lazy" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} /> : <span className="hp-av hp-av-empty" aria-hidden="true">{p.nickname.slice(0, 1).toUpperCase()}</span>}
            <span className="hp-name">{p.nickname}</span>
            {p.country && <Flag country={p.country} size={15} />}
            {p.level ? <FaceitLevel level={p.level} size={24} /> : null}
          </a>
        ))}
      </div>
    </div>
  );
}
