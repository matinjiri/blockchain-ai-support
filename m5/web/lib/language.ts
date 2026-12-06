"use client";

import { createContext, useContext, useEffect, useState } from "react";

export const LocaleContext = createContext<"en" | "fa">("en");

export function useWorkspaceLanguage() {
  const [locale, setLocale] = useState<"en" | "fa">("en");
  useEffect(() => {
    setLocale(localStorage.getItem("desk-language") === "fa" ? "fa" : "en");
  }, []);
  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "fa" ? "rtl" : "ltr";
  }, [locale]);
  function toggle() {
    const next = locale === "en" ? "fa" : "en";
    localStorage.setItem("desk-language", next);
    setLocale(next);
  }
  return { locale, toggle };
}

export function useTranslation() {
  const locale = useContext(LocaleContext);
  return (english: string, persian: string) => locale === "fa" ? persian : english;
}

const statusLabels: Record<string, string> = {
  new: "جدید", pending: "در انتظار", answered: "پاسخ داده شد", clarification: "نیاز به توضیح بیشتر",
  partial: "پاسخ ناقص", abstained: "بدون پاسخ مستند", error: "خطا", timeout: "پایان مهلت",
  healthy: "سالم", unavailable: "در دسترس نیست", synced: "همگام شد", unreviewed: "بررسی نشده",
};

export function localizedStatus(value: string) {
  return statusLabels[value] || value;
}
