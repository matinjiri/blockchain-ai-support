"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowDownLeft, ArrowRight, ArrowUp, BookOpen, ChevronDown, CircleHelp, Database, Globe2, History,
  Menu, MessageSquare, Plus, ShieldCheck, X } from "lucide-react";
import { api, type Conversation, type Detail, type Turn } from "@/lib/api";
import { useWorkspaceLanguage } from "@/lib/language";
import { Answer, Brand, ErrorNotice, Loading, Sources, Status, ThemeToggle } from "./shared";

const en = {
  conversation: "New conversation", history: "Recent conversations", chat: "Support chat", experimental: "Local experiment",
  title: "How can we help?", intro: "Check a local transaction or find evidence-backed Ethereum and Binance support guidance.",
  placeholder: "Ask a blockchain support question…", hint: "For local checks, include the transaction hash, wallet address or block number.",
  disclaimer: "Independent experimental workspace. No affiliation with Binance.",
  admin: "Admin workspace", open: "Open conversation history", close: "Close sidebar", earlier: "Earlier conversations",
  loading: "Checking available evidence…", offline: "The local support service is unavailable. Try again.",
  error: "The local agent could not complete this request.", timeout: "The lookup timed out. You can resend the question.",
  busy: "The agent is handling another request. Try again.", verified: "Verified local chain",
  binance: "Public Binance guidance", ethereum: "Public Ethereum documentation", sources: "Verified sources",
  general: "General model response",
  user: "You", assistant: "Ledger Desk", send: "Send message", clarify: "Needs clarification",
  partial: "Partial response", unsupported: "Insufficient evidence",
  examples: [
    { title: "Check a local block", text: "Show information for block 5 on the local Hardhat chain." },
    { title: "Understand receipt status", text: "What does receipt status zero mean on Ethereum?" },
    { title: "Check a deposit network", text: "Should the wallet and Binance use the same network for a crypto deposit?" },
  ],
};
const fa: typeof en = {
  conversation: "گفت‌وگوی جدید", history: "گفت‌وگوهای اخیر", chat: "گفت‌وگوی پشتیبانی", experimental: "آزمایش محلی",
  title: "چطور می‌توانیم کمک کنیم؟", intro: "تراکنش محلی را بررسی کنید یا راهنمای مستند اتریوم و بایننس را بخوانید.",
  placeholder: "پرسش بلاکچینی خود را بنویسید…", hint: "برای بررسی محلی، هش تراکنش، آدرس کیف پول یا شمارهٔ بلوک را وارد کنید.",
  disclaimer: "محیط آزمایشی مستقل که وابسته به بایننس نیست.",
  admin: "پنل مدیریت", open: "باز کردن تاریخچه", close: "بستن نوار کناری", earlier: "گفت‌وگوهای قدیمی‌تر",
  loading: "در حال بررسی شواهد…", offline: "سرویس محلی در دسترس نیست. دوباره تلاش کنید.",
  error: "عامل محلی نتوانست این درخواست را کامل کند.", timeout: "مهلت بررسی تمام شد. می‌توانید دوباره بپرسید.",
  busy: "عامل مشغول بررسی پیام دیگری است.", verified: "شواهد تأییدشدهٔ زنجیرهٔ محلی",
  binance: "راهنمای عمومی بایننس", ethereum: "مستندات عمومی اتریوم", sources: "منابع تأییدشده",
  general: "پاسخ عمومی مدل",
  user: "شما", assistant: "Ledger Desk", send: "ارسال پیام", clarify: "نیاز به توضیح بیشتر",
  partial: "پاسخ ناقص", unsupported: "شواهد ناکافی",
  examples: [
    { title: "بررسی بلوک محلی", text: "اطلاعات بلوک ۵ زنجیرهٔ محلی هاردهت را نشان بده." },
    { title: "وضعیت رسید", text: "مقدار صفر در وضعیت رسید اتریوم چه معنایی دارد؟" },
    { title: "ممو در واریز", text: "تو واریز بایننس ممو یعنی چی؟" },
  ],
};

