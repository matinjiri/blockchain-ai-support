"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";
import { ArrowUpRight, ChevronDown, Copy, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useTranslation } from "@/lib/language";
import { ErrorNotice, Loading, Status } from "./shared";

type Kind = "eth_transfer" | "token_transfer" | "contract_call" | "contract_deployment" | "other";
type KindFilter = "" | "contracts" | "transfers";
type DatasetFilter = "" | "protected" | "archive";

type Row = {
  id: string; scenario: string; status: string; hash: string | null; block: number | null;
  sender: string | null; recipient: string | null; contract: string | null;
  value_wei: string | null; fee_wei: string | null; gas_used: string | null;
  receipt_status: number | null; timestamp: string | null;
  failure_reason: string | null; rpc_message: string | null;
  kind: Kind;
  source: "fixture" | "live" | "unavailable" | "archive";
};

type Transactions = { chain_id: number; rows: Row[]; archive_unavailable: boolean };

const PAGE_SIZE = 25;
const short = (hash: string) => `${hash.slice(0, 12)}…${hash.slice(-8)}`;
const kinds: Record<Exclude<KindFilter, "">, readonly Kind[]> = {
  contracts: ["contract_call", "contract_deployment", "token_transfer"],
  transfers: ["eth_transfer", "token_transfer"],
};

