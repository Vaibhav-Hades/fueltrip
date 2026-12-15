"use client";

import { CloseIcon, FuelIcon } from "@/components/Icons";
import { Badge, Segmented } from "@/components/ui";
import type { Pump } from "@/lib/api/client";
import * as f from "@/lib/format";
import { useLocale, useTranslations } from "@/lib/i18n";

export function CorridorToggle({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const t = useTranslations();
  return (
    <div className="max-w-xs">
      <Segmented<number> name="corridor" label={t("pumps.corridor")} value={value} onChange={onChange}
        options={[{ value: 1000, label: t("pumps.km1") }, { value: 3000, label: t("pumps.km3") }]} />
    </div>
  );
}

export function PumpList({ pumps, selected, onSelect }: { pumps: Pump[]; selected: Pump | null; onSelect: (p: Pump) => void }) {
  const t = useTranslations();
  const { locale } = useLocale();
  return (
    <ol className="divide-y divide-line" data-testid="pump-list">
      {pumps.map((p) => (
        <li key={p.id}>
          <button type="button" onClick={() => onSelect(p)}
            className={`flex w-full items-center gap-3 px-1 py-3 text-left ${selected?.id === p.id ? "bg-saffron-100" : "hover:bg-navy-100"} rounded-xl`}>
            <span className="flex w-20 shrink-0 flex-col items-center rounded-xl bg-navy-900 px-1 py-1.5 text-white">
              <span className="text-base font-bold leading-tight">{f.kmFromMeters(p.distance_along_route_m, locale)}</span>
              <span className="text-[10px] leading-tight text-white/70">km</span>
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold">{p.name ?? t("pumps.unnamed")}</span>
              <span className="block text-xs text-muted">
                {(p.brand ?? t("pumps.unknownBrand"))} · {t("pumps.fromRoute", { km: f.kmFromMeters(p.distance_from_route_m, locale) })}
              </span>
            </span>
            {p.is_test_fixture && <Badge tone="test">{t("app.testData")}</Badge>}
          </button>
        </li>
      ))}
    </ol>
  );
}

export function PumpDetails({ pump, onClose }: { pump: Pump; onClose: () => void }) {
  const t = useTranslations();
  const { locale } = useLocale();
  const nav = `https://www.google.com/maps/dir/?api=1&destination=${pump.lat},${pump.lon}`;
  return (
    <div role="dialog" aria-label={t("pumps.details")} data-testid="pump-details"
      className="animate-in rounded-2xl border border-line bg-white p-4 shadow-xl">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 rounded-xl bg-saffron-100 p-2 text-saffron-600"><FuelIcon /></span>
        <div className="min-w-0 flex-1">
          <h3 className="font-bold text-navy-900">{pump.name ?? t("pumps.unnamed")}</h3>
          <p className="text-sm text-muted">{pump.brand ?? t("pumps.unknownBrand")}</p>
        </div>
        <button type="button" onClick={onClose} aria-label={t("pumps.close")} className="rounded-xl p-2 hover:bg-navy-100"><CloseIcon /></button>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <div><dt className="text-muted">{t("pumps.alongRoute", { km: f.kmFromMeters(pump.distance_along_route_m, locale) })}</dt></div>
        <div><dt className="text-muted">{t("pumps.fromRoute", { km: f.kmFromMeters(pump.distance_from_route_m, locale) })}</dt></div>
        {pump.address && <div className="col-span-2"><dt className="text-muted">{t("pumps.address")}</dt><dd>{pump.address}</dd></div>}
        <div className="col-span-2"><dt className="text-muted">{t("pumps.dataSource")}</dt>
          <dd>{pump.source}{pump.source_licence ? ` (${pump.source_licence})` : ""}</dd></div>
        <div className="col-span-2"><dt className="text-muted">{t("pumps.lastUpdated")}</dt><dd>{f.date(pump.last_updated, locale)}</dd></div>
      </dl>
      <p className="mt-3 rounded-xl bg-warn-100 px-3 py-2 text-xs text-warn-700">{t("pumps.notVerified", { source: pump.source })}</p>
      <a href={nav} target="_blank" rel="noopener noreferrer"
        className="mt-3 flex min-h-12 w-full items-center justify-center rounded-2xl border border-line bg-white font-semibold text-navy-900 hover:bg-navy-100">
        {t("pumps.navigate")}
      </a>
    </div>
  );
}
