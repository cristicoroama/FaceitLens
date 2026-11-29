/*
From Uiverse.io by JohnnyCSilva - https://uiverse.io/JohnnyCSilva/bad-cheetah-74
MIT License, Copyright (c) JohnnyCSilva (João Silva)
*/
import { useEffect, useRef, useState } from "react";
import { requestJson, STEAM_LOGIN_URL, FACEIT_LOGIN_URL } from "../lib/account-api.js";
import { SteamIcon, FaceitIcon } from "./BrandIcons.jsx";
import useFocusTrap from "../hooks/useFocusTrap.js";
import "../styles/auth-form.css";

const TITLES = {
  login: "Sign in",
  register: "Create account",
  forgot: "Reset password",
  reset: "Choose a new password",
  sent: "Check your inbox",
};

function post(path, body) {
  return requestJson(path, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function MailIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="20" viewBox="0 0 32 32" height="20" aria-hidden="true">
      <path d="m30.853 13.87a15 15 0 0 0 -29.729 4.082 15.1 15.1 0 0 0 12.876 12.918 15.6 15.6 0 0 0 2.016.13 14.85 14.85 0 0 0 7.715-2.145 1 1 0 1 0 -1.031-1.711 13.007 13.007 0 1 1 5.458-6.529 2.149 2.149 0 0 1 -4.158-.759v-10.856a1 1 0 0 0 -2 0v1.726a8 8 0 1 0 .2 10.325 4.135 4.135 0 0 0 7.83.274 15.2 15.2 0 0 0 .823-7.455zm-14.853 8.13a6 6 0 1 1 6-6 6.006 6.006 0 0 1 -6 6z" />
    </svg>
  );
}

function LockIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="20" viewBox="-64 0 512 512" height="20" aria-hidden="true">
      <path d="m336 512h-288c-26.453125 0-48-21.523438-48-48v-224c0-26.476562 21.546875-48 48-48h288c26.453125 0 48 21.523438 48 48v224c0 26.476562-21.546875 48-48 48zm-288-288c-8.8125 0-16 7.167969-16 16v224c0 8.832031 7.1875 16 16 16h288c8.8125 0 16-7.167969 16-16v-224c0-8.832031-7.1875-16-16-16zm0 0" />
      <path d="m304 224c-8.832031 0-16-7.167969-16-16v-80c0-52.929688-43.070312-96-96-96s-96 43.070312-96 96v80c0 8.832031-7.167969 16-16 16s-16-7.167969-16-16v-80c0-70.59375 57.40625-128 128-128s128 57.40625 128 128v80c0 8.832031-7.167969 16-16 16zm0 0" />
    </svg>
  );
}

function UserIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" />
    </svg>
  );
}

