"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { LOCALES, useLocale, useTranslations } from "@/lib/i18n";

import { cx } from "./ui";

export function Logo({ className }: { className?: string }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src="/icon.svg" alt="" width={36} height={36} className={cx("h-9 w-9 rounded-xl", className)} />
  );
}

export function Header() {
  const t = useTranslations();
  const { locale, setLocale } = useLocale();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const links = [
    { href: "/", label: t("nav.plan") },
    { href: "/recent/", label: t("nav.recent") },
    { href: "/vehicles/", label: t("nav.vehicles") },
    { href: "/about/", label: t("nav.about") },
    { href: "/privacy/", label: t("nav.privacy") },
  ];
  return (
    <header className="safe-top sticky top-0 z-[1000] bg-navy-900 text-white shadow-[0_6px_24px_rgb(7_18_38/0.25)]">
      <div className="mx-auto flex h-14 max-w-5xl items-center gap-3 px-4">
        <Link href="/" className="flex items-center gap-2.5 font-bold tracking-tight" aria-label={t("app.name")}>
          <Logo />
          <span className="text-lg">Fuel<span className="text-saffron-400">Trip</span></span>
        </Link>
        <nav className="ml-6 hidden gap-1 md:flex" aria-label="Main">
          {links.map((l) => (
            <Link key={l.href} href={l.href}
              className={cx("rounded-xl px-3 py-2 text-sm font-medium text-white/80 hover:bg-white/10 hover:text-white",
                path === l.href && "bg-white/10 text-white")}>
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1">
          <label className="sr-only" htmlFor="lang">{t("app.language")}</label>
          <select id="lang" value={locale} onChange={(e) => setLocale(e.target.value as "en" | "hi")}
            className="min-h-10 rounded-xl border border-white/20 bg-navy-800 px-2 text-sm text-white">
            {LOCALES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
          </select>
          <button type="button" className="min-h-10 rounded-xl px-3 text-sm md:hidden" aria-expanded={open}
            aria-controls="mobile-nav" onClick={() => setOpen((o) => !o)}>
            {t("nav.menu")}
          </button>
        </div>
      </div>
      {open && (
        <nav id="mobile-nav" className="border-t border-white/10 px-4 pb-3 md:hidden" aria-label="Main">
          {links.map((l) => (
            <Link key={l.href} href={l.href} onClick={() => setOpen(false)}
              className="block rounded-xl px-3 py-3 text-base text-white/90 hover:bg-white/10">{l.label}</Link>
          ))}
        </nav>
      )}
    </header>
  );
}
