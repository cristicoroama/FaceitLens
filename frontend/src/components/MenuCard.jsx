/*
From Uiverse.io by nazar-gavrylyk - https://uiverse.io/nazar-gavrylyk/terrible-gecko-91
MIT License, Copyright (c) nazar-gavrylyk (Nazar)
*/
import "../styles/profile-ui.css";

const PATHS = {
  pencil: (
    <>
      <path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" />
      <path d="m15 5 4 4" />
    </>
  ),
  user: (
    <>
      <path d="M2 21a8 8 0 0 1 16 0" />
      <circle r="5" cy="8" cx="10" />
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
  logout: (
    <>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <path d="m16 17 5-5-5-5" />
      <path d="M21 12H9" />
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

export function MenuIcon({ name }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {PATHS[name]}
    </svg>
  );
}

export function MenuList({ accent, children }) {
  return <ul className={`smenu-list ${accent ? "smenu-accent" : ""}`}>{children}</ul>;
}

export function MenuSep() {
  return <div className="smenu-sep" />;
}

export function MenuItem({ icon, brand, label, danger, href, external, onClick, extra }) {
  const cls = `smenu-el ${danger ? "smenu-delete" : ""} ${brand ? "smenu-brand" : ""}`;
  const inner = (
    <>
      {brand || <MenuIcon name={icon} />}
      <span className="smenu-label">{label}</span>
      {extra}
    </>
  );
  return (
    <li>
      {href ? (
        <a className={cls} href={href} onClick={onClick} {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}>{inner}</a>
      ) : (
        <button type="button" className={cls} onClick={onClick}>{inner}</button>
      )}
    </li>
  );
}

export default function MenuCard({ className = "", children, ...rest }) {
  return <div className={`smenu ${className}`} {...rest}>{children}</div>;
}