function ChatTurn({ turn, words }: { turn: Turn; words: typeof en }) {
  const verified = turn.result?.state_boundary.local_chain_observation === "VERIFIED";
  const documented = ["SUPPORTED", "CONTEXT"].includes(turn.result?.retrieval?.status || "");
  const sources = new Set((turn.result?.citations || []).map(citation =>
    citation.scope === "binance" || citation.corpus === "binance_support" ||
    citation.section_id.startsWith("binance/") ? "binance" : "ethereum"));
  const warning = turn.error_code === "agent_busy" ? words.busy : turn.status === "timeout" ? words.timeout : words.error;
  const label = { clarification: words.clarify, partial: words.partial, abstained: words.unsupported }[turn.status];
  return <article className="turn">
    <div className="user-entry"><span className="speaker">{words.user}</span><div className="user-bubble" dir="auto">{turn.question}</div></div>
    <div className="agent-entry"><Brand small /><div className="agent-content">
      <div className="agent-label"><strong>{words.assistant}</strong>
        {label && <Status value={turn.status} label={label} />}
      </div>
      {turn.status === "pending" ? <Loading label={words.loading} /> : <>
        <div className="answer-badges">
          {verified && <span className="evidence-badge chain"><ShieldCheck size={14} />{words.verified}</span>}
          {documented && [...sources].map(source => <span className="evidence-badge docs" key={source}>
            <BookOpen size={14} />{words[source]}</span>)}
          {turn.result?.grounding === "model_only" && turn.status === "answered" &&
            <span className="evidence-badge docs">{words.general}</span>}
        </div>
        {turn.answer ? <Answer text={turn.answer} /> : <ErrorNotice message={warning} />}
        <Sources citations={turn.result?.citations || []} label={words.sources} />
      </>}
    </div></div>
  </article>;
}

