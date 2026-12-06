"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, ClipboardCheck } from "lucide-react";
import Link from "next/link";
import { localizedStatus, useTranslation } from "@/lib/language";
import { api, timeLabel, title, type Evidence } from "@/lib/api";
import { Answer, ErrorNotice, Loading, Sources, Status } from "./shared";

type Metric = { numerator: number; denominator: number; rate: number | null };
export type Automated = { run_id: string; dataset: string; overall: {
  cases: number; metrics: Record<string, Metric>; latency_ms: { median: number; p95_nearest_rank: number; max: number };
} };
type CaseList = { id: string; category: string; register: string; question: string; sync_state: string | null };
type ReviewCase = {
  id: string; expected: { question: string; register: string; category: string; expectedBoundary?: string;
    expected_tool_evidence?: Record<string, unknown>; documentation?: { points: string; sources: { section: string; url: string }[][] } };
  actual: Evidence & { answer: string; request_id: string; end_to_end_ms: number };
  scores?: Record<string, number>; critical: boolean | null; comments?: string; sync_state: string | null;
};
const labels = {
  status: ["Transaction status", "وضعیت تراکنش"], failure: ["Failure diagnosis", "تشخیص علت شکست"], "chain-info": ["Fees & blockchain data", "کارمزد و داده‌های زنجیره"],
  ethereum: ["Ethereum knowledge", "دانش اتریوم"], binance: ["Binance support", "پشتیبانی بایننس"], ambiguous: ["Ambiguous & unsupported", "مبهم یا بدون شواهد کافی"],
};
const dimensions = { factual: ["Factual correctness", "درستی اطلاعات"], complete: ["Completeness", "کامل بودن پاسخ"], clarity: ["Language clarity", "شفافیت زبان"], grounding: ["Evidence grounding", "استناد به شواهد"] };
const keys = Object.keys(dimensions) as (keyof typeof dimensions)[];
const emptyScores = { factual: "", complete: "", clarity: "", grounding: "" };
const metricLabels: Record<string, string> = {
  routing_accuracy: "دقت مسیریابی", tool_selection: "انتخاب ابزار", argument_accuracy: "دقت آرگومان‌ها",
  blockchain_factual_correctness: "درستی اطلاعات زنجیره", citation_validity: "اعتبار ارجاع‌ها",
  evidence_grounding: "استناد به شواهد", false_acceptance: "پذیرش نادرست", false_rejection: "رد نادرست",
};

export function MetricTable({ data, compact = false }: { data: Automated; compact?: boolean }) {
  const t = useTranslation();
  const items = Object.entries(data.overall.metrics);
  return <div className="table-scroll"><table className="metric-table"><thead><tr><th>{t("Metric", "معیار")}</th><th>{t("Result", "نتیجه")}</th><th>{t("Sample size", "حجم نمونه")}</th></tr></thead>
    <tbody>{(compact ? items.slice(0, 6) : items).map(([name, metric]) => <tr key={name}>
      <td>{t(title(name), metricLabels[name] || title(name))}</td><td>{metric.rate === null ? "—" : `${(metric.rate * 100).toFixed(1)}%`}</td>
      <td><bdi dir="ltr">{metric.numerator} / {metric.denominator}</bdi></td></tr>)}</tbody></table></div>;
}

