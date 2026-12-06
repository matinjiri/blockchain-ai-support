"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, Boxes, CircleAlert, LoaderCircle, Moon, Sun } from "lucide-react";
import type { Citation } from "@/lib/api";
import { title } from "@/lib/api";

export function Brand({ small = false }: { small?: boolean }) {
  return <div className={`brand ${small ? "brand-small" : ""}`}><span className="brand-icon"><Boxes size={small ? 19 : 23} strokeWidth={1.8} /></span>
    {!small && <div><strong>Ledger Desk</strong><small>BLOCKCHAIN SUPPORT</small></div>}</div>;
}

export function ThemeToggle({ label = "Toggle color theme" }: { label?: string }) {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const initial = localStorage.getItem("desk-theme") === "dark";
    document.documentElement.dataset.theme = initial ? "dark" : "light";
    setDark(initial);
  }, []);
  function change() {
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    localStorage.setItem("desk-theme", dark ? "light" : "dark");
    setDark(!dark);
  }
  return <button className="icon-button" aria-label={label} title={label} onClick={change}>
    {dark ? <Sun size={18} /> : <Moon size={18} />}
  </button>;
}

export function Status({ value, label }: { value: string; label?: string }) {
  const kind = ["answered", "SUPPORTED", "synced", "healthy", "VERIFIED"].includes(value) ? "positive"
    : ["error", "timeout", "unavailable"].includes(value) ? "negative"
    : ["pending", "abstained", "UNCERTAIN", "clarification", "partial"].includes(value) ? "amber" : "muted";
  return <span className={`status ${kind}`}><i />{label || title(value)}</span>;
}

export function ErrorNotice({ message }: { message: string }) {
  return <div className="notice error-notice" role="alert"><CircleAlert size={18} /><span>{message}</span></div>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="loading" role="status"><LoaderCircle size={16} className="animate-spin" />{label}</div>;
}

export function Sources({ citations, label = "Verified sources" }: { citations: Citation[]; label?: string }) {
  if (!citations.length) return null;
  return <div className="sources"><strong>{label}</strong><div>{citations.map((citation) => {
    const href = citation.permalink || citation.source_url;
    return href.startsWith("https://") && <a key={citation.section_id} href={href} target="_blank" rel="noreferrer">
      <ArrowUpRight size={14} />{citation.section_title}
    </a>;
  })}</div></div>;
}

export function Answer({ text }: { text: string }) {
  return <div className="answer-text">
    {text.split("\n").filter(line => !/^\s*(Sources|منابع)\s*·/u.test(line)).map((line, i) => {
      if (!line.trim()) return <div className="answer-gap" key={i} />;
      const heading = /^\*\*(.+)\*\*$/.exec(line);
      return heading ? <h3 key={i} dir="auto">{heading[1]}</h3> : <p key={i} dir="auto">{line}</p>;
    })}
  </div>;
}
