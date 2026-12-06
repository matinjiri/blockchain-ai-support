"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowDown, ArrowUpRight, ChevronDown, ChevronRight, GitBranch, ListFilter, Search } from "lucide-react";
import { localizedStatus, useTranslation } from "@/lib/language";
import { api, timeLabel, title, type Conversation, type Detail } from "@/lib/api";
import { Answer, ErrorNotice, Loading, Sources, Status } from "./shared";

const statuses = ["new", "pending", "answered", "clarification", "partial", "abstained", "error", "timeout"];
export function AdminConversations() {
  const t = useTranslation();
  const [results, setResults] = useState<Conversation[]>([]);
  const [detail, setDetail] = useState<Detail | null>();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(true);
  const [page, setPage] = useState(0);
  const [more, setMore] = useState(false);
  async function load(next = 0, filter = status) {
    setBusy(true); setFailure("");
    try {
      const params = new URLSearchParams({ query, status: filter, page: String(next) });
      const rows = await api<Conversation[]>(`/api/admin/conversations?${params}`);
      setResults(next ? prior => [...prior, ...rows] : rows); setPage(next); setMore(rows.length === 50);
    } catch (e) { setFailure((e as Error).message); }
    finally { setBusy(false); }
  }
  useEffect(() => { void load(); }, []);
  async function open(id: string) {
    try { setFailure(""); setDetail(await api<Detail>(`/api/admin/conversations/${id}`)); }
    catch (e) { setFailure((e as Error).message); }
  }
  return <>
    {failure && <ErrorNotice message={failure} />}
    <div className="split-panel">
      <section className="panel list-panel">
        <form className="search-bar" onSubmit={event => { event.preventDefault(); void load(); }}>
          <label className="search-input"><Search size={16} /><input placeholder={t("Search messages…", "جست‌وجوی پیام‌ها…")} aria-label={t("Search conversations", "جست‌وجوی گفت‌وگوها")}
            value={query} onChange={event => setQuery(event.target.value)} /></label>
          <button className="button secondary" type="submit">{t("Search", "جست‌وجو")}</button>
        </form>
        <div className="list-filter"><ListFilter size={16} /><select aria-label={t("Filter conversation status", "فیلتر وضعیت گفت‌وگو")} value={status}
          onChange={e => { setStatus(e.target.value); void load(0, e.target.value); }}>
          <option value="">{t("All statuses", "همهٔ وضعیت‌ها")}</option>{statuses.map(s => <option key={s} value={s}>{t(s, localizedStatus(s))}</option>)}</select></div>
        {busy && <Loading />}
        {!busy && !results.length && <div className="empty small-empty">{t("No matching conversations.", "گفت‌وگویی با این مشخصات یافت نشد.")}</div>}
        {results.map(row => <button key={row.id} className={`data-list-row ${detail?.id === row.id ? "active" : ""}`}
          onClick={() => void open(row.id)}>
          <div><strong dir="auto">{row.title}</strong><small>{new Date(row.updated_at).toLocaleString(t("en", "fa"))}</small></div>
          <Status value={row.status || "new"} label={t(row.status || "new", localizedStatus(row.status || "new"))} />
        </button>)}
        {more && <button className="button secondary load-more" onClick={() => void load(page + 1)}><ArrowDown size={15} /> {t("Load earlier", "نمایش موارد قدیمی‌تر")}</button>}
      </section>
      <section className="panel detail-panel">
        {!detail ? <div className="empty">{t("Select a conversation to inspect its messages.", "گفت‌وگویی را برای بررسی پیام‌های آن انتخاب کنید.")}</div> :
          <><div className="panel-head"><div><h2 dir="auto">{detail.title}</h2><p>{t(`${detail.turns.length} saved requests`, `${detail.turns.length} درخواست ذخیره‌شده`)}</p></div></div>
            {!detail.turns.length && <div className="empty small-empty">{t("This conversation has no messages.", "این گفت‌وگو پیامی ندارد.")}</div>}
            {detail.turns.map(turn => <article className="inspect-turn" key={turn.id}>
              <div className="inspect-header"><Status value={turn.status} label={t(title(turn.status), localizedStatus(turn.status))} /><span>{timeLabel(turn.latency_ms)}</span>
                {turn.trace_id && <Link href={`/admin/observability?trace=${turn.trace_id}`}>{t("Inspect trace", "بررسی ردپا")} <ArrowUpRight size={14} /></Link>}</div>
              <small>{t("Customer", "مشتری")}</small><p className="inspect-question" dir="auto">{turn.question}</p>
              <small>{t("Agent answer", "پاسخ عامل")}</small>
              {turn.answer ? <Answer text={turn.answer} /> : <p>{turn.error_code ? title(turn.error_code) : t("Awaiting response.", "در انتظار پاسخ.")}</p>}
              <Sources citations={turn.result?.citations || []} label={t("Verified sources", "منابع تأییدشده")} />
              {turn.result && <div className="inspect-routing">{title(turn.result.route)} · {turn.result.retrieval?.status || t("Gate skipped", "دروازهٔ شواهد اجرا نشد")}
                {turn.result.m2?.calls.length ? ` · ${turn.result.m2.calls.map(call => call.tool).join(", ")}` : ""}</div>}
            </article>)}</>}
      </section>
    </div>
  </>;
}

