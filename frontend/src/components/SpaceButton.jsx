/*
From Uiverse.io by StealthWorm - https://uiverse.io/StealthWorm/spotty-horse-48
MIT License, Copyright (c) StealthWorm (thierry)
*/
import "../styles/space-button.css";

export default function SpaceButton({ href, children, title, className = "" }) {
  return (
    <a
      className={`sw-btn ${className}`}
      href={href}
      target="_blank"
      rel="sponsored noopener noreferrer"
      title={title}
    >
      <strong className="sw-label">{children}</strong>
      <div className="sw-container-stars" aria-hidden="true">
        <div className="sw-stars" />
      </div>
      <div className="sw-glow" aria-hidden="true">
        <div className="sw-circle" />
        <div className="sw-circle" />
      </div>
    </a>
  );
}
