/*
From Uiverse.io by satyamchaudharydev - https://uiverse.io/satyamchaudharydev/great-seahorse-44
MIT License, Copyright (c) satyamchaudharydev (satyam)
*/
import "../styles/cases-button.css";

export default function CasesButton({ href, children, title }) {
  return (
    <a className="cb-btn" href={href} target="_blank" rel="sponsored noopener noreferrer" title={title}>
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M20 7h-2.2A3 3 0 0 0 12 3.8 3 3 0 0 0 6.2 7H4a1 1 0 0 0-1 1v3a1 1 0 0 0 1 1h7V7h2v5h7a1 1 0 0 0 1-1V8a1 1 0 0 0-1-1Zm-11-.5A1.5 1.5 0 1 1 11 5v2H9.5A1.5 1.5 0 0 1 9 6.5ZM14.5 7H13V5a1.5 1.5 0 1 1 1.5 2ZM4 13v7a1 1 0 0 0 1 1h6v-8H4Zm9 8h6a1 1 0 0 0 1-1v-7h-7v8Z" />
      </svg>
      {children}
    </a>
  );
}
