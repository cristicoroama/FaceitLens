/*
From Uiverse.io by themrsami - https://uiverse.io/themrsami/nasty-fly-94
MIT License, Copyright (c) themrsami (themrsami)
*/
import "../styles/glow-button.css";

export default function GlowButton({ href, children, title }) {
  return (
    <a className="gb-btn" href={href} target="_blank" rel="sponsored noopener noreferrer" title={title}>
      <span className="gb-row">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="currentColor" fill="none" className="gb-ic" aria-hidden="true">
          <path d="M5 13l4 4L19 7" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        </svg>
        <span>{children}</span>
      </span>
      <span className="gb-overlay" aria-hidden="true" />
    </a>
  );
}