type Observation = {
  id: string; traceId: string; parentObservationId: string | null; name: string; type: string;
  startTime: string; endTime: string; level?: string; model?: string; statusMessage?: string;
  output?: unknown; metadata?: Record<string, unknown>; usageDetails?: { input?: number; output?: number; total?: number };
};
type TraceList = { traces: Observation[]; cursor: string | null; host: string };
type TraceDetail = { observations: Observation[]; url: string };
const observationTime = (item: Observation) => item.endTime && item.startTime
  ? new Date(item.endTime).getTime() - new Date(item.startTime).getTime() : null;

function renderValue(x: unknown) {
  if (typeof x === "string") {
    try { return JSON.stringify(JSON.parse(x), null, 2); }
    catch { return x; }
  }
  return JSON.stringify(x, null, 2);
}
function TraceNode({ entry, all, depth = 0, choose, chosen }: {
  entry: Observation; all: Observation[]; depth?: number; choose: (entry: Observation) => void; chosen: string;
}) {
  const t = useTranslation();
  const [open, setOpen] = useState(true);
  const children = all.filter(row => row.parentObservationId === entry.id);
  const used = entry.usageDetails?.total ?? ((entry.usageDetails?.input || 0) + (entry.usageDetails?.output || 0));
  return <div className="trace-node">
    <div className={`trace-node-row ${chosen === entry.id ? "active" : ""}`} style={{ paddingInlineStart: 10 + depth * 14 }}>
      {children.length ? <button className="plain-icon" aria-label={open ? t("Collapse observations", "بستن مراحل") : t("Expand observations", "باز کردن مراحل")}
        onClick={() => setOpen(!open)}>{open ? <ChevronDown size={14} /> : <ChevronRight size={14} className="directional-icon" />}</button>
        : <span className="tree-line" />}
      <button className="trace-select" onClick={() => choose(entry)}>
        <span className={`span-type ${entry.type.toLowerCase()}`} title={entry.type}><GitBranch size={13} /></span>
        <strong>{entry.name}</strong><span>{used ? t(`${used} tokens · `, `${used} توکن · `) : ""}{timeLabel(observationTime(entry))}</span>
      </button>
    </div>
    {open && children.map(child => <TraceNode key={child.id} entry={child} all={all} depth={depth + 1} choose={choose} chosen={chosen} />)}
  </div>;
}

