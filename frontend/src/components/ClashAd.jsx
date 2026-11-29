import { CLASH_LINK } from "../links.js";
import "../styles/clash-ad.css";

const REDIRECT = encodeURIComponent(CLASH_LINK);

function src(name, w, h) {
  return `https://clash.gg/embed-ad/${name}?initialWidth=${w}&initialHeight=${h}&redirect=${REDIRECT}`;
}

function Frame({ name, w, h, className }) {
  return (
    <iframe
      className={`clash-frame ${className || ""}`}
      title="clash.gg"
      src={src(name, w, h)}
      width={w}
      height={h}
      loading="lazy"
      sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
      referrerPolicy="no-referrer-when-downgrade"
      style={{ aspectRatio: `${w} / ${h}` }}
    />
  );
}

function Tag() {
  return <span className="clash-tag">Sponsored · 18+</span>;
}

export function ClashBanner() {
  return (
    <div className="clash-ad">
      <Tag />
      <Frame name="Fort-Knox" w={970} h={90} className="clash-wide" />
      <Frame name="Wealth" w={300} h={100} className="clash-narrow" />
    </div>
  );
}

export function ClashRect() {
  return (
    <div className="clash-ad clash-rect">
      <Tag />
      <Frame name="Tomb-Raid" w={300} h={250} />
    </div>
  );
}
