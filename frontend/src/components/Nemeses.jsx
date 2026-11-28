function initials(name) {
  return (name || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || "?";
}

/** Rivals faced most often. win_rate is the PLAYER's win rate vs them —
    low = they own you. */
export default function Nemeses({ nemeses, onPick }) {
  if (!nemeses || nemeses.length === 0) return null;
  return (
    <div className="panel">
      <div className="panel-head">
        <div className="panel-ic">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14.5 17.5 3 6V3h3l11.5 11.5M13 19l6-6M16 16l4 4M19 21l2-2M14.5 6.5 18 3h3v3l-3.5 3.5M5 14l4 4M7 17l-3 3M3 19l2 2" />
          </svg>
        </div>
        <div className="panel-title">Nemeses</div>
        <div className="panel-sub">rivals you meet most</div>
      </div>
      <div className="lrows stagger">
        {nemeses.map((n, i) => {
          const wr = Number(n.win_rate) || 0; // player's WR vs this rival
          const color = wr >= 50 ? "var(--win)" : "var(--loss)";
          return (
            <div
              className={`lrow ${onPick ? "lrow-click" : ""}`}
              key={n.nickname}
              onClick={onPick ? () => onPick(n.nickname) : undefined}
            >
              <span className="lrow-rank">#{i + 1}</span>
              {n.avatar ? (
                <img className="lrow-ava img" src={n.avatar} alt="" loading="lazy"
                  onError={(e) => { e.currentTarget.style.display = "none"; }} />
              ) : (
                <div className="lrow-ava">{initials(n.nickname)}</div>
              )}
              <div className="lrow-main">
                <div className="lrow-name">{n.nickname}</div>
                <div className="lrow-track">
                  <div className="lrow-fill" style={{ width: `${wr}%`, background: color }} />
                </div>
              </div>
              <div className="lrow-side">
                <div className="lrow-big" style={{ color }}>{n.win_rate}%</div>
                <div className="lrow-dim">{n.games} faced</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
