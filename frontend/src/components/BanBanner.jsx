import { fmtDay } from "../lib/account-api.js";

export default function BanBanner({ bans }) {
  if (!bans || bans.length === 0) return null;
  const b = bans[0];
  const until = fmtDay(b.ends_at);
  const more = bans.length - 1;
  return (
    <div className="ban-banner alert alert-error alert-soft" role="note" aria-label="Active FACEIT ban">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
      </svg>
      <div className="ban-banner-body">
        <b>Active FACEIT ban</b>
        <span>
          {b.reason || b.type || "banned"}
          {b.reason && b.type && <> · {b.type}</>}
          {until && <> · until {until}</>}
          {more > 0 && <> · +{more} more</>}
        </span>
      </div>
    </div>
  );
}