export function AdminTransactions() {
  const t = useTranslation();
  const [data, setData] = useState<Transactions>();
  const [failure, setFailure] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [kind, setKind] = useState<KindFilter>("");
  const [dataset, setDataset] = useState<DatasetFilter>("");
  const [page, setPage] = useState(0);
  const [expanded, setExpanded] = useState("");
  const [copyResult, setCopyResult] = useState("");

  useEffect(() => {
    let active = true;
    api<Transactions>("/api/admin/transactions").then(result => {
      if (active) setData(result);
    }).catch(() => { if (active) setFailure("fixture"); });
    return () => { active = false; };
  }, []);

  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setCopyResult(t("Transaction hash copied.", "هش تراکنش کپی شد."));
    } catch {
      setCopyResult(t("Copy unavailable. Open details to select the full hash.", "کپی در دسترس نیست. هش کامل را از جزئیات انتخاب کنید."));
    }
  }

  if (failure) return <ErrorNotice message={t("The protected local fixture is unavailable.", "داده‌های محافظت‌شدهٔ شبکهٔ محلی در دسترس نیست.")} />;
  if (!data) return <Loading label={t("Loading local transactions…", "در حال بارگیری تراکنش‌های محلی…")} />;

  const outcomes = [
    { key: "", label: t("All", "همه"), style: "" },
    { key: "SUCCESS", label: t("Successful", "موفق"), style: "VERIFIED" },
    { key: "FAILED", label: t("Failed", "ناموفق"), style: "error" },
    { key: "PENDING", label: t("Pending", "در انتظار"), style: "pending" },
    { key: "REJECTED", label: t("Rejected attempts", "تلاش‌های ردشده"), style: "muted" },
    { key: "UNVERIFIED", label: t("Unverified", "تأییدنشده"), style: "unavailable" },
  ];
  const counts = new Map(outcomes.map(item => [item.key, 0]));
  const hasArchive = data.rows.some(row => row.source === "archive");
  const scoped = data.rows.filter(row => (!dataset || (row.source === "archive") === (dataset === "archive"))
    && (!kind || kinds[kind].includes(row.kind)));
  for (const row of scoped) counts.set(row.status, (counts.get(row.status) ?? 0) + 1);
  counts.set("", scoped.length);
  const phrase = query.trim().toLowerCase();
  const filtered = scoped.filter(row => (!status || row.status === status) &&
    [row.id, row.scenario, row.hash, row.sender, row.recipient, row.contract].some(value => value?.toLowerCase().includes(phrase)));
  const kindLabels: Record<Kind, string> = {
    eth_transfer: t("ETH transfer", "انتقال اتر"), token_transfer: t("Token transfer", "انتقال توکن"),
    contract_call: t("Contract call", "فراخوانی قرارداد"), contract_deployment: t("Contract deployment", "استقرار قرارداد"),
    other: t("Other", "سایر"),
  };
  const first = page * PAGE_SIZE;
  const last = Math.min(first + PAGE_SIZE, filtered.length);
  const table = t("Local fixture transactions and rejected attempts", "تراکنش‌ها و تلاش‌های ردشدهٔ شبکهٔ محلی");

  function resetPage() {
    setPage(0);
    setExpanded("");
  }

  return <section className="panel transactions-panel" aria-label={table}>
    {data.archive_unavailable && <ErrorNotice message={t("The additional test archive is unavailable.", "آرشیو آزمایشی تکمیلی در دسترس نیست.")} />}
    <div className="transaction-toolbar">
      <label className="search-input"><Search size={17} aria-hidden="true" /><input type="search" value={query}
        placeholder={t("Search by hash, address, or scenario…", "جست‌وجو با هش، آدرس یا سناریو…")}
        aria-label={t("Search transactions", "جست‌وجوی تراکنش‌ها")}
        onChange={event => { setQuery(event.target.value); resetPage(); }} /></label>
      {hasArchive && <label className="transaction-kind-filter">{t("Dataset", "مجموعهٔ داده")}
        <select value={dataset} onChange={event => { setDataset(event.target.value as DatasetFilter); resetPage(); }}>
          <option value="">{t("All datasets", "همهٔ مجموعه‌ها")}</option>
          <option value="protected">{t("Protected fixture", "دادهٔ آزمایشی محافظت‌شده")}</option>
          <option value="archive">{t("Additional test archive", "آرشیو آزمایشی تکمیلی")}</option>
        </select>
      </label>}
      <label className="transaction-kind-filter">{t("Transaction type", "نوع تراکنش")}
        <select value={kind} onChange={event => { setKind(event.target.value as KindFilter); resetPage(); }}>
          <option value="">{t("All types", "همهٔ انواع")}</option>
          <option value="contracts">{t("Smart contracts", "قراردادهای هوشمند")}</option>
          <option value="transfers">{t("Transfers", "انتقال‌ها")}</option>
        </select>
      </label>
      <span className="transaction-chain"><i className="dot teal" /><bdi>{t("Hardhat chain", "زنجیرهٔ هاردهت")} {data.chain_id}</bdi></span>
    </div>
    <div className="transaction-filters" role="group" aria-label={t("Filter by status", "فیلتر وضعیت")}>
      {outcomes.filter(item => item.key !== "UNVERIFIED" || status === item.key || counts.get(item.key)).map(item =>
        <button key={item.key} className="button secondary transaction-filter" aria-pressed={status === item.key}
          onClick={() => { setStatus(item.key); resetPage(); }}>
          {item.label}<span>{counts.get(item.key)}</span>
        </button>)}
    </div>
    <div className="table-scroll" tabIndex={0} role="region" aria-label={table}>
      <table className="metric-table transaction-table" aria-label={table}>
        <thead><tr><th scope="col">{t("Scenario", "سناریو")}</th><th scope="col">{t("Type", "نوع")}</th><th scope="col">{t("Status", "وضعیت")}</th>
          <th scope="col">{t("Transaction hash", "هش تراکنش")}</th><th scope="col">{t("Block", "بلوک")}</th>
          <th scope="col">{t("Value (wei)", "مقدار (وی)")}</th><th scope="col">{t("Details", "جزئیات")}</th></tr></thead>
        <tbody>{filtered.slice(first, last).map(row => {
          const outcome = outcomes.find(item => item.key === row.status);
          const open = expanded === row.id;
          const hash = row.hash;
          return <Fragment key={row.id}>
            <tr className={open ? "transaction-open" : ""}>
              <td><strong><bdi dir="ltr">{row.id}</bdi></strong><small><bdi dir="ltr">{row.scenario}</bdi>
                {row.source === "archive" && <> · {t("Archive", "آرشیو")}</>}</small></td>
              <td>{kindLabels[row.kind]}</td>
              <td><Status value={outcome?.style ?? "muted"} label={outcome?.label ?? row.status} /></td>
              <td>{hash ? <span className="transaction-hash"><code dir="ltr" title={hash}>{short(hash)}</code>
                <button className="icon-button" title={t("Copy hash", "کپی هش")}
                  aria-label={t(`Copy hash for ${row.id}`, `کپی هش ${row.id}`)} onClick={() => void copy(hash)}><Copy size={15} /></button>
              </span> : <span className="transaction-no-hash">{t("No hash", "بدون هش")}</span>}</td>
              <td><bdi dir="ltr">{row.block ?? "—"}</bdi></td><td><bdi dir="ltr">{row.value_wei ?? "—"}</bdi></td>
              <td><button className="button secondary transaction-expand" aria-expanded={open} aria-controls={open ? `tx-${row.id}` : undefined}
                aria-label={t(`Details for ${row.id}`, `جزئیات ${row.id}`)} onClick={() => setExpanded(open ? "" : row.id)}>
                {t("Details", "جزئیات")} <ChevronDown size={14} aria-hidden="true" /></button></td>
            </tr>
            {open && <tr className="transaction-detail"><td colSpan={7} id={`tx-${row.id}`}><TransactionDetails row={row} /></td></tr>}
          </Fragment>;
        })}</tbody>
      </table>
    </div>
    {filtered.length === 0 && <div className="empty small-empty">{t("No matching transactions or attempts.", "تراکنش یا تلاش منطبقی یافت نشد.")}</div>}
    <div className="transaction-footer"><span aria-live="polite">{filtered.length ? `${first + 1}–${last}` : 0} {t("of", "از")} {filtered.length}</span>
      <span role="status">{copyResult}</span>
      <div className="transaction-paging">
        <button className="button secondary" disabled={!page} onClick={() => { setPage(page - 1); setExpanded(""); }}>{t("Previous", "قبلی")}</button>
        <button className="button secondary" disabled={last >= filtered.length} onClick={() => { setPage(page + 1); setExpanded(""); }}>{t("Next", "بعدی")}</button>
      </div>
    </div>
  </section>;
}

