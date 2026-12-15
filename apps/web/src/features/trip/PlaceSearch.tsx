"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { inputClass, Spinner } from "@/components/ui";
import { ApiError, api, type Place } from "@/lib/api/client";
import { useLocale, useTranslations } from "@/lib/i18n";
import type { SavedPlace } from "@/lib/storage";

interface Props {
  id: string;
  label: string;
  placeholder: string;
  value: SavedPlace | null;
  onChange: (p: SavedPlace | null) => void;
  bias?: { lat: number; lon: number } | null;
  adornment?: ReactNode;
  testId?: string;
}

/** Debounced, abortable geographical search for Indian places (accessible combobox). */
export function PlaceSearch({ id, label, placeholder, value, onChange, bias, adornment, testId }: Props) {
  const t = useTranslations();
  const { locale } = useLocale();
  const listId = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [results, setResults] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState(-1);
  const ctrl = useRef<AbortController | null>(null);
  const typed = useRef(false);

  useEffect(() => {
    if (!typed.current) setText(value?.label ?? "");
  }, [value]);

  useEffect(() => {
    if (!typed.current) return;
    const q = text.trim();
    if (q.length < 3) return; // short input: results are hidden at render time
    const handle = setTimeout(async () => {
      ctrl.current?.abort();
      const c = new AbortController();
      ctrl.current = c;
      setBusy(true);
      try {
        const r = await api.searchPlaces(q, locale, bias ?? undefined, c.signal);
        setResults(r.results);
        setError(r.results.length ? null : t("search.noResults"));
        setOpen(true);
        setActive(-1);
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setResults([]);
        setError(e instanceof ApiError && e.code === "network" ? t("errors.network") : t("search.unavailable"));
        setOpen(true);
      } finally {
        if (ctrl.current === c) setBusy(false);
      }
    }, 350);
    return () => clearTimeout(handle);
  }, [text, locale, bias, t]);

  const longEnough = text.trim().length >= 3;
  const shown = longEnough ? results : [];
  const shownError = longEnough ? error : null;

  const pick = (p: Place) => {
    typed.current = false;
    setText(p.label);
    setOpen(false);
    setResults([]);
    onChange({ name: p.name, label: p.label, lat: p.lat, lon: p.lon, state: p.state });
  };

  return (
    <div className="relative">
      <label htmlFor={id} className="mb-1.5 block text-sm font-semibold text-muted">{label}</label>
      <div className="relative flex items-center gap-2">
        <input
          id={id}
          data-testid={testId}
          className={inputClass}
          value={text}
          placeholder={placeholder}
          autoComplete="off"
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
          onChange={(e) => {
            typed.current = true;
            setText(e.target.value);
            if (value) onChange(null);
          }}
          onFocus={() => shown.length && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          onKeyDown={(e) => {
            if (!open || !shown.length) return;
            if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(shown.length - 1, a + 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
            if (e.key === "Enter" && active >= 0) { e.preventDefault(); pick(shown[active]); }
            if (e.key === "Escape") setOpen(false);
          }}
        />
        {busy && <Spinner className="absolute right-3 h-5 w-5 text-muted" />}
        {adornment}
      </div>
      {open && (shown.length > 0 || shownError) && (
        <ul id={listId} role="listbox"
          className="animate-in absolute z-[1100] mt-2 max-h-72 w-full overflow-auto rounded-2xl border border-line bg-white p-1 shadow-xl">
          {shown.map((p, i) => (
            <li key={`${p.lat},${p.lon},${i}`} id={`${listId}-${i}`} role="option" aria-selected={i === active}
              className={`cursor-pointer rounded-xl px-3 py-2.5 ${i === active ? "bg-navy-100" : "hover:bg-navy-100"}`}
              onMouseDown={(e) => { e.preventDefault(); pick(p); }}>
              <p className="font-medium text-ink">{p.name}</p>
              <p className="text-xs text-muted">{p.label}</p>
            </li>
          ))}
          {shownError && <li className="px-3 py-2.5 text-sm text-muted" role="option" aria-selected={false}>{shownError}</li>}
          {shown.length > 0 && <li className="px-3 pb-1 pt-2 text-[10px] text-muted" aria-hidden>{t("search.attribution")}</li>}
        </ul>
      )}
    </div>
  );
}
