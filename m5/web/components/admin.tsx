"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Activity, ArrowLeft, ArrowUpRight, BarChart3, Clock3, Gauge, Globe2, Layers3, List, LogOut, Menu, MessageSquare,
  Network, RefreshCw, ShieldCheck, X,
} from "lucide-react";
import { LocaleContext, useTranslation, useWorkspaceLanguage } from "@/lib/language";
import { api, ApiError, timeLabel, title } from "@/lib/api";
import { Brand, ErrorNotice, Loading, Status, ThemeToggle } from "./shared";
import { AdminConversations, AdminTraces } from "./admin-operations";
import { AdminEvaluation, MetricTable, type Automated } from "./admin-evaluation";
import { AdminTransactions } from "./admin-transactions";

const navigation = [
  { key: "overview", label: "Overview", fa: "نمای کلی", icon: Gauge },
  { key: "transactions", label: "Transactions", fa: "تراکنش‌ها", icon: List },
  { key: "conversations", label: "Conversations", fa: "گفت‌وگوها", icon: MessageSquare },
  { key: "observability", label: "Observability", fa: "ردیابی اجرا", icon: Network },
  { key: "evaluation", label: "Evaluation", fa: "ارزیابی", icon: BarChart3 },
  { key: "health", label: "System Health", fa: "سلامت سامانه", icon: Activity },
];

type Summary = {
  requests: number; completed: number; conversations: number; errors: number; abstentions: number;
  median_ms: number | null; p95_ms: number | null; latency_samples: number;
  daily: { day: string; requests: number; errors: number; median_ms: number | null }[];
  automated: Automated;
};

function PageTitle({ heading, description, children }: { heading: string; description: string; children?: React.ReactNode }) {
  return <div className="page-title"><div><h1>{heading}</h1><p>{description}</p></div>{children}</div>;
}

