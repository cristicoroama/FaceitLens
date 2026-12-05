import { useEffect, useState } from "react";
import { FaceitLevel, Flag } from "./RankIcons.jsx";
import { ResultChip } from "./FormStrip.jsx";
import { mapKey, mapLabel, MapIcon } from "../map-art.jsx";
import { Icon } from "../icons.jsx";
import csrepLogo from "../assets/csrep-logo.webp";
import "../styles/match-social.css";
import ShinyText from "./ShinyText.jsx";
import "../styles/match.css";

const API_BASE = import.meta.env.VITE_API_URL || "";

/* CSRep reputation for one player in the room.
 *
 * This is the point of the integration: on a profile a trust score is a
 * curiosity, in a lobby it answers "who am I about to play with". The whole
 * roster costs a single upstream request.
 *
 * CSRep's terms shape what this may look like. §8 wants their mark visible
 * wherever their data appears, linking to that player's profile — hence the
 * logo inside each chip rather than one credit at the bottom. §4 forbids
 * dressing a probabilistic signal as a verdict, so the score is never
 * coloured by threshold and the disclaimer rides along as the tooltip. */
function CsrepBadge({ c, disclaimer }) {
  if (!c) return null;

  if (c.restricted) {
    return (
      <a className="mr-csrep" href={c.profile_url} target="_blank"
         rel="noopener noreferrer" title="This CSRep profile is restricted">
        <img src={csrepLogo} className="mr-csrep-mark" alt="CSRep" />
        <span className="mr-csrep-val">—</span>
      </a>
    );
  }

  const bans = c.bans || [];
  return (
    <a className="mr-csrep" href={c.profile_url} target="_blank"
       rel="noopener noreferrer" title={disclaimer || undefined}>
      <img src={csrepLogo} className="mr-csrep-mark" alt="CSRep" />
      {c.trust_score != null && (
        <span className="mr-csrep-val">
          {Number.isInteger(c.trust_score)
            ? c.trust_score
            : Math.round(c.trust_score * 10) / 10}
        </span>
      )}
      {c.autoflag && <span className="mr-csrep-flag">flagged</span>}
      {bans.map((b, i) => (
        <span className="mr-csrep-ban" key={i} title={b.reason || undefined}>
          {String(b.type || "").replace(/_/g, " ").toLowerCase()}
        </span>
      ))}
    </a>
  );
}

/* Maps we ship art for, mirrored from map-art.jsx.
 *
 * MapThumb is a 54px chip — the right size in a match list, far too small for
 * a banner. This uses the same files at full width, so the set has to agree
 * with that one or the banner silently falls back on a map the thumb can draw. */
const HAS_ART = new Set([
  "agency", "ancient", "anubis", "baggage", "basalt", "cache", "dust2",
  "edin", "grail", "inferno", "italy", "jura", "mills", "mirage", "nuke",
  "office", "overpass", "palais", "pool_day", "shoots", "thera", "train",
  "vertigo", "whistle",
]);

