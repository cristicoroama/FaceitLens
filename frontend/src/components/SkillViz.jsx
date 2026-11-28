import { useState } from "react";
import "../styles/skill-viz.css";

export const TIERS = [
  { min: 0, label: "Weak", cls: "rs-1" },
  { min: 25, label: "Below average", cls: "rs-2" },
  { min: 45, label: "Average", cls: "rs-3" },
  { min: 65, label: "Great", cls: "rs-4" },
  { min: 82, label: "Elite", cls: "rs-5" },
];

export function tierOf(v) {
  let t = TIERS[0];
  for (const x of TIERS) if (v >= x.min) t = x;
  return t;
}

const COLOR = { "rs-1": "var(--rs-1)", "rs-2": "var(--rs-2)", "rs-3": "var(--rs-3)", "rs-4": "var(--rs-4)", "rs-5": "var(--rs-5)" };

function polar(cx, cy, r, deg) {
  const a = (deg * Math.PI) / 180;
  return [cx + r * Math.cos(a), cy - r * Math.sin(a)];
}

function arc(cx, cy, r, from, to) {
  const [x1, y1] = polar(cx, cy, r, 180 - from * 1.8);
  const [x2, y2] = polar(cx, cy, r, 180 - to * 1.8);
  return `M ${x1} ${y1} A ${r} ${r} 0 0 1 ${x2} ${y2}`;
}

export function Gauge({ value }) {
  const v = Math.max(0, Math.min(100, Number(value) || 0));
  const t = tierOf(v);
  const cx = 130, cy = 128, r = 98;
  const bounds = TIERS.map((x, i) => [x.min, TIERS[i + 1]?.min ?? 100, x]);
  const [mx, my] = polar(cx, cy, r, 180 - v * 1.8);
  return (
    <div className="sv-gauge">
      <svg viewBox="0 0 260 150" role="img" aria-label={`Overall ${v} of 100, ${t.label}`}>
        <path d={arc(cx, cy, r, 0, 100)} className="sv-track" />
        {bounds.map(([a, b, x]) => (
          <path
            key={x.cls}
            d={arc(cx, cy, r, a + 0.8, b - 0.8)}
            className={`sv-seg ${v >= a ? "on" : ""}`}
            style={{ stroke: COLOR[x.cls] }}
          />
        ))}
        {TIERS.slice(1).map((x) => {
          const [lx, ly] = polar(cx, cy, r + 17, 180 - x.min * 1.8);
          return <text key={x.cls} x={lx} y={ly} className="sv-tick">{x.min}</text>;
        })}
        <circle cx={mx} cy={my} r="8" className="sv-marker" style={{ fill: COLOR[t.cls] }} />
      </svg>
      <div className="sv-gauge-mid">
        <b>{v}</b>
        <span className={t.cls}>{t.label}</span>
      </div>
    </div>
  );
}

export function Radar({ ratings }) {
  const [hover, setHover] = useState(null);
  const axes = ratings || [];
  const n = axes.length;
  if (n < 3) return null;
  const cx = 160, cy = 150, R = 100;
  const angle = (i) => 90 - (360 / n) * i;
  const pt = (i, s) => polar(cx, cy, (R * Math.max(0, Math.min(100, s))) / 100, angle(i));
  const shape = axes.map((a, i) => pt(i, a.score ?? 0).join(",")).join(" ");
  return (
    <div className="sv-radar">
      <svg viewBox="-70 0 460 300" role="img" aria-label="Skill profile">
        {[25, 50, 75, 100].map((ring) => (
          <polygon
            key={ring}
            className="sv-ring"
            points={axes.map((_, i) => pt(i, ring).join(",")).join(" ")}
          />
        ))}
        {axes.map((_, i) => {
          const [x, y] = pt(i, 100);
          return <line key={i} x1={cx} y1={cy} x2={x} y2={y} className="sv-axis" />;
        })}
        <polygon points={shape} className="sv-shape" />
        {axes.map((a, i) => {
          const [x, y] = pt(i, a.score ?? 0);
          const missing = a.score == null;
          const t = tierOf(a.score ?? 0);
          return (
            <circle
              key={a.key}
              cx={x}
              cy={y}
              r={hover === i ? 7 : 5}
              className={`sv-dot ${missing ? "missing" : ""}`}
              style={{ fill: missing ? "var(--bg-elev-2)" : COLOR[t.cls] }}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
            />
          );
        })}
        {axes.map((a, i) => {
          const [x, y] = polar(cx, cy, R + 26, angle(i));
          const anchor = Math.abs(x - cx) < 8 ? "middle" : x > cx ? "start" : "end";
          const t = tierOf(a.score ?? 0);
          return (
            <g key={a.key} className={`sv-lab ${hover === i ? "on" : ""}`}>
              <text x={x} y={y - 5} textAnchor={anchor} className="sv-lab-name">{a.label}</text>
              <text x={x} y={y + 11} textAnchor={anchor} className={`sv-lab-val ${a.score == null ? "" : t.cls}`}>
                {a.score == null ? "n/a" : `${a.score} · ${t.label}`}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function TierLegend({ value }) {
  const t = tierOf(Number(value) || 0);
  return (
    <div className="sv-legend">
      {TIERS.map((x) => (
        <span key={x.cls} className={x.cls === t.cls ? "on" : ""}>
          <i style={{ background: COLOR[x.cls] }} />
          {x.label}
        </span>
      ))}
    </div>
  );
}