function TransactionDetails({ row }: { row: Row }) {
  const t = useTranslation();
  const fields = [
    [t("Transaction hash", "هش تراکنش"), row.hash], [t("Sender", "فرستنده"), row.sender],
    [t("Recipient", "گیرنده"), row.recipient], [t("Contract address", "آدرس قرارداد"), row.contract],
    [t("Gas used", "گس مصرفی"), row.gas_used], [t("Fee (wei)", "کارمزد (وی)"), row.fee_wei],
    [t("Receipt status", "وضعیت رسید"), row.receipt_status], [t("Recorded at", "زمان ثبت"), row.timestamp],
    [t("Failure reason", "دلیل شکست"), row.failure_reason], [t("RPC message", "پیام RPC"), row.rpc_message],
  ];
  const source = {
    archive: t("Archived evidence from the separate test chain", "شواهد آرشیوشده از زنجیرهٔ آزمایشی جداگانه"),
    live: t("Verified local receipt", "رسید محلی تأییدشده"),
    fixture: t("Recorded fixture evidence", "شواهد ثبت‌شدهٔ دادهٔ آزمایشی"),
    unavailable: t("Deployment receipt unavailable", "رسید استقرار در دسترس نیست"),
  }[row.source];
  return <div className="transaction-detail-body">
    <div className="transaction-detail-head"><span>{source}</span>{row.hash &&
      <Link className="button secondary" href={`/?tx=${encodeURIComponent(row.hash)}`}>{t("Ask support", "پرسش از پشتیبانی")} <ArrowUpRight size={15} /></Link>}</div>
    <dl>{fields.map(([label, value]) => <div key={label}><dt>{label}</dt><dd><bdi dir="ltr">{value ?? "—"}</bdi></dd></div>)}</dl>
  </div>;
}
