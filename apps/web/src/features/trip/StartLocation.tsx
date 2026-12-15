"use client";

import { useState } from "react";

import { CrosshairIcon } from "@/components/Icons";
import { Notice, Spinner } from "@/components/ui";
import { api } from "@/lib/api/client";
import { GeoError, getCurrentFix, inIndia } from "@/lib/geolocation";
import { useLocale, useTranslations } from "@/lib/i18n";
import type { SavedPlace } from "@/lib/storage";

import { PlaceSearch } from "./PlaceSearch";

/** Starting point: device location (on request) with manual search as the always-available fallback. */
export function StartLocation({ value, onChange }: { value: SavedPlace | null; onChange: (p: SavedPlace | null) => void }) {
  const t = useTranslations();
  const { locale } = useLocale();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "info" | "warn"; text: string } | null>(null);

  const locate = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const fix = await getCurrentFix();
      if (!inIndia(fix.lat, fix.lon)) {
        setMsg({ tone: "warn", text: t("geo.outsideIndia") });
        return;
      }
      let place: SavedPlace = { name: t("map.you"), label: t("map.you"), lat: fix.lat, lon: fix.lon, state: null };
      try {
        const r = await api.reverse(fix.lat, fix.lon, locale);
        if (r) place = { name: r.name || place.name, label: r.label || place.label, lat: fix.lat, lon: fix.lon, state: r.state };
      } catch {
        /* reverse geocoding is optional; the coordinates are enough to route */
      }
      onChange(place);
      const meters = Math.round(fix.accuracy);
      setMsg({ tone: meters > 500 ? "warn" : "info",
        text: meters > 500 ? t("planner.locationLowAccuracy", { meters }) : t("planner.locationFound", { meters }) });
    } catch (e) {
      const reason = e instanceof GeoError ? e.reason : "unavailable";
      setMsg({ tone: "warn", text: t(`geo.${reason}`) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      <PlaceSearch id="from" testId="from-input" label={t("planner.from")} placeholder={t("planner.fromPlaceholder")}
        value={value} onChange={(p) => { if (p) setMsg(null); onChange(p); }}
        adornment={
          <button type="button" onClick={locate} disabled={busy} data-testid="locate"
            className="flex min-h-12 shrink-0 items-center gap-1.5 rounded-2xl border border-line bg-white px-3 text-sm font-semibold text-navy-800 hover:bg-navy-100"
            aria-label={t("planner.useMyLocation")} title={t("planner.useMyLocation")}>
            {busy ? <Spinner className="h-5 w-5" /> : <CrosshairIcon />}
            <span className="hidden sm:inline">{busy ? t("planner.locating") : t("planner.useMyLocation")}</span>
          </button>
        } />
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
      {!msg && <p className="text-xs text-muted">{t("geo.consent")}</p>}
    </div>
  );
}
