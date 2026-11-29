/*
From Uiverse.io by nazar-gavrylyk - https://uiverse.io/nazar-gavrylyk/terrible-gecko-91
MIT License, Copyright (c) nazar-gavrylyk (Nazar)
*/
import "../styles/profile-ui.css";

const ICONS = {
  pencil: (
    <>
      <path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" />
      <path d="m15 5 4 4" />
    </>
  ),
  userPlus: (
    <>
      <path d="M2 21a8 8 0 0 1 13.292-6" />
      <circle r="5" cy="8" cx="10" />
      <path d="M19 16v6" />
      <path d="M22 19h-6" />
    </>
  ),
  settings: (
    <>
      <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
      <circle r="3" cy="12" cx="12" />
    </>
  ),
  trash: (
    <>
      <path d="M3 6h18" />
      <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6" />
      <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />
      <line y2="17" y1="11" x2="10" x1="10" />
      <line y2="17" y1="11" x2="14" x1="14" />
    </>
  ),
  users: (
    <>
      <path d="M18 21a8 8 0 0 0-16 0" />
      <circle r="5" cy="8" cx="10" />
      <path d="M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3" />
    </>
  ),
};

function Item({ icon, label, danger, onClick }) {
  return (
    <li>
      <button type="button" className={`smenu-el ${danger ? "smenu-delete" : ""}`} onClick={onClick}>
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          {ICONS[icon]}
        </svg>
        <span className="smenu-label">{label}</span>
      </button>
    </li>
  );
}

function jump(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export default function SettingsMenu({ publicHref }) {
  return (
    <nav className="smenu" aria-label="Settings sections">
      <ul className="smenu-list">
        <Item icon="pencil" label="Edit profile" onClick={() => jump("ps-sec-profile")} />
        <Item icon="userPlus" label="Link FACEIT" onClick={() => jump("ps-sec-faceit")} />
      </ul>
      <div className="smenu-sep" />
      <ul className="smenu-list">
        <Item icon="settings" label="Visibility" onClick={() => jump("ps-sec-visibility")} />
        <Item icon="trash" label="Delete account" danger onClick={() => jump("ps-sec-delete")} />
      </ul>
      <div className="smenu-sep" />
      <ul className="smenu-list">
        <Item icon="users" label="Public page" onClick={() => { window.location.href = publicHref; }} />
      </ul>
    </nav>
  );
}
