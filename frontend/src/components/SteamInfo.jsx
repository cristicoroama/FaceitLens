function dateFrom(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleDateString("en-GB", { year: "numeric", month: "short" });
}

const IC = {
  hours: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" />
    </svg>
  ),
  vac: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2 4 5.5v5.1c0 4.9 3.4 9.5 8 10.9 4.6-1.4 8-6 8-10.9V5.5L12 2Z" />
    </svg>
  ),
  created: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <rect x="3" y="5" width="18" height="16" rx="2" /><path d="M8 3v4M16 3v4M3 10h18" />
    </svg>
  ),
};

const MIN_PER_MATCH = 45;

function estimateHours(matches) {
  return matches > 0 ? Math.round((matches * MIN_PER_MATCH) / 60) : 0;
}

export default function SteamInfo({ steam, matches = 0 }) {
  const est = estimateHours(matches);
  const estTitle = `Estimated from ${matches.toLocaleString()} matches found on FACEIT, using roughly ${MIN_PER_MATCH} minutes per match. Real Steam hours are private.`;
  if (!steam) {
    return (
      <div className="state">
        Steam data not available. The site owner needs to set a Steam API key
        (or the profile is private).
      </div>
    );
  }
  const clean = !steam.vac_banned;
  return (
    <div className="panel">
      <div className="panel-head">
        <div className="panel-ic">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <circle cx="12" cy="12" r="9" /><circle cx="15" cy="9" r="2.5" /><path d="M3.4 14.5 9 17a2.8 2.8 0 1 0 3.4-3.9l3-2.8" />
          </svg>
        </div>
        <div className="panel-title">Steam Account</div>
      </div>

      <div className="dstats">
        <div className="dstat">
          <div className="dstat-fig">{IC.hours}</div>
          {steam.hours_cs2 == null && est > 0 ? (
            <>
              <div className="dstat-title" title={estTitle}>
                Est. CS2 hours <span className="scard-info" aria-label={estTitle} tabIndex={0}>i</span>
              </div>
              <div className="dstat-value" title={estTitle}>~{est.toLocaleString()}</div>
              <div className="dstat-desc">from {matches.toLocaleString()} FACEIT matches</div>
            </>
          ) : (
            <>
              <div className="dstat-title">CS2 hours</div>
              <div className="dstat-value">{steam.hours_cs2 != null ? steam.hours_cs2.toLocaleString() : "—"}</div>
              <div className="dstat-desc">{steam.hours_cs2 != null ? "From Steam" : "Private on Steam"}</div>
            </>
          )}
        </div>
        <div className="dstat">
          <div className="dstat-fig" style={{ color: clean ? "var(--win)" : "var(--loss)" }}>{IC.vac}</div>
          <div className="dstat-title">VAC status</div>
          <div className="dstat-value" style={{ color: clean ? "var(--win)" : "var(--loss)" }}>{clean ? "Clean" : "VAC"}</div>
          <div className="dstat-desc">{steam.vac_count ? `${steam.vac_count} ban(s) on record` : "No bans on record"}</div>
        </div>
        <div className="dstat">
          <div className="dstat-fig">{IC.created}</div>
          <div className="dstat-title">Account created</div>
          <div className="dstat-value">{dateFrom(steam.created)}</div>
          <div className="dstat-desc">{steam.created ? `${Math.max(0, Math.floor((Date.now() / 1000 - steam.created) / 31557600))} years ago` : "Unknown"}</div>
        </div>
      </div>

      {steam.profile_url && (
        <a className="act-btn" href={steam.profile_url} target="_blank" rel="noopener noreferrer">
          Open Steam profile →
        </a>
      )}
    </div>
  );
}
