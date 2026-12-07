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
  const links = citations.map(citation => ({ ...citation, href: citation.permalink || citation.source_url }))
    .filter(citation => citation.href.startsWith("https://"));
  if (!links.length) return null;
  return <div className="sources"><strong>{label}</strong><ul>{links.map(citation =>
    <li key={citation.section_id} dir="auto"><a href={citation.href} target="_blank" rel="noreferrer">
      <ArrowUpRight size={14} aria-hidden="true" />{citation.section_title}
    </a></li>
  )}</ul></div>;
}

const listItem = /^\s*(?:([-+*])|(\d{1,9})[.)])\s+(.+)$/u;

function inline(text: string) {
  return text.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*)/gu).map((part, i) => {
    if (i % 2 === 0) return part;
    if (part.startsWith("`")) return <code key={i}>{part.slice(1, -1)}</code>;
    if (part.startsWith("**") || part.startsWith("__")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    return <em key={i}>{part.slice(1, -1)}</em>;
  });
}

type AnswerBlock = { kind: "paragraph" | "heading" | "gap"; text: string }
  | { kind: "ordered" | "unordered"; items: string[]; start: number };

function answerBlocks(text: string): AnswerBlock[] {
  const blocks: AnswerBlock[] = [];
  let list: Extract<AnswerBlock, { items: string[] }> | undefined;
  for (const line of text.split("\n")) {
    if (/^\s*(Sources|منابع)\s*·/u.test(line)) continue;
    const item = listItem.exec(line);
    if (item) {
      const kind = item[2] ? "ordered" : "unordered";
      if (list?.kind !== kind) {
        list = { kind, items: [], start: item[2] ? Number(item[2]) : 1 };
        blocks.push(list);
      }
      list.items.push(item[3]);
      continue;
    }
    if (!line.trim()) {
      if (!list && blocks.at(-1)?.kind !== "gap") blocks.push({ kind: "gap", text: "" });
      continue;
    }
    if (list && blocks.at(-1) === list) blocks.push({ kind: "gap", text: "" });
    list = undefined;
    const heading = /^\*\*([^*]+)\*\*$/u.exec(line.trim());
    blocks.push(heading ? { kind: "heading", text: heading[1] } : { kind: "paragraph", text: line });
  }
  return blocks;
}

export function Answer({ text }: { text: string }) {
  return <div className="answer-text">
    {answerBlocks(text).map((block, i) => {
      if ("items" in block) {
        const items = block.items.map((item, j) => <li key={j} dir="auto">{inline(item)}</li>);
        return block.kind === "ordered" ? <ol key={i} start={block.start} dir="auto">{items}</ol>
          : <ul key={i} dir="auto">{items}</ul>;
      }
      if (block.kind === "gap") return <div className="answer-gap" key={i} />;
      return block.kind === "heading" ? <h3 key={i} dir="auto">{block.text}</h3>
        : <p key={i} dir="auto">{inline(block.text)}</p>;
    })}
  </div>;
}