function initials(name) {
  return (name || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || "?";
}

/* One number with its label. `mono` because these sit in columns that only
   line up with tabular figures. */
function Stat({ icon, value, label, tone }) {
  return (
    <div className={`mr-stat${tone ? ` t-${tone}` : ""}`} title={label}>
      <span className="mr-stat-ic">{icon}</span>
      <span className="mr-stat-v">{value ?? "—"}</span>
      <span className="mr-stat-l">{label}</span>
    </div>
  );
}

/* The ceiling FACEIT scales its rating bar against.
 *
 * Read off the live scoreboard, not guessed: every bar's width divided by its
 * rating came back at 2.00 (2.006, 2.013, 2.017, 2.000 … the drift is only the
 * displayed figure being rounded to two decimals while the bar uses the raw
 * one), and a 2.00 rating filled the cell exactly.
 *
 * A fixed ceiling rather than the best rating in the room, which is what this
 * used to do. Scaling to the room makes every match look the same — the top
 * player always fills the bar, whether they went 2.00 or 1.05. Against a fixed
 * 2.00 the bar means the same thing in every match you open, which is the
 * whole point of looking at more than one. */
const RATING_MAX = 2;

function ratingPct(r) {
  const v = Number(r);
  if (!Number.isFinite(v) || v <= 0) return 0;
  return Math.min(100, (v / RATING_MAX) * 100);
}

/* Rating bands, matching the ones FACEIT puts on its own scoreboard.
 *
 * It bands the number rather than shading it continuously, and the bands are
 * what players actually quote at each other: under ~0.90 was a bad night, 1.15
 * and up a good one, and 1.60 up is the tier it labels "high impact" on the
 * MVP card. Four buckets and no gradient, because a per-hundredth ramp would
 * imply the figure is precise to the hundredth, and it isn't.
 *
 * Every rating visible on the reference room lands in the same band FACEIT
 * gives it: 2.00 and 1.83 gold, 1.41 green, 1.02/0.96/0.94 white, 0.87 down
 * red. The exact cut points between those are inference — the observations
 * only bracket them. */
function ratingTier(r) {
  const v = Number(r);
  if (!Number.isFinite(v)) return null;
  if (v >= 1.6) return "elite";
  if (v >= 1.15) return "good";
  if (v >= 0.9) return "mid";
  return "poor";
}

/* K/D over 30 matches, read against the 1.00 break-even that every CS2 player
   already has in their head. Deliberately only three buckets: a per-hundredth
   gradient would imply a precision a 30-match sample doesn't have. */
function kdTone(kd) {
  if (kd == null) return null;
  if (kd >= 1.15) return "good";
  if (kd < 0.95) return "bad";
  return null;
}

function PlayerRow({ p, onPick, top, disclaimer }) {
  const r = p.recent;
  const trend = r?.kd_trend;

  return (
    <div
      className="mr-p"
      onClick={() => p.nickname && onPick(p.nickname)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          p.nickname && onPick(p.nickname);
        }
      }}
    >
      <div className="mr-p-top">
        {p.avatar ? (
          <img className="mr-p-ava" src={p.avatar} alt="" loading="lazy" />
        ) : (
          <span className="mr-p-ava ph">{initials(p.nickname)}</span>
        )}

        <div className="mr-p-main">
          <div className="mr-p-name">
            {p.country && <Flag country={p.country} size={15} />}
            <span className="mr-p-nick">{p.nickname || "—"}</span>
            {p.stand_in && (
              <span className="mr-standin" title="Standing in for this match">SUB</span>
            )}
            {p.party && (
              <span
                className={`mr-party mr-party-${((p.party - 1) % 4) + 1}`}
                title={`FACEIT friends with ${p.party_with.join(", ")} — likely queued together`}
              >
                <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" />
                  <path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" />
                </svg>
                P{p.party}
              </span>
            )}
            {p.region_recent && (
              <span
                className="mr-region-new"
                title={`Changed region on ${new Date(p.region_changed_at).toLocaleDateString()} — new region, ELO may not reflect this ladder yet`}
              >
                NEW REGION
              </span>
            )}
            <DivisionBadge placement={p.placement} />
            {/* The highest ELO in the room, not just on this team — the one
                player whose day decides the match more than anyone else's. */}
            {top && (
              <span className="mr-p-top-badge" title="Highest ELO in the room">
                {Icon.starFill}
              </span>
            )}
          </div>
          <div className="mr-p-sub">
            <FaceitLevel level={p.level || 1} size={18} />
            {r?.form && <span className="mr-p-form">{r.form} last 10</span>}
            <CsrepBadge c={p.csrep} disclaimer={disclaimer} />
          </div>
        </div>

        <div className="mr-p-elo">
          {p.elo ?? "—"}
          <small>elo</small>
        </div>
      </div>

      {r ? (
        <>
          <div className="mr-p-stats">
            <Stat icon={Icon.crosshair} value={r.kd} label="K/D" tone={kdTone(r.kd)} />
            <Stat icon={Icon.barChartLine} value={r.adr} label="ADR" />
            <Stat icon={Icon.activity} value={r.hs != null ? `${r.hs}%` : null} label="HS" />
            <Stat
              icon={Icon.trophy}
              value={r.win_rate != null ? `${r.win_rate}%` : null}
              label="Win"
              tone={r.win_rate == null ? null : r.win_rate >= 55 ? "good" : r.win_rate < 45 ? "bad" : null}
            />
            {trend && trend !== "flat" && (
              <span className={`mr-p-trend ${trend}`} title={`K/D trending ${trend}`}>
                {Icon.graphUpArrow}
              </span>
            )}
          </div>

          {r.results?.length > 0 && (
            <div className="mr-p-chips">
              {r.results.map((m, i) => (
                <ResultChip
                  key={m.match_id || i}
                  won={m.won}
                  title={[
                    m.won === true ? "Win" : m.won === false ? "Loss" : "Unknown",
                    m.map ? mapLabel(m.map) : null,
                  ].filter(Boolean).join(" · ")}
                />
              ))}
            </div>
          )}
        </>
      ) : (
        /* Said plainly rather than shown as zeros. A new account and an account
           the API had no history for look identical in a stat grid, and only
           one of them is interesting when you're checking for a smurf. */
        <div className="mr-p-nodata">{Icon.incognito} No recent matches on record</div>
      )}
    </div>
  );
}

/* How far this match sat from the player's own 30-match baseline.
 *
 * This is the column FACEIT's scoreboard structurally cannot have: it knows
 * what happened tonight, not what usually happens. A 1.10 K/D means nothing on
 * its own — from a 0.80 player it's a great night, from a 1.40 player it's a
 * bad one, and that difference is the entire reason to look someone up. */
function Delta({ now, base, digits = 2 }) {
  const a = Number(now), b = Number(base);
  if (!Number.isFinite(a) || !Number.isFinite(b) || !b) return <span className="mr-d">—</span>;
  const d = a - b;
  // Under a twentieth of a K/D is inside the noise of a 30-match sample;
  // marking it up or down would invent a signal that isn't there.
  const flat = Math.abs(d) < (digits === 0 ? 5 : 0.05);
  return (
    <span className={`mr-d${flat ? "" : d > 0 ? " up" : " down"}`}
      title={`Career-recent baseline: ${b}`}>
      {d > 0 ? "+" : d < 0 ? "−" : ""}{Math.abs(d).toFixed(digits)}
    </span>
  );
}


/* A player chip used across every award card. */
function AwardFace({ p, onPick, size = 32 }) {
  if (!p) return null;
  return (
    <button
      type="button"
      className="mr-aw-face"
      onClick={() => p.nickname && onPick(p.nickname)}
      title={`Open ${p.nickname}`}
    >
      {p.avatar
        ? <img className="mr-aw-ava" src={p.avatar} alt="" loading="lazy"
               style={{ width: size, height: size }} />
        : <span className="mr-aw-ava ph" style={{ width: size, height: size }}>
            {initials(p.nickname)}
          </span>}
      <span className="mr-aw-who">
        <span className="mr-aw-nick">{p.nickname}</span>
        <span className="mr-aw-team">{p.team}</span>
      </span>
    </button>
  );
}

function AwardCard({ label, award, format, onPick, tone, icon, kind }) {
  if (!award?.player) return null;
  return (
    <div className={`card mr-aw-card${tone ? ` ${tone}` : ""}${kind ? ` k-${kind}` : ""}`}>
      <div className="card-body">
        <span className="mr-aw-ic" aria-hidden="true">{icon}</span>
        <AwardFace p={award.player} onPick={onPick} />
        <div className="mr-aw-val">
          <b>{format(award)}</b>
          <span>{label}</span>
        </div>
      </div>
    </div>
  );
}

