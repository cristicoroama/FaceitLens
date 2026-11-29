import { useState, useEffect, useRef } from "react";

import { SteamIcon, FaceitIcon } from "./BrandIcons.jsx";
import SteamLoaderIcon from "./SteamLoaderIcon.jsx";
import AuthModal from "./AuthModal.jsx";
import "../styles/login-button.css";
import { Icon } from "../icons.jsx";
import { useFaceitLogin, FACEIT_LOGIN_URL, STEAM_LOGIN_URL } from "../lib/account-api.js";

/**
 * Topbar account widget.
 * Signed out: "Sign in with Steam" button (redirects to the backend OpenID flow).
 * Signed in: avatar + name with a small dropdown (sign out).
 */
export default function AccountMenu({ user, onLogout, onSettings, onMyProfile, onMyGameProfile }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const triggerRef = useRef(null);
  const faceitEnabled = useFaceitLogin();
  const [auth, setAuth] = useState({ open: false, mode: "login", reset: null, notice: "" });

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const uid = params.get("reset_uid");
    const token = params.get("reset_token");
    if (uid && token) {
      window.history.replaceState(null, "", window.location.pathname);
      setAuth({ open: true, mode: "reset", reset: { uid, token }, notice: "" });
      return;
    }
    const login = params.get("login");
    if (login === "verify_failed") {
      setAuth({ open: true, mode: "login", reset: null, notice: "That confirmation link is invalid or expired. Sign in to get a new one." });
    } else if (login === "already_verified") {
      setAuth({ open: true, mode: "login", reset: null, notice: "Your email is already confirmed. Sign in with your password." });
    }
  }, []);

  useEffect(() => {
    function onDoc(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    function onKey(e) {
      if (e.key === "Escape") {
        setOpen((o) => {
          if (o) triggerRef.current?.focus();
          return false;
        });
      }
    }
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  if (!user) {
    return (
      <div className="acc-signin">
        {/*
        From Uiverse.io by ICX40 - https://uiverse.io/ICX40/weak-turtle-25
        MIT License, Copyright (c) ICX40 (Eyad Kadry)
        */}
        <button
          type="button"
          className="lx-btn"
          onClick={() => setAuth({ open: true, mode: "login", reset: null, notice: "" })}
          aria-label="Sign in with email"
          title="Sign in or create an account"
        >
          <span className="lx-fill" aria-hidden="true">
            <svg fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M14 5l7 7m0 0l-7 7m7-7H3" />
            </svg>
          </span>
          <span className="lx-label" aria-hidden="true">Log in</span>
          <span className="lx-ghost">Log in</span>
        </button>
        <AuthModal
          open={auth.open}
          initialMode={auth.mode}
          reset={auth.reset}
          notice={auth.notice}
          onClose={() => setAuth((a) => ({ ...a, open: false }))}
        />
        <a className="tb-btn steam-login" href={STEAM_LOGIN_URL} aria-label="Sign in with Steam">
          <SteamLoaderIcon size={20} />
          <span className="steam-login-label">Sign in with Steam</span>
        </a>
        {faceitEnabled && (
          <a
            className="tb-btn faceit-login-sm"
            href={FACEIT_LOGIN_URL}
            aria-label="Sign in with FACEIT"
            title="Sign in with FACEIT"
          >
            <FaceitIcon size={14} />
            <span className="steam-login-label">FACEIT</span>
          </a>
        )}
      </div>
    );
  }

  return (
    <div className="acc-menu" ref={ref}>
      <button
        ref={triggerRef}
        type="button"
        className="tb-btn acc-trigger"
        onClick={() => setOpen((o) => !o)}
        title={user.name}
        aria-expanded={open}
        aria-controls="acc-pop"
        aria-label={`Account menu for ${user.name}`}
      >
        {user.avatar ? (
          <img className="acc-avatar" src={user.avatar} alt={user.name} />
        ) : (
          <span className="acc-avatar ph">{(user.name || "?").slice(0, 2).toUpperCase()}</span>
        )}
        <span className="acc-name">{user.name}</span>
        <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open && (
        <div className="acc-pop" id="acc-pop" aria-label="Account">
          <div className="acc-pop-head">
            {user.avatar && <img className="acc-avatar lg" src={user.avatar} alt="" />}
            <div>
              <div className="acc-pop-name">{user.name}</div>
              <div className="acc-pop-sub">
                {user.profile?.handle ? `@${user.profile.handle}` : "Signed in with Steam"}
              </div>
            </div>
          </div>

          {user.profile?.handle && (
            <button
              className="theme-opt"
              onClick={() => { setOpen(false); onMyProfile?.(user.profile.handle); }}
            >
              {Icon.personCheck}
              My profile
              {user.profile.faceit_verified && <span className="acc-verified" title="FACEIT linked">✓</span>}
            </button>
          )}
          <button className="theme-opt" onClick={() => { setOpen(false); onSettings?.(); }}>
            {Icon.sliders}
            Settings
          </button>

          {/* Your own tracked profile.
              Signing in needs Steam only, so a player with no FACEIT account
              had no way to reach their own page from here — the FACEIT entry
              simply did not render for them. This one adapts: the FACEIT
              profile when an account is linked, the Steam-first profile
              otherwise, which is the same page a visitor would land on. */}
          {(user.profile?.faceit_nickname || user.steamid) && (
            <button
              className="theme-opt"
              onClick={() => { setOpen(false); onMyGameProfile?.(); }}
            >
              {user.profile?.faceit_nickname
                ? <FaceitIcon size={14} />
                : <SteamIcon size={14} />}
              {user.profile?.faceit_nickname ? "My FACEIT stats →" : "My CS2 profile →"}
            </button>
          )}

          {faceitEnabled && !user.profile?.faceit_verified && (
            <a className="theme-opt" href={FACEIT_LOGIN_URL}>
              <FaceitIcon size={14} />
              Link FACEIT account
            </a>
          )}

          {user.steamid && (
            <a
              className="theme-opt"
              href={`https://steamcommunity.com/profiles/${user.steamid}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <SteamIcon size={14} />
              Steam profile →
            </a>
          )}
          <button
            className="theme-opt acc-logout"
            onClick={() => { setOpen(false); onLogout(); }}
          >
            {Icon.boxArrowUpRight}
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
