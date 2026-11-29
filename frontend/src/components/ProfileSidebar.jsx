import { useState } from "react";
import Activity from "./Activity.jsx";
import BanStatus from "./BanStatus.jsx";
import { FaceitLevel } from "./RankIcons.jsx";
import { ClashRect } from "./ClashAd.jsx";
import { DEFAULT_LOCALE, makeT } from "../i18n.js";

function MateAvatar({ src, nick }) {
  const [broken, setBroken] = useState(false);
  if (!src || broken) {
    return <span className="dlist-av dlist-av-empty" aria-hidden="true">{(nick || "?").slice(0, 1).toUpperCase()}</span>;
  }
  return <img className="dlist-av" src={src} alt="" loading="lazy" onError={() => setBroken(true)} />;
}

function Bar({ pct, tone }) {
  const v = Math.max(0, Math.min(100, Number(pct) || 0));
  return (
    <span className="psb-bar" aria-hidden="true">
      <span className={`psb-bar-fill ${tone || ""}`} style={{ width: `${v}%` }} />
    </span>
  );
}

function Card({ title, count, more, children, className = "" }) {
  return (
    <section className={`psb-card ${className}`} aria-label={title}>
      <div className="psb-head">
        <span className="psb-title">{title}</span>
        {count != null && <span className="psb-count">{count}</span>}
        {more}
      </div>
      {children}
    </section>
  );
}

export default function ProfileSidebar({ player, onPick, onTab, gameView = "cs2", onGameView, lang = DEFAULT_LOCALE }) {
  const t = makeT(lang);
  if (!player) return null;

  const hubs = (player.competitions || []).slice(0, 3);
  const mates = (player.teammates_full || player.best_teammates || []).slice(0, 3);
  const seeAll = (tab, label) => onTab ? (
    <button type="button" className="sh-psb-more" onClick={() => onTab(tab)} aria-label={`${t("psb.seeAll")}: ${label}`}>
      {t("psb.seeAll")} <span aria-hidden="true">→</span>
    </button>
  ) : null;

  return (
    <aside className="psb">
      {player.activity && (
        <div className="psb-card psb-activity">
          <Activity activity={player.activity} />
          {onTab && <div className="sh-psb-foot">{seeAll("activity", t("psb.activity"))}</div>}
        </div>
      )}

      {(player.game_history || []).length > 1 && (
        <Card title={t("psb.gameHistory")}>
          <div className="psb-games">
            {player.game_history.map((g) => (
              <button
                type="button"
                className={`psb-game ${gameView === g.game ? "on" : ""}`}
                key={g.game}
                onClick={onGameView ? () => onGameView(g.game) : undefined}
                aria-pressed={gameView === g.game}
              >
                <img className="psb-game-ic" src={`/games/${g.game}.png`} alt="" loading="lazy" />
                <div className="psb-game-body">
                  <span className="psb-game-name">{g.label}</span>
                  <span className="psb-game-sub">
                    {g.matches != null
                      ? t("psb.matchesN", { n: g.matches.toLocaleString(lang) })
                      : t("psb.noLifetime")}
                  </span>
                </div>
                {g.level != null && <FaceitLevel level={g.level} size={20} />}
              </button>
            ))}
          </div>
        </Card>
      )}

      {hubs.length > 0 && gameView !== "csgo" && (
        <Card title={t("psb.topHubs")} more={seeAll("hubs", t("psb.topHubs"))}>
          {hubs.map((h) => (
            <div className="psb-row" key={h.competition_id || h.name}>
              <span className="psb-name" title={h.name}>{h.name}</span>
              <span className="psb-figs">
                <span className="psb-n">{h.matches}</span>
                <span className={`psb-wr ${h.win_rate >= 50 ? "pos" : "neg"}`}>{h.win_rate}%</span>
              </span>
              <Bar pct={h.win_rate} tone={h.win_rate >= 50 ? "pos" : "neg"} />
            </div>
          ))}
        </Card>
      )}

      {mates.length > 0 && gameView !== "csgo" && (
        <Card title={t("psb.topMates")} more={seeAll("teammates", t("psb.topMates"))}>
          <ul className="dlist">
            {mates.map((m) => (
              <li className="dlist-row" key={m.nickname}>
                <MateAvatar src={m.avatar} nick={m.nickname} />
                <div className="dlist-main">
                  <div className="dlist-name" title={m.nickname}>{m.nickname}</div>
                  <div className="dlist-sub">
                    {m.games ?? m.matches} matches · <span className={m.win_rate >= 50 ? "pos" : "neg"}>{m.win_rate}% WR</span>
                  </div>
                </div>
                {onPick && (
                  <button type="button" className="dlist-btn" onClick={() => onPick(m.nickname)} aria-label={`Open ${m.nickname}`}>
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
                  </button>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card title={t("psb.security")} more={gameView !== "csgo" ? seeAll("bans", t("psb.security")) : null}>
        <BanStatus bans={player.bans} steam={player.steam} compact />
      </Card>
      <ClashRect />
    </aside>
  );
}