/* The headline row of a finished room.
 *
 * MVP and the three superlatives are the same shape FACEIT uses, because it is
 * the shape that reads instantly. The last two cards are the ones FACEIT can't
 * build: they compare a player's night to their own 30-match average, which a
 * match room has no way of knowing. That comparison is the whole reason to
 * open this page instead of the FACEIT one. */
function Awards({ awards, onPick }) {
  if (!awards) return null;
  const { mvp, kills, damage, kast, overperformer, underperformer } = awards;
  const swing = (a) => `${a.value > 0 ? "+" : "−"}${Math.abs(a.value).toFixed(2)}`;

  return (
    <div className="mr-aw">
      {mvp?.player && (
        <div className="card mr-aw-mvp">
          <div className="card-body">
          <div className="mr-mvp-left">
            <span className="mr-mvp-tile" aria-hidden="true">{Icon.trophy}</span>
            <div className="mr-mvp-id">
              <span className="badge badge-warning badge-soft"><ShinyText text="Player of the match" color="#ffb33d" shineColor="#fff3d6" speed={2.2} delay={2} shineWidth={45} /></span>
              <AwardFace p={mvp.player} onPick={onPick} size={44} />
            </div>
          </div>
          <div className="mr-mvp-stats">
            <div className="mr-mvp-stat"><small>HLTV 2.0 est.</small><b>{mvp.value.toFixed(2)}</b></div>
            <div className="mr-mvp-stat"><small>K / D / A</small><b>{mvp.player.match?.kills ?? "—"}/{mvp.player.match?.deaths ?? "—"}/{mvp.player.match?.assists ?? "—"}</b></div>
            <div className="mr-mvp-stat"><small>ADR</small><b>{mvp.player.match?.adr ?? "—"}</b></div>
            <div className="mr-mvp-stat"><small>HS</small><b>{mvp.player.match?.hs != null ? `${mvp.player.match.hs}%` : "—"}</b></div>
          </div>
          </div>
        </div>
      )}

      <div className="mr-aw-grid">
        <AwardCard kind="k" label="Most kills" award={kills} onPick={onPick}
                   icon={Icon.crosshair} format={(a) => Math.round(a.value)} />
        <AwardCard kind="d" label="Most damage" award={damage} onPick={onPick}
                   icon={Icon.fire} format={(a) => Math.round(a.value).toLocaleString()} />
        <AwardCard kind="s" label="Best KAST" award={kast} onPick={onPick}
                   icon={Icon.shieldCheck} format={(a) => `${Math.round(a.value)}%`} />
        <AwardCard label="Above their average" award={overperformer} onPick={onPick}
                   tone="up" icon={Icon.graphUpArrow} format={swing} />
        <AwardCard label="Below their average" award={underperformer} onPick={onPick}
                   tone="down" icon={Icon.graphDownArrow} format={swing} />
      </div>
    </div>
  );
}

/* A figure, or an em dash. Written once because the difference between "0" and
 * "didn't try" is the whole reason these columns are worth adding, and typing
 * `?? "—"` twenty times is how that difference gets lost. */
function N({ v, suffix = "" }) {
  if (v == null) return <>—</>;
  return <>{v}{suffix}</>;
}

/* "3/5" — done together so a bare success count never appears without the
 * attempts that give it meaning. */
function OfN({ won, count }) {
  if (!count) return <>—</>;
  return <>{won ?? 0}<small>/{count}</small></>;
}

/* What the player actually did, in three letters.
 *
 * Deliberately absent for most players: the badge is worth something only
 * because it is rare, and in a normal match three or four of the ten get
 * nothing at all. */
const ROLES = {
  awp: { short: "AWP", title: "A third of their kills came with the AWP" },
  entry: { short: "ENT", title: "Opened at least a fifth of the rounds" },
  support: { short: "SUP", title: "Heavy flash or utility contribution" },
};

function RoleBadge({ role }) {
  const r = ROLES[role];
  if (!r) return null;
  return <span className={`mr-role r-${role}`} title={r.title}>{r.short}</span>;
}

/* League standing — ESEA and anything else FACEIT runs as a league.
 *
 * This is the one thing about a player the site could not say at all: level 10
 * and 2400 ELO look identical whether someone grinds matchmaking or plays
 * Advanced, and those are not the same opponent. Absent on ordinary
 * matchmaking rooms, which is most of them. */
function DivisionBadge({ placement }) {
  const name = placement?.division;
  if (!name) return null;

  /* Two things this filters out, both learned from a real room.
   *
   * "Skill Level 4-6" is not a league division — it is FACEIT's matchmaking
   * bracket, and it repeats the level icon already sitting two elements to the
   * left. A badge that restates its neighbour is noise.
   *
   * And `division_tier` comes back as a slug, "skill__level_4_6-1", which is
   * an internal key and was being printed verbatim. Anything that looks like a
   * slug is dropped rather than shown; the tier only survives if it reads like
   * something a person wrote. */
  if (/^skill\s*level/i.test(name)) return null;

  const tier = placement.tier;
  const tierOk = tier && !/[_]|--/.test(String(tier)) && String(tier).length <= 12;

  const bits = [
    name,
    tierOk ? `tier ${tier}` : null,
    placement.position ? `#${placement.position}` : null,
    placement.points != null ? `${placement.points} pts` : null,
  ].filter(Boolean);

  return (
    <span className="mr-div" title={bits.join(" · ")}>
      {name}
      {tierOk ? <small>{tier}</small> : null}
    </span>
  );
}

