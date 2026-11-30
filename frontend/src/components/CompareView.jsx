import { FaceitLevel } from "./RankIcons.jsx";
import StatsPlayerLink from "./StatsPlayerLink.jsx";
import "../styles/stats.css";

const ROWS = [
  { key: "elo", label: "ELO", better: "high" },
  { key: "skill_level", label: "Level", better: "high" },
  { key: "matches", label: "Matches", stat: true, better: null },
  { key: "win_rate", label: "Win Rate", stat: true, better: "high", suffix: "%" },
  { key: "avg_kd", label: "Avg K/D", stat: true, better: "high" },
  { key: "avg_hs", label: "Avg HS", stat: true, better: "high", suffix: "%" },
  { key: "current_win_streak", label: "Win Streak", stat: true, better: "high" },
  { key: "longest_win_streak", label: "Best Streak", stat: true, better: "high" },
];

function raw(player, row) {
  const v = row.stat ? player.stats?.[row.key] : player[row.key];
  return v == null || v === "" ? null : v;
}

function initials(name) {
  return (name || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || "?";
}

/** Index(es) of the best value in a row (ties highlight all). */
function bestIndexes(players, row) {
  if (!row.better) return new Set();
  const nums = players.map((p) => {
    const v = parseFloat(raw(p, row));
    return isNaN(v) ? null : v;
  });
  const valid = nums.filter((n) => n != null);
  if (valid.length < 2) return new Set();
  const target = row.better === "high" ? Math.max(...valid) : Math.min(...valid);
  const out = new Set();
  nums.forEach((n, i) => { if (n === target) out.add(i); });
  return out.size === valid.length ? new Set() : out;
}

export default function CompareView({ players, onPick }) {
  /* `players` must be an array of player objects.
     Guarded rather than assumed: this component is rendered from three places
     now, and when one of them passed a bare nickname string the `.filter` call
     below threw and took the entire page white — a crash for a prop mistake,
     in a component whose worst case should be rendering nothing. */
  const list = Array.isArray(players) ? players.filter(Boolean) : [];
  if (list.length < 2) return null;

  return (
    <div className="cmp">
      <div className="cmp-grid" style={{ "--cols": list.length }} role="table" aria-label="Player comparison">
        <div className="cmp-line" role="row" style={{ display: "contents" }}>
          <div className="cmp-cell cmp-corner" role="columnheader">
            <span className="sr-only">Stat</span>
          </div>
          {list.map((p, i) => (
            <div className="cmp-head" key={p.nickname} style={{ "--i": i }} role="columnheader">
              <StatsPlayerLink
                nickname={p.nickname}
                onPick={onPick}
                className="cmp-head-inner"
                title={`Open ${p.nickname}`}
              >
                {p.avatar ? (
                  <img className="cmp-ava" src={p.avatar} alt="" />
                ) : (
                  <span className="cmp-ava ph" aria-hidden="true">{initials(p.nickname)}</span>
                )}
                <span className="cmp-head-name">{p.nickname}</span>
                <FaceitLevel level={p.skill_level || 1} size={22} />
              </StatsPlayerLink>
            </div>
          ))}
        </div>

        {/* metric rows */}
        {ROWS.map((row) => {
          const best = bestIndexes(list, row);
          return (
            <div className="cmp-line" key={row.key} style={{ display: "contents" }} role="row">
              <div className="cmp-cell cmp-label" role="rowheader">{row.label}</div>
              {list.map((p, i) => {
                const v = raw(p, row);
                return (
                  <div className={`cmp-cell cmp-val ${best.has(i) ? "best" : ""}`} key={p.nickname} role="cell">
                    {v ?? "—"}{v != null && row.suffix ? row.suffix : ""}
                    {best.has(i) && (
                      <>
                        <span className="cmp-crown" aria-hidden="true">▲</span>
                        <span className="sr-only">best</span>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}