export function AdminTraces({ initialTrace }: { initialTrace?: string }) {
  const t = useTranslation();
  const [list, setList] = useState<TraceList | null>(null);
  const [detail, setDetail] = useState<TraceDetail>();
  const [selected, setSelected] = useState<Observation>();
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  async function load(cursor?: string) {
    try {
      const response = await api<TraceList>(`/api/admin/traces${cursor ? "?" + new URLSearchParams({cursor}) : ""}`);
      setList(old => cursor && old ? { ...response, traces: [...old.traces, ...response.traces] } : response);
    } catch (e) { setFailure((e as Error).message); }
  }
  async function show(id: string) {
    setFailure(""); setBusy(true);
    try {
      const response = await api<TraceDetail>(`/api/admin/traces/${id}`);
      setDetail(response); setSelected(response.observations.find(row => !row.parentObservationId));
    } catch (e) { setFailure((e as Error).message); }
    finally { setBusy(false); }
  }
  useEffect(() => { void load(); if (initialTrace) void show(initialTrace); }, [initialTrace]);
  return <>
    {failure && <ErrorNotice message={failure} />}
    <div className="trace-layout">
      <section className="panel list-panel"><div className="panel-head"><div><h2>{t("Recent traces", "ردپاهای اخیر")}</h2><p>{t("Local Langfuse", "Langfuse محلی")}</p></div></div>
        {!list && !failure && <Loading />}
        {list?.traces.map(row => <button className={`data-list-row ${selected?.traceId === row.traceId ? "active" : ""}`}
          key={row.id} onClick={() => void show(row.traceId)}>
          <div><strong>{row.name}</strong><small>{new Date(row.startTime).toLocaleString(t("en", "fa"))} · {row.traceId.slice(0, 7)}</small></div>
          <span>{timeLabel(observationTime(row))}</span></button>)}
        {list?.cursor && <button className="button secondary load-more" onClick={() => void load(list.cursor!)}>{t("Load more", "نمایش بیشتر")}</button>}
      </section>
      <section className="panel detail-panel">
        {busy && <Loading label={t("Loading observations…", "در حال بارگیری مراحل…")} />}
        {!detail && !busy && <div className="empty">{t("Select a trace to inspect its execution tree.", "ردپایی را برای بررسی درخت اجرا انتخاب کنید.")}</div>}
        {detail && <><div className="panel-head"><div><h2>{t("Trace execution", "درخت اجرای درخواست")}</h2><p>{t(`${detail.observations.length} observations`, `${detail.observations.length} مرحلهٔ ثبت‌شده`)}</p></div>
          <a className="button secondary" href={detail.url} target="_blank" rel="noreferrer">{t("Open in Langfuse", "باز کردن در Langfuse")} <ArrowUpRight size={15} /></a></div>
          <div className="trace-tree">{detail.observations.filter(row => !row.parentObservationId).map(row =>
            <TraceNode key={row.id} entry={row} all={detail.observations} chosen={selected?.id || ""} choose={setSelected} />)}</div>
          {selected && <div className="span-detail"><h3>{selected.name}</h3>
            <div className="span-pills"><span className="badge">{selected.type}</span><span className="badge">{timeLabel(observationTime(selected))}</span>
              {selected.model && <span className="badge">{selected.model}</span>}
              {(selected.usageDetails?.input != null || selected.usageDetails?.output != null) &&
                <span className="badge">{t(`${selected.usageDetails?.input ?? "—"} input / ${selected.usageDetails?.output ?? "—"} output tokens`, `${selected.usageDetails?.input ?? "—"} توکن ورودی / ${selected.usageDetails?.output ?? "—"} توکن خروجی`)}</span>}
              {selected.level === "ERROR" && <Status value="error" label={t("Error", "خطا")} />}</div>
            {selected.statusMessage && <ErrorNotice message={selected.statusMessage} />}
            {selected.output != null && <pre dir="ltr">{renderValue(selected.output)}</pre>}
            {selected.metadata && Object.keys(selected.metadata).length > 0 && <pre dir="ltr">{renderValue(selected.metadata)}</pre>}
          </div>}
        </>}
      </section>
    </div>
  </>;
}