const SB_VIEWS = [
  { id: "general", label: "General" },
  { id: "entry", label: "Entry" },
  { id: "clutch", label: "Clutch" },
  { id: "utility", label: "Utility" },
];

function HeadCells({ view }) {
  if (view === "entry") {
    return (
      <>
        <th title="Opening duels taken">Entries</th>
        <th title="Opening duels won">Won</th>
        <th title="Share of their opening duels that they won">Win%</th>
        <th title="Share of the map's rounds this player opened">Opened</th>
        <th title="Rounds where they took the very first kill">First kills</th>
      </>
    );
  }
  if (view === "clutch") {
    return (
      <>
        <th title="Kills made while last alive">Clutch kills</th>
        <th title="1v1 situations won of those faced">1v1</th>
        <th title="1v2 situations won of those faced">1v2</th>
        <th title="All clutch situations won of those faced">Total</th>
      </>
    );
  }
  if (view === "utility") {
    return (
      <>
        <th title="Damage dealt with grenades">Util dmg</th>
        <th title="Utility damage per round">Per round</th>
        <th title="Grenades that did something, of those thrown">Nades</th>
        <th title="Opponents damaged by utility">Enemies hit</th>
        <th title="Flashes that blinded someone, of those thrown">Flashes</th>
        <th title="Opponents blinded">Blinded</th>
        <th title="Flashes thrown per round">Per round</th>
      </>
    );
  }
  return (
    <>
      {/* Named, not just hedged. "Rating" alone says nothing about the scale,
          and the scale is what makes the colour bands mean anything — 1.15 and
          0.90 are landmarks people already carry for HLTV 2.0 and for nothing
          else. "est." stays because ours is fitted from kills, deaths,
          assists, ADR and multikills, where HLTV's own uses full demo data.
          FACEIT Rating is a third thing again: proprietary, undocumented, and
          absent from their API, so it is not on this page at all. */}
      <th title="HLTV 2.0-style rating, estimated from this match's kills, deaths, assists, ADR and multikills. HLTV computes theirs from full demo data; FACEIT's own rating is proprietary and isn't published in their API.">
        HLTV 2.0 <span className="mr-sb-est">est.</span>
      </th>
      <th>K</th><th>D</th><th>A</th>
      <th>ADR</th><th>K/D</th><th>HS%</th>
      <th title="Triple kills">3k</th>
      <th title="Quadro kills">4k</th>
      <th title="Ace">5k</th>
      <th>MVP</th>
      {/* Two columns, one idea: this match against their own last 30. */}
      <th className="sep">K/D vs 30</th><th>ADR vs 30</th>
    </>
  );
}

function BodyCells({ view, m, r }) {
  if (view === "entry") {
    return (
      <>
        <td><N v={m?.entries} /></td>
        <td><N v={m?.entry_wins} /></td>
        <td><N v={m?.entry_rate} suffix="%" /></td>
        <td><N v={m?.entry_share} suffix="%" /></td>
        <td><N v={m?.first_kills} /></td>
      </>
    );
  }
  if (view === "clutch") {
    return (
      <>
        <td className={m?.clutch_kills ? "hit" : ""}><N v={m?.clutch_kills} /></td>
        <td><OfN won={m?.v1_wins} count={m?.v1_count} /></td>
        <td><OfN won={m?.v2_wins} count={m?.v2_count} /></td>
        <td><OfN won={m?.clutch_wins} count={m?.clutch_count} /></td>
      </>
    );
  }
  if (view === "utility") {
    return (
      <>
        <td><N v={m?.util_damage} /></td>
        <td><N v={m?.util_dpr} /></td>
        <td><OfN won={m?.util_successes} count={m?.util_count} /></td>
        <td><N v={m?.util_enemies} /></td>
        <td><OfN won={m?.flash_successes} count={m?.flashes} /></td>
        <td><N v={m?.enemies_flashed} /></td>
        <td><N v={m?.flashes_pr} /></td>
      </>
    );
  }
  return (
    <>
      <td className="mr-sb-rt">
        {/* Two separate things, both copied off FACEIT's live
            scoreboard: a neutral bar filling the cell behind
            everything, and the tinted box holding the figure. */}
        {m?.rating != null && (
          <span
            className="mr-rt-cell"
            style={{ width: `${ratingPct(m.rating)}%` }}
            role="progressbar"
            aria-label={`Rating ${m.rating} of ${RATING_MAX}`}
            aria-valuenow={Number(m.rating)}
            aria-valuemin="0"
            aria-valuemax={RATING_MAX}
          />
        )}
        <b
          className={`mr-sb-rating${ratingTier(m?.rating) ? ` r-${ratingTier(m.rating)}` : ""}`}
          title={ratingTier(m?.rating) === "elite" ? "High impact" : undefined}
        >
          <span className="mr-rt-v">{m?.rating ?? "—"}</span>
          <span className="mr-rt-rule" aria-hidden="true" />
        </b>
      </td>
      <td>{m?.kills ?? "—"}</td>
      <td>{m?.deaths ?? "—"}</td>
      <td>{m?.assists ?? "—"}</td>
      <td>{m?.adr ?? "—"}</td>
      <td>{m?.kd ?? "—"}</td>
      <td>{m?.hs != null ? `${m.hs}%` : "—"}</td>
      <td className={m?.k3 ? "hit" : ""}>{m?.k3 || "—"}</td>
      <td className={m?.k4 ? "hit" : ""}>{m?.k4 || "—"}</td>
      <td className={m?.k5 ? "ace" : ""}>{m?.k5 || "—"}</td>
      <td>{m?.mvps ?? "—"}</td>
      <td className="sep"><Delta now={m?.kd} base={r?.kd} /></td>
      <td><Delta now={m?.adr} base={r?.adr} digits={0} /></td>
    </>
  );
}