export function Chat() {
  const { locale, toggle } = useWorkspaceLanguage();
  const [rows, setRows] = useState<Conversation[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState(false);
  const [sending, setSending] = useState(false);
  const [selecting, setSelecting] = useState(false);
  const [ready, setReady] = useState(false);
  const [side, setSide] = useState(false);
  const [page, setPage] = useState(0);
  const [more, setMore] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const selection = useRef<string | null>(null);
  const words = locale === "fa" ? fa : en;
  const pending = detail?.turns.some(t => t.status === "pending") || false;
  const busy = sending || pending || selecting;

  async function history() {
    const items = await api<Conversation[]>("/api/conversations");
    setRows(items);
    setPage(0);
    setMore(items.length === 50);
    return items;
  }
  async function open(id: string) {
    selection.current = id;
    setSide(false);
    setError(false);
    setSelecting(true);
    try {
      const selected = await api<Detail>(`/api/conversations/${id}`);
      if (selection.current !== id) return;
      setDetail(selected);
      localStorage.setItem("desk-conversation", id);
    } catch { if (selection.current === id) setError(true); }
    finally { if (selection.current === id) setSelecting(false); }
  }
  useEffect(() => {
    history().then(items => {
      const id = localStorage.getItem("desk-conversation");
      if (id && items.some(item => item.id === id)) void open(id);
    }).catch(() => setError(true)).finally(() => setReady(true));
  }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [detail?.turns]);
  useEffect(() => {
    if (!pending || !detail?.id) return;
    const id = detail.id;
    let active = true;
    const t = setInterval(async () => {
      try {
        const latest = await api<Detail>(`/api/conversations/${id}`);
        if (active && selection.current === id) {
          setDetail(latest);
          if (!latest.turns.some(turn => turn.status === "pending")) void history().catch(() => setError(true));
        }
      } catch { if (active) setError(true); }
    }, 850);
    return () => { active = false; clearInterval(t); };
  }, [pending, detail?.id]);

  async function create() {
    const item = await api<Conversation>("/api/conversations", "POST", { language: locale });
    selection.current = item.id;
    localStorage.setItem("desk-conversation", item.id);
    setRows(old => [item, ...old]);
    setDetail({ ...item, turns: [] });
    setSide(false);
    return item.id;
  }

  async function newConversation() {
    selection.current = null;
    setSelecting(true);
    setError(false);
    try { await create(); }
    catch { setError(true); }
    finally { setSelecting(false); }
  }
  async function send(text: string) {
    if (!text.trim() || busy || !ready) return;
    setSending(true);
    setError(false);
    try {
      const id = detail?.id || await create();
      const turn = await api<Turn>(`/api/conversations/${id}/turns`, "POST",
        { id: crypto.randomUUID(), question: text.trim(), locale });
      setDraft("");
      setDetail(old => old?.id === id ? { ...old, turns: [...old.turns, turn] } : old);
      void history().catch(() => setError(true));
    } catch { setError(true); }
    finally { setSending(false); }
  }
  async function earlier() {
    try {
      const result = await api<Conversation[]>(`/api/conversations?page=${page + 1}`);
      setPage(page + 1); setMore(result.length === 50); setRows(old => [...old, ...result]);
    } catch { setError(true); }
  }
  const icons = [Database, BookOpen, ArrowDownLeft];
  return <div className="workspace chat-workspace">
    <aside className={`sidebar ${side ? "sidebar-open" : ""}`}>
      <div className="sidebar-top"><Brand /><button className="sidebar-close" onClick={() => setSide(false)} aria-label={words.close}><X size={20} /></button></div>
      <button className="new-conversation" disabled={!ready || sending || selecting} onClick={() => void newConversation()}><Plus size={19} />{words.conversation}</button>
      <div className="side-label"><History size={15} />{words.history}</div>
      <div className="history-list">{rows.map(item =>
        <button className={`side-item ${detail?.id === item.id ? "selected" : ""}`} key={item.id} disabled={selecting} onClick={() => void open(item.id)}>
          <MessageSquare size={16} /><span dir="auto">{item.title}</span>
        </button>)}
        {more && <button className="side-item" onClick={() => void earlier()}><ChevronDown size={16} />{words.earlier}</button>}
      </div>
      <footer className="sidebar-footer"><Link href="/admin"><ShieldCheck size={17} />{words.admin}<ArrowRight size={15} className="side-arrow" /></Link></footer>
    </aside>
    {side && <button className="scrim" onClick={() => setSide(false)} aria-label={words.close} />}
    <main className="chat-main">
      <header className="topbar"><div className="top-title"><button className="icon-button mobile-menu" aria-label={words.open} onClick={() => setSide(true)}><Menu size={20} /></button>
        <MessageSquare size={19} /><strong>{words.chat}</strong></div>
        <div className="top-actions"><Status value="healthy" label={words.experimental} /><button className="language-button" onClick={toggle}><Globe2 size={17} />{locale === "en" ? "فارسی" : "English"}</button><ThemeToggle label={locale === "fa" ? "تغییر رنگ پوسته" : "Toggle color theme"} /></div>
      </header>
      <div className="chat-scroll">
        <div className="chat-column">
          {!detail?.turns.length ? <section className="chat-welcome">
            <div className="welcome-icon"><CircleHelp size={32} strokeWidth={1.7} /></div>
            <h1>{words.title}</h1><p>{words.intro}</p>
            <div className="suggestions">{words.examples.map((example, i) => {
              const Icon = icons[i];
              return <button key={example.title} onClick={() => void send(example.text)} disabled={!ready || busy}>
                <Icon size={20} /><span>{example.title}</span><ArrowRight size={16} className="suggestion-arrow" />
              </button>;
            })}</div>
          </section> : detail.turns.map(turn => <ChatTurn key={turn.id} turn={turn} words={words} />)}
          {sending && <Loading label={words.loading} />}
          {error && <ErrorNotice message={words.offline} />}
          <div ref={end} />
        </div>
      </div>
      <div className="composer-wrap"><form className="composer" onSubmit={event => { event.preventDefault(); void send(draft); }}>
        <textarea aria-label={words.placeholder} placeholder={words.placeholder} maxLength={1200} rows={2} dir="auto" value={draft}
          onChange={event => setDraft(event.target.value)} onKeyDown={event => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send(draft); }
          }} />
        <div className="composer-bottom"><small>{words.hint}</small>
          <button type="submit" className="send-button" disabled={!draft.trim() || busy || !ready} aria-label={words.send}><ArrowUp size={21} /></button></div>
      </form><p className="local-note">{words.disclaimer}</p></div>
    </main>
  </div>;
}
