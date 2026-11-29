/*
From Uiverse.io by Yaya12085 - https://uiverse.io/Yaya12085/grumpy-fox-39
MIT License, Copyright (c) Yaya12085 (Yaya Mohamed)
*/
import { useRef, useState } from "react";
import { requestJson } from "../lib/account-api.js";
import useFocusTrap from "../hooks/useFocusTrap.js";
import "../styles/delete-account.css";

export default function DeleteAccount() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const boxRef = useRef(null);

  useFocusTrap(boxRef, open, { onEscape: () => !busy && setOpen(false) });

  async function confirm() {
    setBusy(true);
    setError("");
    try {
      await requestJson("/api/auth/delete/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm: "DELETE" }),
      });
      window.location.href = "/";
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <div className="da-zone">
      <div className="da-zone-text">
        <div className="ps-label">Delete account</div>
        <p className="ps-hint">Permanently remove your account and everything saved with it: profile, favorites, Pick&apos;em picks and leagues, notifications, goals and linked Discord.</p>
      </div>
      <button type="button" className="da-open" onClick={() => setOpen(true)}>Delete account</button>

      {open && (
        <div className="da-backdrop" onMouseDown={(e) => e.target === e.currentTarget && !busy && setOpen(false)}>
          <div className="da-card" ref={boxRef} role="alertdialog" aria-modal="true" aria-labelledby="da-title" aria-describedby="da-msg">
            <div className="da-header">
              <div className="da-image">
                <svg aria-hidden="true" stroke="currentColor" strokeWidth="1.5" viewBox="0 0 24 24" fill="none">
                  <path d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" strokeLinejoin="round" strokeLinecap="round" />
                </svg>
              </div>
              <div className="da-content">
                <span className="da-title" id="da-title">Delete account</span>
                <p className="da-message" id="da-msg">
                  Are you sure you want to delete your account? All of your data will be permanently removed. This action cannot be undone.
                </p>
                {error && <p className="da-error" role="alert">{error}</p>}
              </div>
              <div className="da-actions">
                <button className="da-delete" type="button" onClick={confirm} disabled={busy}>
                  {busy ? "Deleting…" : "Delete"}
                </button>
                <button className="da-cancel" type="button" onClick={() => setOpen(false)} disabled={busy}>Cancel</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
