"use client";

/**
 * Client-side i18n (ICU MessageFormat via use-intl). No locale routing/middleware, so it works in a static
 * export and inside the Android WebView. Adding a language = add messages/<code>.json + register it below.
 */
import { IntlProvider, useTranslations } from "use-intl";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import en from "@/messages/en.json";
import hi from "@/messages/hi.json";

import type { Locale } from "./format";

export const LOCALES: { code: Locale; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी" },
  // Future: { code: "te", label: "తెలుగు" }, { code: "ta", label: "தமிழ்" }, { code: "kn", label: "ಕನ್ನಡ" }
];
const MESSAGES: Record<Locale, typeof en> = { en, hi };
const KEY = "fueltrip.locale";

interface LocaleCtx {
  locale: Locale;
  setLocale: (l: Locale) => void;
}
const Ctx = createContext<LocaleCtx>({ locale: "en", setLocale: () => undefined });

function initialLocale(): Locale {
  if (typeof window === "undefined") return "en";
  const saved = window.localStorage.getItem(KEY);
  if (saved === "en" || saved === "hi") return saved;
  return navigator.language?.toLowerCase().startsWith("hi") ? "hi" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");
  // The saved locale lives in browser storage, which only exists after mount in a static export (hydration-safe).
  // eslint-disable-next-line react-hooks/set-state-in-effect -- one-time read of device storage after mount
  useEffect(() => setLocaleState(initialLocale()), []);
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  const setLocale = useCallback((l: Locale) => {
    window.localStorage.setItem(KEY, l);
    setLocaleState(l);
  }, []);
  const value = useMemo(() => ({ locale, setLocale }), [locale, setLocale]);
  return (
    <Ctx.Provider value={value}>
      <IntlProvider locale={locale} messages={MESSAGES[locale]} timeZone="Asia/Kolkata"
        onError={(e) => { if (process.env.NODE_ENV !== "production") console.warn(e.message); }}>
        {children}
      </IntlProvider>
    </Ctx.Provider>
  );
}

export const useLocale = () => useContext(Ctx);
export { useTranslations };