export function AdminEvaluation() {
  const t = useTranslation();
  const [automatic, setAutomatic] = useState<Automated>();
  const [items, setItems] = useState<CaseList[]>([]);
  const [filter, setFilter] = useState("");
  const [chosen, setChosen] = useState<ReviewCase>();
  const [score, setScore] = useState(emptyScores);
  const [flag, setFlag] = useState("");
  const [comment, setComment] = useState("");
  const [failure, setFailure] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    try {
      const data = await api<{ automated: Automated; cases: CaseList[] }>("/api/admin/evaluation");
      setAutomatic(data.automated); setItems(data.cases);
    } catch (e) { setFailure((e as Error).message); }
  }
  useEffect(() => { void load(); }, []);
  async function choose(id: string) {
    setFailure(""); setNote("");
    try {
      setChosen(await api<ReviewCase>(`/api/admin/evaluation/${id}`));
      setScore(emptyScores); setFlag(""); setComment("");
    } catch (e) { setFailure((e as Error).message); }
  }
  async function save(source?: ReviewCase) {
    if (!chosen) return;
    setBusy(true); setFailure(""); setNote("");
    try {
      const values = source?.scores || Object.fromEntries(keys.map(key => [key, Number(score[key])]));
      const result = await api<{ sync_state: string; annotations: number }>(`/api/admin/evaluation/${chosen.id}/review`, "PUT",
        { ...values, critical: source ? source.critical : flag === "yes", comments: source ? source.comments : comment });
      setChosen(await api<ReviewCase>(`/api/admin/evaluation/${chosen.id}`));
      setScore(emptyScores); setFlag(""); setComment("");
      setNote(result.sync_state === "synced" ? t(`Saved and linked ${result.annotations} human annotations in Langfuse.`, `${result.annotations} یادداشت انسانی در Langfuse ثبت و پیوند داده شد.`)
        : t("Review saved in PostgreSQL. Langfuse is unavailable or has not confirmed the upload.", "ارزیابی در PostgreSQL ذخیره شد. Langfuse در دسترس نیست یا دریافت را تأیید نکرده است."));
      void load();
    } catch (e) { setFailure((e as Error).message); }
    finally { setBusy(false); }
  }
  return <>
    {failure && <ErrorNotice message={failure} />}
    {!automatic && !failure && <Loading label={t("Loading review cases…", "در حال بارگیری موارد ارزیابی…")} />}
    {automatic && <article className="panel metric-panel">
      <div className="panel-head"><div><h2>{t("M4 automated results", "نتایج خودکار M4")}</h2><p>{automatic.dataset} · {t(`${automatic.overall.cases} recorded cases`, `${automatic.overall.cases} مورد ثبت‌شده`)}</p></div>
        <span className="badge">p95 {timeLabel(automatic.overall.latency_ms.p95_nearest_rank)}</span></div>
      <MetricTable data={automatic} />
    </article>}
    <div className="review-title"><h2>{t("M4.3 human review", "ارزیابی انسانی M4.3")}</h2><span className="badge">{t(`${items.filter(row => row.sync_state).length} / ${items.length} saved`, `${items.filter(row => row.sync_state).length} از ${items.length} ذخیره شده`)}</span></div>
    <div className="split-panel review-panel">
      <section className="panel list-panel">
        <div className="list-filter"><select aria-label={t("Filter review category", "فیلتر دستهٔ ارزیابی")} value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">{t("All categories", "همهٔ دسته‌ها")}</option>{Object.entries(labels).map(([code, label]) => <option key={code} value={code}>{t(label[0], label[1])}</option>)}</select></div>
        {items.filter(row => !filter || row.category === filter).map(row => <button key={row.id}
          className={`data-list-row ${row.id === chosen?.id ? "active" : ""}`} onClick={() => void choose(row.id)}>
          <div><strong>{row.id}</strong><small>{row.register}</small></div>
          <Status value={row.sync_state || "unreviewed"} label={t(row.sync_state || "unreviewed", localizedStatus(row.sync_state || "unreviewed"))} /></button>)}
      </section>
      <section className="panel detail-panel">
        {!chosen ? <div className="empty"><ClipboardCheck size={25} /> {t("Select a case to review its answer and evidence.", "موردی را برای ارزیابی پاسخ و شواهد انتخاب کنید.")}</div> :
          <><div className="panel-head"><div><h2>{chosen.id}</h2><p>{chosen.expected.register}</p></div>
            <Link className="button secondary" href={`/admin/observability?trace=${chosen.actual.request_id}`}>{t("Inspect trace", "بررسی ردپا")} <ArrowUpRight size={14} /></Link></div>
            <div className="review-block"><h3>{t("Question", "پرسش")}</h3><p dir="auto">{chosen.expected.question}</p></div>
            <div className="review-block"><h3>{t("Recorded answer", "پاسخ ثبت‌شده")}</h3><Answer text={chosen.actual.answer} />
              <Sources citations={chosen.actual.citations} label={t("Verified sources", "منابع تأییدشده")} /></div>
            <div className="review-block"><h3>{t("Expected evidence", "شواهد مورد انتظار")}</h3><p dir="auto">{chosen.expected.expectedBoundary || chosen.expected.documentation?.points}</p>
              {chosen.expected.expected_tool_evidence && <details><summary>{t("Expected local blockchain evidence", "شواهد مورد انتظار از زنجیرهٔ محلی")}</summary>
                <pre dir="ltr">{JSON.stringify(chosen.expected.expected_tool_evidence, null, 2)}</pre></details>}
              {chosen.expected.documentation?.sources.flat().map(ref => ref.url.startsWith("https://") &&
                <a className="reference" key={ref.section} href={ref.url} target="_blank" rel="noreferrer">{ref.section} <ArrowUpRight size={13} /></a>)}
            </div>
            {chosen.scores && <div className="review-block saved-review"><h3>{t("Saved human review", "ارزیابی انسانی ذخیره‌شده")} <Status value={chosen.sync_state || "pending"} label={t(chosen.sync_state || "pending", localizedStatus(chosen.sync_state || "pending"))} /></h3>
              <p>{keys.map(key => `${t(dimensions[key][0], dimensions[key][1])} ${chosen.scores?.[key]}/5`).join(" · ")}</p>
              <p>{t("Critical error", "خطای بحرانی")} · {chosen.critical ? t("Yes", "بله") : t("No", "خیر")}</p>{chosen.comments && <p dir="auto">{chosen.comments}</p>}
              {chosen.sync_state === "pending" && <button className="button secondary" onClick={() => void save(chosen)} disabled={busy}>{t("Retry Langfuse sync", "تلاش دوباره برای همگام‌سازی Langfuse")}</button>}
            </div>}
            <form className="review-form" onSubmit={event => { event.preventDefault(); void save(); }}>
              <h3>{chosen.scores ? t("Replace human review", "جایگزینی ارزیابی انسانی") : t("Human scores", "امتیازهای انسانی")}</h3><p>{t("Score each criterion from 0 to 5.", "به هر معیار از ۰ تا ۵ امتیاز دهید.")}</p>
              <div className="score-inputs">{keys.map(key => <label key={key}>{t(dimensions[key][0], dimensions[key][1])}
                <select value={score[key]} onChange={e => setScore({ ...score, [key]: e.target.value })} required>
                  <option value="">{t("Choose a score", "انتخاب امتیاز")}</option>{[0, 1, 2, 3, 4, 5].map(n => <option key={n}>{n}</option>)}
                </select></label>)}</div>
              <label>{t("Critical error", "خطای بحرانی")}<select value={flag} onChange={e => setFlag(e.target.value)} required>
                <option value="">{t("Choose Yes or No", "بله یا خیر را انتخاب کنید")}</option><option value="yes">{t("Yes", "بله")}</option><option value="no">{t("No", "خیر")}</option>
              </select></label>
              <label>{t("Reviewer comments", "نظر ارزیاب")}<textarea value={comment} onChange={e => setComment(e.target.value)} maxLength={4000}
                placeholder={t("Record the evidence or explain a critical error", "شواهد یا شرح خطای بحرانی را ثبت کنید")} required={flag === "yes"} /></label>
              <button className="button primary" disabled={busy || keys.some(key => score[key] === "") || !flag || (flag === "yes" && !comment.trim())}>
                {busy ? t("Saving…", "در حال ذخیره…") : t("Submit human review", "ثبت ارزیابی انسانی")}</button>
              {note && <p className="notice" role="status">{note}</p>}
            </form></>}
      </section>
    </div>
  </>;
}