function Overview() {
  const t = useTranslation();
  const [data, setData] = useState<Summary | null>(null);
  const [failure, setFailure] = useState("");
  const [series, setSeries] = useState<"requests" | "errors" | "median_ms">("requests");
  function load() { setFailure(""); api<Summary>("/api/admin/overview").then(setData).catch(e => setFailure(e.message)); }
  useEffect(load, []);
  const maximum = Math.ceil(Math.max(1, ...(data?.daily.map(day => day[series] ?? 0) || [])));
  const seriesLabel = {
    requests: t("Requests", "درخواست‌ها"), errors: t("Errors and timeouts", "خطاها و پایان مهلت"),
    median_ms: t("Median latency", "میانهٔ زمان پاسخ"),
  };
  const percent = (value: number) => !data?.completed ? "—" : `${(value * 100 / data.completed).toFixed(1)}%`;
  return <>
    <PageTitle heading={t("Support overview", "نمای کلی پشتیبانی")} description={t("Activity and response quality across your local support workspace.", "فعالیت و کیفیت پاسخ‌ها در محیط پشتیبانی محلی.")}>
      <button className="button secondary" onClick={load}><RefreshCw size={15} /> {t("Refresh", "به‌روزرسانی")}</button>
    </PageTitle>
    {failure && <ErrorNotice message={failure} />}
    {!data && !failure && <Loading label={t("Loading workspace metrics…", "در حال بارگیری آمار…")} />}
    {data && <>
      <div className="kpi-grid">
        {[
          { label: t("Total requests", "کل درخواست‌ها"), value: data.requests.toLocaleString(), detail: t(`${data.completed} completed`, `${data.completed} تکمیل‌شده`), icon: MessageSquare, tint: "violet" },
          { label: t("Conversations", "گفت‌وگوها"), value: data.conversations.toLocaleString(), detail: t("Saved in PostgreSQL", "ذخیره‌شده در PostgreSQL"), icon: Layers3, tint: "blue" },
          { label: t("Median latency", "میانهٔ زمان پاسخ"), value: timeLabel(data.median_ms), detail: t(`n = ${data.latency_samples} responses`, `${data.latency_samples} پاسخ`), icon: Clock3, tint: "teal" },
          { label: t("p95 latency", "صدک ۹۵ زمان پاسخ"), value: timeLabel(data.p95_ms), detail: t(`n = ${data.latency_samples} responses`, `${data.latency_samples} پاسخ`), icon: Activity, tint: "rose" },
        ].map(({ label, value, detail, icon: Icon, tint }) => <article className="panel kpi" key={label}>
          <div className="kpi-top"><span>{label}</span><div className={`kpi-icon ${tint}`}><Icon size={19} /></div></div>
          <strong><bdi dir="ltr">{value}</bdi></strong><small>{detail}</small>
        </article>)}
      </div>
      <div className="overview-mid">
        <article className="panel activity-panel">
          <div className="panel-head"><div><h2>{t("Request activity", "فعالیت درخواست‌ها")}</h2><p>{t("Daily measures from saved customer requests", "آمار روزانهٔ درخواست‌های ذخیره‌شده")}</p></div>
            <label className="chart-filter"><span>{t("Last 30 days · UTC", "۳۰ روز گذشته · UTC")}</span>
              <select aria-label={t("Historical metric", "معیار تاریخی")} value={series} onChange={event => setSeries(event.target.value as typeof series)}>
                {Object.entries(seriesLabel).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
              </select>
            </label>
          </div>
          {!data.daily.length ? <div className="empty small-empty">{t("No customer requests recorded yet.", "هنوز درخواستی ثبت نشده است.")}</div> :
            <div className="activity-chart" role="img" aria-label={seriesLabel[series]}>
              <div className="axis" dir="ltr"><span>{series === "median_ms" ? `${maximum} ms` : maximum}</span><span>{Math.ceil(maximum / 2)}</span><span>0</span></div>
              <div className="bars">
                {data.daily.map(day => {
                  const value = day[series];
                  const label = series === "median_ms" ? timeLabel(value) : String(value);
                  return <div className="bar-col" key={day.day} title={`${day.day} · ${seriesLabel[series]} · ${label}`}>
                    <div className="bar-slot"><bdi dir="ltr">{label}</bdi>
                      {!!value && <div className="bar" style={{ height: `${value / maximum * 86}%` }} />}</div>
                    <small>{new Date(`${day.day}T12:00:00Z`).toLocaleDateString(t("en", "fa"), { month: "short", day: "numeric", timeZone: "UTC" })}</small>
                  </div>;
                })}
              </div>
            </div>}
        </article>
        <article className="panel quality-panel"><div className="panel-head"><div><h2>{t("Response outcomes", "نتیجهٔ پاسخ‌ها")}</h2><p>{t("Share of completed requests", "سهم از درخواست‌های تکمیل‌شده")}</p></div><ShieldCheck size={21} /></div>
          <div className="quality-item"><span><i className="dot red" />{t("Error or timeout", "خطا یا پایان مهلت")}</span><strong>{percent(data.errors)}</strong></div>
          <small>{t(`${data.errors} of ${data.completed} requests`, `${data.errors} از ${data.completed} درخواست`)}</small>
          <div className="quality-item"><span><i className="dot yellow" />{t("Abstention", "خودداری از پاسخ")}</span><strong>{percent(data.abstentions)}</strong></div>
          <small>{t(`${data.abstentions} of ${data.completed} requests`, `${data.abstentions} از ${data.completed} درخواست`)}</small>
          <p>{t("Documentation may abstain while a verified local result is still available.", "ممکن است نتیجهٔ معتبر محلی موجود باشد و شواهد مستند برای بخش دیگر کافی نباشد.")}</p>
        </article>
      </div>
      <article className="panel metric-panel"><div className="panel-head"><div><h2>{t("Automated evaluation", "ارزیابی خودکار")}</h2>
        <p>{t(`Frozen M4 run · ${data.automated.overall.cases} cases`, `اجرای ثابت M4 · ${data.automated.overall.cases} مورد`)}</p></div><Link className="button secondary" href="/admin/evaluation">{t("View evaluation", "مشاهدهٔ ارزیابی")} <ArrowUpRight size={14} /></Link></div>
        <MetricTable data={data.automated} compact />
      </article>
    </>}
  </>;
}

type Health = { name: string; ok: boolean; detail: Record<string, unknown>; latency_ms: number };
const healthLabels: Record<string, string> = { endpoint: "نقطهٔ دسترسی", database: "پایگاه داده", version: "نسخه", chain_id: "شناسهٔ زنجیره", height: "ارتفاع", status: "وضعیت", error: "خطا" };

function SystemHealth() {
  const t = useTranslation();
  const [items, setItems] = useState<Health[]>([]);
  const [failure, setFailure] = useState("");
  const [loading, setLoading] = useState(true);
  const [checked, setChecked] = useState<string>();
  function load() {
    setFailure(""); setLoading(true);
    api<{ services: Health[] }>("/api/admin/health").then(result => {
      setItems(result.services); setChecked(new Date().toLocaleTimeString(t("en", "fa")));
    }).catch(e => setFailure(e.message)).finally(() => setLoading(false));
  }
  useEffect(load, []);
  return <>
    <PageTitle heading={t("System health", "سلامت سامانه")} description={checked ? t(`Live service probes · checked at ${checked}`, `بررسی زندهٔ سرویس‌ها · ساعت ${checked}`) : t("Connectivity and pinned dependency checks.", "بررسی اتصال و نسخه‌های ثابت وابستگی‌ها.")}>
      <button className="button secondary" onClick={load} disabled={loading}><RefreshCw size={15} /> {t("Run checks", "اجرای بررسی")}</button>
    </PageTitle>
    {failure && <ErrorNotice message={failure} />}{loading && <Loading label={t("Running local health checks…", "در حال بررسی سرویس‌های محلی…")} />}
    <div className="health-grid">{items.map(item => <article className="panel health-card" key={item.name}>
      <div className="panel-head"><div className="health-icon"><Activity size={21} /></div>
        <Status value={item.ok ? "healthy" : "unavailable"} label={item.ok ? t("healthy", "سالم") : t("unavailable", "در دسترس نیست")} /></div>
      <h2>{item.name}</h2><dl>{Object.entries(item.detail).map(([key, value]) => <div key={key}><dt><bdi>{t(title(key), healthLabels[key] || key)}</bdi></dt>
        <dd>{typeof value === "boolean" ? value ? t("Pin matches", "نسخه مطابقت دارد") : t("Pin missing or mismatched", "نسخهٔ مورد نیاز یافت نشد") : String(value)}</dd></div>)}</dl>
      <p>{t("Probe latency", "زمان بررسی")} <bdi>{timeLabel(item.latency_ms)}</bdi></p>
    </article>)}</div>
  </>;
}

export function Admin(props: { area: string; initialTrace?: string }) {
  const { locale, toggle } = useWorkspaceLanguage();
  return <LocaleContext.Provider value={locale}><AdminPanel {...props} toggle={toggle} /></LocaleContext.Provider>;
}

function LanguageToggle({ onClick }: { onClick: () => void }) {
  const t = useTranslation();
  return <button className="language-button" onClick={onClick}><Globe2 size={17} />{t("فارسی", "English")}</button>;
}

function AdminPanel({ area, initialTrace, toggle }: { area: string; initialTrace?: string; toggle: () => void }) {
  const t = useTranslation();
  const [auth, setAuth] = useState<"loading" | "yes" | "no">("loading");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [side, setSide] = useState(false);
  const current = navigation.find(item => item.key === area) || navigation[0];
  useEffect(() => {
    api("/api/admin/session").then(() => setAuth("yes")).catch(e => {
      if (!(e instanceof ApiError) || e.status !== 401) setError(e.message);
      setAuth("no");
    });
  }, []);
  useEffect(() => setSide(false), [area]);
  async function login() {
    setError(""); setBusy(true);
    try { await api("/api/admin/login", "POST", { username: username.trim(), password }); setAuth("yes"); setPassword(""); }
    catch (e) {
      setError(e instanceof ApiError && e.status === 401
        ? t("Incorrect username or password.", "نام کاربری یا گذرواژه نادرست است.")
        : t("Sign-in failed.", "ورود ناموفق بود."));
    }
    finally { setBusy(false); }
  }
  if (auth !== "yes") return <div className="login-shell"><div className="login-controls"><LanguageToggle onClick={toggle} /><ThemeToggle label={t("Toggle color theme", "تغییر رنگ پوسته")} /></div><div className="login-card panel">
    <Brand small /><h1>{t("Admin sign-in", "ورود به پنل مدیریت")}</h1><p>{t("Enter your local administrator credentials.", "نام کاربری و گذرواژهٔ مدیر محلی را وارد کنید.")}</p>
    {auth === "loading" ? <Loading /> :
      <form onSubmit={event => { event.preventDefault(); void login(); }}>
        <label>{t("Username", "نام کاربری")}
          <input name="username" type="text" dir="auto" autoComplete="username" maxLength={80} required
            value={username} onChange={event => setUsername(event.target.value)} />
        </label>
        <label>{t("Password", "گذرواژه")}
          <input name="password" type="password" autoComplete="current-password" maxLength={180} required
            value={password} onChange={event => setPassword(event.target.value)} />
        </label>
        {error && <ErrorNotice message={error} />}
        <button className="button primary" disabled={!username.trim() || !password || busy}>{busy ? t("Signing in…", "در حال ورود…") : t("Sign in", "ورود")}</button>
      </form>}
    <Link href="/"><ArrowLeft size={16} className="directional-icon" /> {t("Back to support chat", "بازگشت به گفت‌وگوی پشتیبانی")}</Link>
  </div></div>;
  return <div className="workspace admin-workspace">
    <aside className={`sidebar ${side ? "sidebar-open" : ""}`}>
      <div className="sidebar-top"><Brand /><button className="sidebar-close" onClick={() => setSide(false)} aria-label={t("Close admin navigation", "بستن منوی مدیریت")}><X size={20} /></button></div>
      <div className="side-label admin-label">{t("WORKSPACE", "فضای کاری")}</div>
      <nav className="admin-nav" aria-label={t("Admin sections", "بخش‌های مدیریت")}>{navigation.map(({ key, label, fa, icon: Icon }) =>
        <Link key={key} href={key === "overview" ? "/admin" : `/admin/${key}`}
          className={`side-item ${current.key === key ? "selected" : ""}`} aria-current={current.key === key ? "page" : undefined}>
          <Icon size={18} /><span>{t(label, fa)}</span>
        </Link>)}</nav>
      <footer className="sidebar-footer"><Link href="/"><MessageSquare size={17} />{t("Customer chat", "گفت‌وگوی مشتری")}<ArrowUpRight size={15} className="side-arrow" /></Link></footer>
    </aside>
    {side && <button className="scrim" onClick={() => setSide(false)} aria-label={t("Close admin sidebar", "بستن نوار مدیریت")} />}
    <main className="admin-main">
      <header className="topbar"><div className="top-title"><button className="icon-button mobile-menu" onClick={() => setSide(true)} aria-label={t("Open admin navigation", "باز کردن منوی مدیریت")}><Menu size={20} /></button>
        <span>{t("Workspace", "فضای کاری")}</span><span className="crumb-slash">/</span><strong>{t(current.label, current.fa)}</strong></div>
        <div className="top-actions"><Status value="healthy" label={t("Local experiment", "آزمایش محلی")} /><LanguageToggle onClick={toggle} /><ThemeToggle label={t("Toggle color theme", "تغییر رنگ پوسته")} />
          <button className="icon-button" title={t("Sign out", "خروج")} aria-label={t("Sign out", "خروج")} onClick={() => { void api("/api/admin/logout", "POST").then(() => setAuth("no")).catch(e => setError(e.message)); }}><LogOut size={17} /></button></div>
      </header>
      <div className="admin-content">
        {error && <ErrorNotice message={error} />}
        {current.key === "overview" && <Overview />}
        {current.key === "transactions" && <><PageTitle heading={t("Transactions", "تراکنش‌ها")}
          description={t("Browse the recorded Hardhat fixture, including deployments and rejected attempts.", "تراکنش‌های ثبت‌شدهٔ هاردهت، استقرار قراردادها و تلاش‌های ردشده را مرور کنید.")} /><AdminTransactions /></>}
        {current.key === "conversations" && <><PageTitle heading={t("Conversations", "گفت‌وگوها")} description={t("Inspect saved messages, answers and their evidence.", "پیام‌ها، پاسخ‌ها و شواهد ذخیره‌شده را بررسی کنید.")} /><AdminConversations /></>}
        {current.key === "observability" && <><PageTitle heading={t("Observability", "ردیابی اجرا")} description={t("Inspect real Langfuse traces and their nested execution stages.", "ردپاهای واقعی Langfuse و مراحل اجرای آن‌ها را بررسی کنید.")} /><AdminTraces initialTrace={initialTrace} /></>}
        {current.key === "evaluation" && <><PageTitle heading={t("Evaluation", "ارزیابی")} description={t("Review the frozen automated run and score the captured human review cases.", "نتایج ثابت خودکار را مرور کنید و به موارد ارزیابی انسانی امتیاز دهید.")} /><AdminEvaluation /></>}
        {current.key === "health" && <SystemHealth />}
      </div>
    </main>
  </div>;
}
