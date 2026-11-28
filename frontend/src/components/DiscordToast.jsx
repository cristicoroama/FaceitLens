import { useEffect, useState } from "react";
import { DiscordIcon } from "./BrandIcons.jsx";
import { localePath, makeT } from "../i18n.js";
import { isPlainClick } from "../shell-utils.js";
import "../styles/home-players.css";

const KEY = "fl_discord_toast";
const SNOOZE_MS = 10 * 24 * 60 * 60 * 1000;

function snoozed() {
  try {
    const v = Number(localStorage.getItem(KEY) || 0);
    return v && Date.now() - v < SNOOZE_MS;
  } catch {
    return false;
  }
}

function snooze() {
  try { localStorage.setItem(KEY, String(Date.now())); } catch { return; }
}

export default function DiscordToast({ lang, onOpen, hidden }) {
  const t = makeT(lang);
  const [show, setShow] = useState(false);
  const [out, setOut] = useState(false);

  useEffect(() => {
    if (hidden || snoozed()) return undefined;
    const timer = setTimeout(() => setShow(true), 5000);
    return () => clearTimeout(timer);
  }, [hidden]);

  if (!show || hidden) return null;

  function close() {
    snooze();
    setOut(true);
    setTimeout(() => setShow(false), 220);
  }

  return (
    <div className={`dtoast ${out ? "out" : ""}`} role="complementary" aria-label={t("home.discordTitle")}>
      <span className="dtoast-ic" aria-hidden="true"><DiscordIcon size={20} /></span>
      <a
        className="dtoast-txt"
        href={localePath(lang, "/discordbot")}
        onClick={(e) => {
          if (!isPlainClick(e)) return;
          e.preventDefault();
          snooze();
          setShow(false);
          onOpen();
        }}
      >
        <span className="dtoast-tag">{t("home.new")}</span>
        <b>{t("home.discordTitle")}</b>
        <span>{t("home.discordDesc")}</span>
        <span className="dtoast-go">{t("home.discordGo")}</span>
      </a>
      <button className="dtoast-x" onClick={close} aria-label={t("dtoast.close")}>×</button>
    </div>
  );
}
