/*
Adapted from React Bits - https://reactbits.dev (CardNav)
MIT License, Copyright (c) David Haz
*/
import "../styles/mega-menu.css";

function Arrow() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M7 17 17 7M8 7h9v9" />
    </svg>
  );
}

function sectionsOf(g) {
  return g.sections || [{ label: null, items: g.items || [] }];
}

export function MenuButton({ open, onToggle, label, closeLabel, dot, controls }) {
  return (
    <button
      type="button"
      className={`mm-btn ${open ? "open" : ""}`}
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
    >
      <span className="mm-burger" aria-hidden="true"><span /><span /></span>
      <span className="mm-words">
        <span className="mm-word mm-word-open" aria-hidden={open}>{label}</span>
        <span className="mm-word mm-word-close" aria-hidden={!open}>{closeLabel}</span>
      </span>
      {dot && <span className="tn-new-dot" aria-hidden="true" />}
    </button>
  );
}

export default function MegaMenu({ id, open, groups, mode, linkProps, onClose, panelRef }) {
  const cards = groups.filter((g) => g.items || g.sections);
  return (
    <div id={id} ref={panelRef} className="mm-panel" data-open={open ? "" : undefined} aria-hidden={!open}>
      <div className="mm-inner">
        <div className="mm-cards">
          {cards.map((g, ci) => (
            <div
              key={g.label}
              className={`mm-card ${g.sections ? "mm-card-wide" : ""}`}
              style={{ "--mm-i": ci }}
            >
              <div className="mm-card-label">{g.label}</div>
              <div className="mm-secs">
                {sectionsOf(g).map((sec, si) => (
                  <div className="mm-sec" key={sec.label || si} role="group" aria-label={sec.label || undefined}>
                    {sec.label && <div className="mm-sec-label">{sec.label}</div>}
                    <ul className="mm-links">
                      {sec.items.map((it) => (
                        <li key={it.id}>
                          <a
                            className={`mm-link ${mode === it.id ? "active" : ""}`}
                            aria-current={mode === it.id ? "page" : undefined}
                            tabIndex={open ? undefined : -1}
                            title={it.hint || undefined}
                            {...linkProps(it.id, it.href)}
                          >
                            <span className="mm-arrow" aria-hidden="true">
                              <span className="mm-arrow-out"><Arrow /></span>
                              <span className="mm-arrow-in"><Arrow /></span>
                            </span>
                            <span className="mm-link-text">{it.label}</span>
                            {it.badge && <span className="mm-badge">{it.badge}</span>}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
                {g.tail && (
                  <ul className="mm-links mm-tail">
                    {g.tail.map((tl) => (
                      <li key={tl.label}>
                        <a
                          className={`mm-link ${tl.cls || ""}`}
                          href={tl.href}
                          target="_blank"
                          rel="noopener noreferrer"
                          tabIndex={open ? undefined : -1}
                          onClick={onClose}
                        >
                          <span className="mm-tail-ic" aria-hidden="true">{tl.icon}</span>
                          <span className="mm-link-text">{tl.label}</span>
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
