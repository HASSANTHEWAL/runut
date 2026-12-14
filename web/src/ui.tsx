import type { ReactNode } from "react";
import { t, type Lang } from "./i18n";
import wordmark from "./assets/runut-wordmark.svg";

export function CheckIcon({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
  );
}

export function UploadIcon() {
  return (
    <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 15V4M7.5 8.5L12 4l4.5 4.5M4 15v4.5h16V15" />
    </svg>
  );
}

export function Arrow() {
  return <span aria-hidden="true">→</span>;
}

export function Header({ lang, setLang, children }: { lang: Lang; setLang: (l: Lang) => void; children?: ReactNode }) {
  return (
    <header className="header">
      <img className="wordmark" src={wordmark} alt="Runut" />
      <span className="byline">{t(lang, "byline")}</span>
      <div className="right">
        {children}
        <button className="lang" onClick={() => setLang(lang === "id" ? "en" : "id")}>{t(lang, "langSwitch")}</button>
      </div>
    </header>
  );
}
