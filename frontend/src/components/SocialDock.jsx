import { GITHUB_REPO, TELEGRAM_URL, CONTACT_EMAIL, COFFEE_URL, DISCORD_INVITE } from "../links.js";
import { TelegramIcon, GitHubIcon, MailIcon, DiscordIcon } from "./BrandIcons.jsx";

/**
 * Floating brand links, pinned bottom-right on every page.
 *
 * Four of these five also live in the top bar. Rather than show both — two
 * copies of one row on every page is noise, not emphasis — the CSS shows
 * exactly one at a time: this dock from 900px up, the top-bar row below it. A
 * fixed dock on a phone would sit on top of the content it should sit beside.
 */
const LINKS = [
  { key: "discord", label: "Join our Discord", href: DISCORD_INVITE, icon: <DiscordIcon size={26} /> },
  { key: "telegram", label: "Telegram", href: TELEGRAM_URL, icon: <TelegramIcon size={26} /> },
  { key: "github", label: "Source on GitHub", href: GITHUB_REPO, icon: <GitHubIcon size={26} /> },
  { key: "mail", label: `Email — ${CONTACT_EMAIL}`, href: `mailto:${CONTACT_EMAIL}`, icon: <MailIcon size={26} /> },
  { key: "coffee", label: "Buy me a coffee", href: COFFEE_URL, icon: <CoffeeIcon size={26} /> },
];

export function CoffeeIcon({ size = 16 }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor"
         strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 9h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V9z" />
      <path d="M17 10h1.6a2.4 2.4 0 0 1 0 4.8H17" />
      <path d="M7 2.5v2.2M11 2.5v2.2M15 2.5v2.2" />
    </svg>
  );
}

export default function SocialDock() {
  return (
    <div className="sdock sdock-v2" aria-label="Contact and community links">
      {/*
      From Uiverse.io by Itskrish01 - https://uiverse.io/Itskrish01/modern-mouse-31
      MIT License, Copyright (c) Itskrish01 (itsKrish01)
      */}
      <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
        <defs>
          <clipPath id="sdSquircleClip" clipPathUnits="objectBoundingBox">
            <path d="M 0,0.5 C 0,0 0,0 0.5,0 S 1,0 1,0.5 1,1 0.5,1 0,1 0,0.5" />
          </clipPath>
        </defs>
      </svg>
      <div className="sd2-glass" aria-hidden="true" />
      <div className="sd2-row">
        {LINKS.map((l) => (
          <a
            key={l.key}
            className={`sd2-tile sd2-${l.key}`}
            href={l.href}
            {...(l.href.startsWith("mailto:")
              ? {}
              : { target: "_blank", rel: "noopener noreferrer" })}
            title={l.label}
            aria-label={l.label}
          >
            {l.icon}
          </a>
        ))}
      </div>
    </div>
  );
}