export default function AuthModal({ open, initialMode = "login", reset = null, notice = "", onClose }) {
  const [mode, setMode] = useState(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [remember, setRemember] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState(notice);
  const [unverified, setUnverified] = useState(false);
  const boxRef = useRef(null);

  useFocusTrap(boxRef, open, { onEscape: onClose, initialFocus: "input" });

  useEffect(() => {
    if (open) {
      setMode(initialMode);
      setError("");
      setInfo(notice);
      setUnverified(false);
    }
  }, [open, initialMode, notice]);

  if (!open) return null;

  function go(next) {
    setMode(next);
    setError("");
    setInfo("");
    setUnverified(false);
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setInfo("");
    try {
      if (mode === "login") {
        await post("/api/auth/email/login/", { email, password, remember });
        window.location.reload();
        return;
      }
      if (mode === "register") {
        const r = await post("/api/auth/email/register/", { email, password, name });
        setMode("sent");
        setInfo(r.verify_sent
          ? `We sent a confirmation link to ${email}. Open it to activate your account.`
          : "Your account was created, but the confirmation email could not be sent right now. Try \"Resend email\" in a minute.");
      } else if (mode === "forgot") {
        await post("/api/auth/email/forgot/", { email });
        setMode("sent");
        setInfo(`If an account exists for ${email}, a reset link is on its way.`);
      } else if (mode === "reset") {
        await post("/api/auth/email/reset/", { uid: reset?.uid, token: reset?.token, password });
        window.location.replace(window.location.pathname);
        return;
      }
    } catch (err) {
      setError(err.message);
      setUnverified(Boolean(err.body?.unverified));
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setBusy(true);
    setError("");
    try {
      await post("/api/auth/email/resend/", { email });
      setInfo(`A new confirmation link was sent to ${email}.`);
      setUnverified(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const showEmail = mode === "login" || mode === "register" || mode === "forgot";
  const showPassword = mode === "login" || mode === "register" || mode === "reset";

  return (
    <div className="af-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="af-form" ref={boxRef} onSubmit={submit} role="dialog" aria-modal="true" aria-label={TITLES[mode]}>
        <div className="af-head">
          <span className="af-title">{TITLES[mode]}</span>
          <button type="button" className="af-x" onClick={onClose} aria-label="Close">×</button>
        </div>

        {info && <p className="af-info">{info}</p>}
        {error && <p className="af-error" role="alert">{error}</p>}

        {mode === "register" && (
          <>
            <div className="af-flex-column"><label htmlFor="af-name">Display name</label></div>
            <div className="af-inputForm">
              <UserIcon />
              <input id="af-name" placeholder="How should we call you?" className="af-input" type="text" value={name} onChange={(e) => setName(e.target.value)} maxLength={40} autoComplete="nickname" />
            </div>
          </>
        )}

        {showEmail && (
          <>
            <div className="af-flex-column"><label htmlFor="af-email">Email</label></div>
            <div className="af-inputForm">
              <MailIcon />
              <input id="af-email" placeholder="Enter your Email" className="af-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            </div>
          </>
        )}

        {showPassword && (
          <>
            <div className="af-flex-column"><label htmlFor="af-pass">{mode === "reset" ? "New password" : "Password"}</label></div>
            <div className="af-inputForm">
              <LockIcon />
              <input
                id="af-pass"
                placeholder={mode === "login" ? "Enter your Password" : "At least 8 characters"}
                className="af-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={mode === "login" ? undefined : 8}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
              />
            </div>
          </>
        )}

        {mode === "login" && (
          <div className="af-flex-row">
            <div>
              <input id="af-remember" type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
              <label htmlFor="af-remember">Remember me </label>
            </div>
            <button type="button" className="af-span af-link" onClick={() => go("forgot")}>Forgot password?</button>
          </div>
        )}

        {unverified && (
          <button type="button" className="af-span af-link af-resend" onClick={resend} disabled={busy}>Resend confirmation email</button>
        )}

        {mode !== "sent" && (
          <button className="af-button-submit" type="submit" disabled={busy}>
            {busy ? <span className="loading loading-infinity loading-md" aria-label="Loading" /> : {
              login: "Sign In",
              register: "Sign Up",
              forgot: "Send reset link",
              reset: "Save new password",
            }[mode]}
          </button>
        )}

        {mode === "login" && (
          <p className="af-p">Don&apos;t have an account? <button type="button" className="af-span af-link" onClick={() => go("register")}>Sign Up</button></p>
        )}
        {(mode === "register" || mode === "forgot" || mode === "sent") && (
          <p className="af-p">Already have an account? <button type="button" className="af-span af-link" onClick={() => go("login")}>Sign In</button></p>
        )}

        {(mode === "login" || mode === "register") && (
          <>
            <p className="af-p af-line">Or With</p>
            <div className="af-flex-row">
              <a className="af-btn" href={STEAM_LOGIN_URL}>
                <SteamIcon size={20} />
                Steam
              </a>
              <a className="af-btn" href={FACEIT_LOGIN_URL}>
                <FaceitIcon size={18} />
                FACEIT
              </a>
            </div>
          </>
        )}
      </form>
    </div>
  );
}