function Scoreboard({ team, side, onPick, view = "general" }) {
  return (
    <div className={`mr-sb ${side}`}>
      <div className="mr-sb-head">
        <span className={`mr-sb-score${team.win ? " win" : ""}`}>{team.score ?? "—"}</span>
        <span className="mr-sb-name">{team.name}</span>
        {team.win && <span className="badge badge-success badge-soft mr-sb-winb">{Icon.trophy} Winner</span>}
        {(team.half1 != null || team.half2 != null) && (
          <span className="mr-sb-halves">
            <b>{team.half1 ?? "—"}</b> first · <b>{team.half2 ?? "—"}</b> second
            {team.overtime ? <> · <b>{team.overtime}</b> OT</> : null}
          </span>
        )}
        {/* FACEIT's own read on the roster: the average level and how far
            apart the five are. A team averaging 8 with a 5–10 spread is a
            different problem from five flat 8s. */}
        {team.skill_avg != null && (
          <span
            className="mr-sb-skill"
            title={
              team.skill_min != null && team.skill_max != null
                ? `Levels ${team.skill_min}–${team.skill_max}`
                : undefined
            }
          >
            lvl {team.skill_avg}
            {team.skill_min != null && team.skill_max != null
              && team.skill_min !== team.skill_max && (
              <small>{team.skill_min}–{team.skill_max}</small>
            )}
          </span>
        )}
        <span className="mr-sb-avg">{team.avg_elo ?? "—"} <small>avg elo</small></span>
      </div>

      <div className="mr-sb-scroll">
        <table className="mr-sb-table">
          <thead>
            <tr>
              <th className="l">Player</th>
              <HeadCells view={view} />
            </tr>
          </thead>
          <tbody>
            {team.players.map((p, i) => {
              const m = p.match;
              const r = p.recent;
              return (
                <tr key={p.player_id || i} onClick={() => p.nickname && onPick(p.nickname)}>
                  <td className="l">
                    <span className="mr-sb-p">
                      {p.avatar
                        ? <img className="mr-sb-ava" src={p.avatar} alt="" loading="lazy" />
                        : <span className="mr-sb-ava ph">{initials(p.nickname)}</span>}
                      <FaceitLevel level={p.level || 1} size={16} />
                      {p.country && <Flag country={p.country} size={13} />}
                      {p.nickname ? (
                        <button
                          type="button"
                          className="mr-sb-nick mr-sb-nick-btn"
                          onClick={(e) => { e.stopPropagation(); onPick(p.nickname); }}
                        >
                          {p.nickname}
                        </button>
                      ) : (
                        <span className="mr-sb-nick">—</span>
                      )}
                      {/* A stand-in changes how you read every number next to
                          them: their ELO is real but their practice with these
                          four teammates is not. FACEIT marks them on the match
                          object and the site was throwing it away. */}
                      {p.stand_in && (
                        <span className="mr-standin" title="Standing in for this match">
                          SUB
                        </span>
                      )}
                      <DivisionBadge placement={p.placement} />
                      <RoleBadge role={m?.role} />
                    </span>
                  </td>
                  <BodyCells view={view} m={m} r={r} />
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function TeamAgg({ team }) {
  const bits = [
    team.avg_kd != null && ["K/D", team.avg_kd],
    team.avg_adr != null && ["ADR", team.avg_adr],
    team.avg_win_rate != null && ["Win", `${team.avg_win_rate}%`],
  ].filter(Boolean);

  if (!bits.length) return null;
  return (
    <div className="mr-team-agg">
      <span className="mr-team-agg-label">last 30</span>
      {bits.map(([l, v]) => (
        <span className="mr-team-agg-i" key={l}>
          <b>{v}</b> {l}
        </span>
      ))}
    </div>
  );
}

function Team({ team, onPick, side, topElo, disclaimer }) {
  return (
    <div className={`mr-team ${side}`}>
      <div className="mr-team-head">
        <div className="mr-team-id">
          <span className="mr-team-name">{team.name}</span>
          <TeamAgg team={team} />
          {team.parties?.length > 0 && (
            <span className="mr-team-parties">
              {team.parties.map((g, i) => (
                <span key={i} className={`mr-party mr-party-${(i % 4) + 1}`} title={g.join(", ")}>
                  Party of {g.length}
                </span>
              ))}
            </span>
          )}
        </div>
        <span className="mr-team-avg">
          {team.avg_elo ?? "—"} <small>avg elo</small>
        </span>
      </div>
      <div className="mr-team-players">
        {team.players.map((p, i) => (
          <PlayerRow
            p={p}
            onPick={onPick}
            top={topElo != null && p.elo === topElo}
            disclaimer={disclaimer}
            key={p.player_id || i}
          />
        ))}
      </div>
    </div>
  );
}

/* A day like "17 Aug", from the epoch seconds the API hands back.
 *
 * The year is deliberately missing: a match room is something you open hours
 * after it happened, so the year is noise 364 days out of 365. */
function matchDay(ts) {
  if (!ts) return null;
  const d = new Date(ts * 1000);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

/* The team picture on a matchmaking room is not a club crest — it is the
 * profile picture of whoever owns the team, the leader. The payload carries
 * `leader` as a player_id and every player carries an avatar, so the image is
 * already in the roster we fetched; no extra call. Falls back to initials,
 * because a leader who never set an avatar is common. */
function teamAvatar(team) {
  /* FACEIT names the faction's own picture when there is one; on matchmaking
     rooms that field is usually empty and the picture shown is the leader's,
     so fall back to their avatar out of the roster we already have. */
  if (team?.avatar) return team.avatar;
  if (!team?.leader) return null;
  const lead = team.players?.find((p) => p.player_id === team.leader);
  return lead?.avatar || null;
}

function Crest({ team }) {
  const src = teamAvatar(team);
  if (src) {
    return <img className="mr-crest" src={src} alt="" aria-hidden="true" loading="lazy" />;
  }
  return <span className="mr-crest ph" aria-hidden="true">{initials(team?.name || "?")}</span>;
}

/* One side of the scoreline: the winner label sits above the name so the eye
 * lands on it before the number, the way it does on FACEIT's own room. */
function BannerSide({ team, side, won }) {
  return (
    <div className={`mr-side s-${side}${won ? " is-win" : ""}`}>
      <span className="mr-side-text">
        {won && <span className="mr-winner">Winner</span>}
        <span className="mr-side-name">{team?.name || (side === "left" ? "Team 1" : "Team 2")}</span>
      </span>
      <Crest team={team} />
    </div>
  );
}

function MapBanner({ data }) {
  const key = mapKey(data.map);
  const art = key && HAS_ART.has(key) ? `/maps/${key}.webp` : null;

  const s1 = data.team1?.score;
  const s2 = data.team2?.score;
  const scored = data.finished && s1 != null && s2 != null;
  /* 0 = nobody yet (or a draw), 1 = team1, 2 = team2. */
  const won = !scored || s1 === s2 ? 0 : s1 > s2 ? 1 : 2;
  const when = matchDay(data.finished_at || data.started_at);
  const live = String(data.status || "").toLowerCase() === "ongoing";

  return (
    <div className={`mr-banner${art ? " has-art" : ""}`}>
      {art && (
        <img className="mr-banner-art" src={art} alt="" aria-hidden="true" loading="lazy" />
      )}

      <div className="mr-banner-top">
        <div className="mr-chips">
          {data.competition && (
            <span className="mr-chip">{Icon.trophy} {data.competition}</span>
          )}
          {data.region && <span className="mr-chip">{Icon.globe} {data.region}</span>}
          {data.best_of ? <span className="mr-chip">Bo{data.best_of}</span> : null}
          {/* Said in words, not just colour: "Live" and "Finished" are the
              first thing you need and the last thing the old header showed. */}
          {live && <span className="mr-chip is-live"><i className="mr-dot" />Live</span>}
          {data.finished && <span className="mr-chip">Finished</span>}
        </div>
        <div className="mr-chips">
          <span className="mr-chip">
            {data.map ? <MapIcon map={data.map} /> : Icon.grid1x2}
            {data.map ? mapLabel(data.map) : "No map yet"}
          </span>
          {when && <span className="mr-chip">{when}</span>}
          {data.faceit_url && (
            <a
              className="mr-chip mr-banner-link"
              href={data.faceit_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              {Icon.link45deg} FACEIT
            </a>
          )}
        </div>
      </div>

      <div className="mr-banner-score">
        <BannerSide team={data.team1} side="left" won={won === 1} />
        <div className="mr-nums">
          {scored ? (
            <>
              <span className={`mr-num${won === 1 ? " is-win" : ""}`}>{s1}</span>
              <span className="mr-banner-vs">vs</span>
              <span className={`mr-num${won === 2 ? " is-win" : ""}`}>{s2}</span>
            </>
          ) : (
            <span className="mr-banner-vs">vs</span>
          )}
        </div>
        <BannerSide team={data.team2} side="right" won={won === 2} />
      </div>

      {/* On a series the headline score is the map count, which hides the
          match. 2–1 off 13–11, 4–13, 13–12 is a different night from 2–1 off
          13–2, 6–13, 13–3, and only the per-map line separates them. */}
      {data.map_scores?.length > 1 && (
        <div className="mr-maps">
          {data.map_scores.map((m, i) => (
            <span key={i} className="mr-map-score">
              <b className={m.winner === 1 ? "w" : ""}>{m.t1 ?? "—"}</b>
              <i>:</i>
              <b className={m.winner === 2 ? "w" : ""}>{m.t2 ?? "—"}</b>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function MatchRoomSkeleton() {
  return (
    <div className="mr-skel" role="status" aria-live="polite">
      <span className="sr-only">Scouting the lobby…</span>
      <div className="sk mr-skel-banner" />
      <div className="sk mr-skel-bar" />
      <div className="mr-skel-grid">
        {[0, 1].map((t) => (
          <div className="mr-skel-team" key={t}>
            {[0, 1, 2, 3, 4].map((i) => <div className="sk mr-skel-row" key={i} />)}
          </div>
        ))}
      </div>
    </div>
  );
}

function confidenceNote(c) {
  if (c === "low") return "small sample";
  if (c === "medium") return "fair sample";
  return "solid sample";
}

function VetoSide({ rows, side, teamName, kind }) {
  const sign = side === 1 ? 1 : -1;
  const sorted = [...rows].sort((a, b) => sign * (b.delta - a.delta));
  const list = kind === "pick" ? sorted.slice(0, 3) : sorted.slice(-3).reverse();
  return (
    <div className={`mv-col mv-${kind}`}>
      <div className="mv-col-h">{kind === "pick" ? "Pick" : "Ban first"}</div>
      <ol className="mv-list">
        {list.map((r) => {
          const us = side === 1 ? r.team1 : r.team2;
          const them = side === 1 ? r.team2 : r.team1;
          const edge = Math.round(sign * r.delta * 10) / 10;
          return (
            <li key={r.key} className="mv-row">
              <MapIcon map={`de_${r.key}`} size={20} />
              <span className="mv-map">{r.map}</span>
              <span
                className={`mv-edge ${edge >= 0 ? "pos" : "neg"}`}
                title={`${teamName}: ${us.win_rate ?? "—"}% over ${us.matches} matches (recent ${us.recent_win_rate ?? "—"}% of ${us.recent_matches}). Opponents: ${them.win_rate ?? "—"}% over ${them.matches} (recent ${them.recent_win_rate ?? "—"}% of ${them.recent_matches}).`}
              >
                {edge >= 0 ? "+" : ""}{edge}
              </span>
              <span className="mv-wr">
                {us.win_rate ?? "—"}% <i>vs</i> {them.win_rate ?? "—"}%
              </span>
              <span className={`mv-conf c-${r.confidence}`}>{confidenceNote(r.confidence)}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function MatchPrep({ data }) {
  const [intel, setIntel] = useState(null);
  const [intelErr, setIntelErr] = useState("");
  const [side, setSide] = useState(1);
  const [brief, setBrief] = useState(null);
  const [briefBusy, setBriefBusy] = useState(false);
  const [briefErr, setBriefErr] = useState("");

  useEffect(() => {
    let alive = true;
    setIntel(null);
    setIntelErr("");
    fetch(`${API_BASE}/api/match/${encodeURIComponent(data.match_id)}/intel/`)
      .then(async (r) => {
        let j = null;
        try { j = await r.json(); } catch { j = null; }
        if (!r.ok) throw new Error(j?.error || `Error ${r.status}`);
        if (alive) setIntel(j);
      })
      .catch((e) => { if (alive) setIntelErr(e.message || "Map data unavailable."); });
    return () => { alive = false; };
  }, [data.match_id]);

  useEffect(() => { setBrief(null); setBriefErr(""); }, [side, data.match_id]);

  async function generate() {
    setBriefBusy(true);
    setBriefErr("");
    try {
      const r = await fetch(`${API_BASE}/api/match/${encodeURIComponent(data.match_id)}/briefing/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ side }),
      });
      let j = null;
      try { j = await r.json(); } catch { j = null; }
      if (!r.ok) throw new Error(j?.error || `Error ${r.status}`);
      setBrief(j);
    } catch (e) {
      setBriefErr(e.message || "Couldn't build a briefing.");
    } finally {
      setBriefBusy(false);
    }
  }

  const names = [data.team1?.name || "Team 1", data.team2?.name || "Team 2"];
  const rows = intel?.veto || [];

  return (
    <section className="mv" aria-label="Match preparation">
      <div className="mv-head">
        <div className="mv-title">{Icon.grid1x2} Map veto assistant</div>
        <div className="mv-side" role="radiogroup" aria-label="Your team">
          <span className="mv-side-l">I'm on</span>
          {[1, 2].map((s) => (
            <button
              key={s}
              type="button"
              role="radio"
              aria-checked={side === s}
              className={`mv-side-b s${s}${side === s ? " on" : ""}`}
              onClick={() => setSide(s)}
            >
              {names[s - 1]}
            </button>
          ))}
        </div>
      </div>

      {!intel && !intelErr && (
        <div className="mv-cols" aria-hidden="true">
          <div className="sk mv-skel" />
          <div className="sk mv-skel" />
        </div>
      )}
      {intelErr && <div className="mv-note">{intelErr}</div>}
      {rows.length > 0 && (
        <>
          <div className="mv-cols">
            <VetoSide rows={rows} side={side} teamName={names[side - 1]} kind="pick" />
            <VetoSide rows={rows} side={side} teamName={names[side - 1]} kind="ban" />
          </div>
          <div className="mv-note">
            Edge blends both rosters' lifetime map win rates (pulled toward 50% when a
            player has few games on the map) with their last 50 matches.
            {intel.pool_source === "default" && " This room hasn't published its map pool, so the usual competitive pool is shown."}
            {" "}Small samples swing hard; treat them as hints.
          </div>
        </>
      )}

      <div className="mv-brief">
        <div className="mv-brief-head">
          <span className="mv-title">{Icon.lightbulb} Pre-match briefing</span>
          <button type="button" className="mv-brief-btn" onClick={generate} disabled={briefBusy}>
            {briefBusy ? "Writing…" : brief ? "Regenerate" : "Generate briefing"}
          </button>
        </div>
        {briefErr && <div className="mv-note err">{briefErr}</div>}
        {briefBusy && !brief && (
          <div aria-hidden="true">
            <div className="sk mv-skel-line" />
            <div className="sk mv-skel-line" />
            <div className="sk mv-skel-line short" />
          </div>
        )}
        {brief && (
          <div className="mv-brief-body" aria-live="polite">
            {String(brief.briefing || "").split("\n").filter((l) => l.trim()).map((l, i) => <p key={i}>{l}</p>)}
            <div className="mv-brief-src">
              {brief.source === "ai" ? "Written by AI from the stats above." : "Rule-based summary from the stats above."}
            </div>
          </div>
        )}
        {!brief && !briefBusy && !briefErr && (
          <div className="mv-note">
            How to beat {names[2 - side]}: dangerous players, their best maps, AWPers and entries, who is on tilt and possible smurfs.
          </div>
        )}
      </div>
    </section>
  );
}

export default function MatchRoom({ onPick }) {
  const [url, setUrl] = useState(() =>
    typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("room") || "");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState("general");

  useEffect(() => {
    if (url) scout();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function scout() {
    const v = url.trim();
    if (!v) return;
    setLoading(true);
    setError("");
    setData(null);
    try {
      const resp = await fetch(`${API_BASE}/api/matchroom/?url=${encodeURIComponent(v)}`);
      const json = await resp.json();
      if (!resp.ok) throw new Error(json.error || `Error ${resp.status}`);
      setData(json);
      if (typeof window !== "undefined" && json.match_id) {
        const u = new URL(window.location.href);
        u.searchParams.delete("url");
        u.searchParams.set("room", json.match_id);
        window.history.replaceState(window.history.state, "", u.toString());
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const p1 = data?.prob1;
  const favored = p1 != null ? (p1 >= 50 ? 1 : 2) : null;

  /* Who actually won, once there is a result to compare the forecast against.
     null while the match is unplayed, and on a draw. */
  const winner =
    data?.finished && data.team1?.score != null && data.team2?.score != null &&
    data.team1.score !== data.team2.score
      ? data.team1.score > data.team2.score ? 1 : 2
      : null;
  /* The forecast is worth more after the match, not less: "the favourite lost"
     is the single most interesting thing a scoreboard can tell you. */
  const calledIt = winner && favored ? winner === favored : null;

  /* Across both teams, so the star marks the best player in the room rather
     than the best on each side — five stars would mark nothing. */
  const topElo = data
    ? Math.max(
        0,
        ...[...data.team1.players, ...data.team2.players].map((p) => p.elo || 0),
      ) || null
    : null;

  return (
    <>
      <div className="page-hero">
        <div className="page-hero-title">
          <div className="panel-ic" style={{ width: 38, height: 38 }}>
            <span style={{ fontSize: 18, display: "grid" }}>{Icon.binoculars}</span>
          </div>
          Match Room <em>Analyzer</em>
        </div>
        <div className="page-hero-sub">
          Paste a FACEIT match room link to scout both teams — live ELO and level,
          each player's form over their last 30 matches, and an ELO-based win
          prediction.
        </div>
      </div>

      <div className="search">
        <label htmlFor="mr-room-url" className="sr-only">FACEIT match room link</label>
        <input
          id="mr-room-url"
          type="text"
          placeholder="https://www.faceit.com/en/cs2/room/1-…"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && scout()}
        />
        <button onClick={scout} disabled={loading}>{loading ? "…" : "Scout"}</button>
      </div>

      {error && <div className="state error">{error}</div>}
      {loading && <MatchRoomSkeleton />}

      {data && (
        <>
          <MapBanner data={data} />

          {/* Shown on finished rooms too. Calling it trivia after the fact was
              wrong: the forecast is how you tell a comfortable win from an
              upset, and that reading only exists once the score is in. */}
          {p1 != null && (
            <div className="mr-predict">
              <div className="mr-predict-bar">
                <div className="mr-predict-1" style={{ width: `${p1}%` }}>
                  <span>{p1}%</span>
                </div>
                <div className="mr-predict-2" style={{ width: `${100 - p1}%` }}>
                  <span>{100 - p1}%</span>
                </div>
              </div>
              <div className="mr-predict-label">
                {favored === 1 ? data.team1.name : data.team2.name} favoured
                {/* Whose number this is matters. FACEIT publishes its own
                    probability on the match object; ours is a logistic curve
                    over average ELO and knows nothing about map or roles.
                    Printing both as one anonymous percentage would pass off
                    an estimate as a measurement. */}
                {data.prob_source === "faceit" ? (
                  <span className="mr-predict-src" title="FACEIT's own win probability, published on the match">
                    by FACEIT
                  </span>
                ) : (
                  <span
                    className="mr-predict-src est"
                    title="Our estimate: a logistic curve over the average ELO gap. It doesn't know the map, the roles or who's standing in."
                  >
                    by ELO · est.
                  </span>
                )}
                {calledIt != null && (
                  <span className={`badge ${calledIt ? "badge-success" : "badge-error"} badge-soft mr-predict-verdict-b`}>
                    {calledIt ? "Called it" : "Upset"}
                  </span>
                )}
              </div>
            </div>
          )}

          {!data.finished && data.match_id && <MatchPrep data={data} />}

          {data.finished ? (
            <>
              <Awards awards={data.awards} onPick={onPick} />
              {/* Tabs rather than thirty columns. Every figure behind these
                  came in the same response as the scoreboard itself — the
                  cost of showing them is layout, not bandwidth. */}
              <div className="mr-tabs" role="tablist" aria-label="Scoreboard view">
                {SB_VIEWS.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    role="tab"
                    aria-selected={view === v.id}
                    className={`mr-tab${view === v.id ? " on" : ""}`}
                    onClick={() => setView(v.id)}
                  >
                    {v.label}
                  </button>
                ))}
              </div>
              <Scoreboard team={data.team1} side="a" onPick={onPick} view={view} />
              <Scoreboard team={data.team2} side="b" onPick={onPick} view={view} />
              <div className="hltv-note">
                The last two columns are what this site is for: each player's
                result in this match against their own average over their last 30.
                A 1.10 K/D is a good night for some of these players and a bad one
                for others — the scoreboard alone can't tell you which.
              </div>
            </>
          ) : (
            <>
              {data.cross_friends?.length > 0 && (
                <div className="mr-cross-friends">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M22 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" />
                  </svg>
                  <span>
                    Friends on opposite teams:{" "}
                    {data.cross_friends.map(([a, b]) => `${a} ↔ ${b}`).join(", ")}
                  </span>
                </div>
              )}
              <div className="mr-grid">
                <Team team={data.team1} onPick={onPick} side="a" topElo={topElo}
                      disclaimer={data.csrep?.attribution?.disclaimer} />
                <div className="mr-vs">VS</div>
                <Team team={data.team2} onPick={onPick} side="b" topElo={topElo}
                      disclaimer={data.csrep?.attribution?.disclaimer} />
              </div>
              <div className="hltv-note">
                Averages cover each player's last 30 matches; the chips are their
                last 10 results, newest first. The prediction is a logistic
                estimate from average team ELO alone — it doesn't know the map,
                the roles or who is playing on a stand-in. Treat it as a scout,
                not a lock.
                {data.csrep?.available && data.csrep.attribution && (
                  <div className="mr-csrep-note">
                    <a href={data.csrep.attribution.href} target="_blank"
                       rel="noopener noreferrer">
                      <img src={csrepLogo} alt="Data provided by CSRep" />
                    </a>
                    <span>{data.csrep.attribution.disclaimer}</span>
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
