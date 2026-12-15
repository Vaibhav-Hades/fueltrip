"use client";

import { useState } from "react";

import { Badge, Button, Card, inputClass, Notice, Segmented } from "@/components/ui";
import type { Estimate, MileageRef } from "@/lib/api/client";
import * as f from "@/lib/format";
import { useLocale, useTranslations } from "@/lib/i18n";

function Stat({ label, value, sub, strong }: { label: string; value: string; sub?: string; strong?: boolean }) {
  return (
    <div className={`rounded-2xl p-3 ${strong ? "bg-navy-900 text-white" : "bg-surface"}`}>
      <p className={`text-xs ${strong ? "text-white/70" : "text-muted"}`}>{label}</p>
      <p className={`mt-0.5 font-extrabold tracking-tight ${strong ? "text-3xl text-saffron-400" : "text-xl text-navy-900"}`}>{value}</p>
      {sub && <p className={`text-xs ${strong ? "text-white/70" : "text-muted"}`}>{sub}</p>}
    </div>
  );
}

function RefLine({ r }: { r: MileageRef }) {
  const t = useTranslations();
  const { locale } = useLocale();
  return (
    <p className="text-xs text-muted">
      {t("results.source")}:{" "}
      <a className="underline" href={r.source_url} target="_blank" rel="noopener noreferrer">{r.source_organization}</a>
      {" · "}{t("results.methodology")}: {r.test_methodology || t("results.notStated")}
      {r.verified_on && <> · {t("results.verifiedOn", { date: f.date(r.verified_on, locale) })}</>}
      {r.is_test_fixture && <> <Badge tone="test">{t("app.testData")}</Badge></>}
    </p>
  );
}

export function FuelEstimateCard({ estimate, reservePct, onReserve }: {
  estimate: Estimate; reservePct: 0 | 10 | 20; onReserve: (v: 0 | 10 | 20) => void;
}) {
  const t = useTranslations();
  const { locale } = useLocale();
  const q = estimate.quantities;
  const m = estimate.mileage;
  return (
    <Card className="space-y-4" data-testid="fuel-card">
      {q ? (
        <div className="grid gap-2 sm:grid-cols-3">
          <Stat strong label={t("results.baseFuel")} value={t("results.litres", { value: f.num(q.base_litres, locale, 2) })} />
          <Stat label={t("results.reserve", { pct: q.reserve_pct })} value={t("results.litres", { value: f.num(q.reserve_litres, locale, 2) })} />
          <Stat label={t("results.planning")} value={t("results.litres", { value: f.num(q.planning_litres, locale, 2) })} />
        </div>
      ) : (
        <Notice tone="warn" title={t("results.basis_unavailable")}>{t("results.mileageUnavailable")}</Notice>
      )}
      <Segmented<0 | 10 | 20> name="reserve" label={t("results.reserveLabel")} value={reservePct} onChange={onReserve}
        options={[{ value: 0, label: t("results.none") }, { value: 10, label: "10%" }, { value: 20, label: "20%" }]} />
      <p className="-mt-2 text-xs text-muted">{t("results.reserveHelp")}</p>
      <div className="rounded-2xl border border-line p-3">
        <p className="text-sm font-semibold text-navy-900">
          {t("results.mileageUsed")}: {m.kmpl ? `${f.num(m.kmpl, locale, 2)} ${t("vehicle.kmpl")}` : "—"}{" "}
          <Badge tone={m.basis === "unavailable" ? "warn" : "neutral"}>{t(`results.basis_${m.basis}`)}</Badge>
        </p>
        {m.reference && <RefLine r={m.reference} />}
        {m.comparisons.filter((c) => c.category === "independent_test").map((c) => (
          <div key={c.id} className="mt-2 border-t border-line pt-2">
            <p className="text-sm">{t("results.independentTest")}: <b>{f.num(c.kmpl, locale, 2)} {t("vehicle.kmpl")}</b></p>
            <RefLine r={c} />
          </div>
        ))}
        {estimate.vehicle_age_years !== null && estimate.vehicle_age_years !== undefined && (
          <p className="mt-2 text-xs text-muted">{t("vehicle.ageNote")}</p>
        )}
      </div>
    </Card>
  );
}

export function PriceCard({ estimate, onUseLastKnown, onUserPrice, userPrice }: {
  estimate: Estimate; onUseLastKnown: () => void; onUserPrice: (p: string | null) => void; userPrice: string | null;
}) {
  const t = useTranslations();
  const { locale } = useLocale();
  const p = estimate.price;
  const [draft, setDraft] = useState(userPrice ?? "");
  const [bad, setBad] = useState(false);
  const apply = () => {
    const n = Number(draft);
    if (!(n > 0 && n < 1000)) return setBad(true);
    setBad(false);
    onUserPrice(n.toFixed(2));
  };
  const priceForm = (
    <div className="flex gap-2">
      <label htmlFor="user-price" className="sr-only">{t("price.enterPrice")}</label>
      <input id="user-price" data-testid="user-price" inputMode="decimal" className={inputClass} placeholder={t("price.enterPrice")}
        value={draft} onChange={(e) => setDraft(e.target.value.replace(/[^0-9.]/g, "").slice(0, 7))} aria-invalid={bad} />
      <Button type="button" variant="secondary" onClick={apply}>{t("price.apply")}</Button>
    </div>
  );
  return (
    <Card className="space-y-3" data-testid="price-card">
      <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
        {t("price.title")} {p.is_test_fixture && <Badge tone="test">{t("app.testData")}</Badge>}
      </h2>
      {p.state === "verified" && p.price_inr && (
        <div>
          <p className="text-2xl font-extrabold text-navy-900">{t("price.perLitre", { price: f.inr(p.price_inr, locale) })}</p>
          <p className="text-sm text-muted">
            <Badge tone="ok">{t("price.verified")}</Badge>{" "}
            {p.is_today ? t("price.today", { date: f.date(p.effective_date, locale) }) : t("price.effective", { date: f.date(p.effective_date, locale) })}
            {p.source_name && <> · <a className="underline" href={p.source_url ?? "#"} target="_blank" rel="noopener noreferrer">{p.source_name}</a></>}
          </p>
        </div>
      )}
      {p.state === "under_review" && (
        <Notice tone="warn" title={t("price.underReview")}
          action={<Button type="button" variant="secondary" onClick={onUseLastKnown}>{t("price.useLastKnown")}</Button>}>
          {t("price.underReviewBody", { price: f.inr(p.displayed_previous_price_inr ?? "0", locale), date: f.date(p.effective_date, locale) })}
        </Notice>
      )}
      {p.state === "last_known_by_choice" && p.price_inr && (
        <Notice tone="warn" title={t("price.perLitre", { price: f.inr(p.price_inr, locale) })}>
          {t("price.lastKnownWarning", { date: f.date(p.effective_date, locale) })}
        </Notice>
      )}
      {p.state === "user_entered" && p.price_inr && (
        <div className="flex items-center justify-between gap-2">
          <div>
            <p className="text-2xl font-extrabold text-navy-900">{t("price.perLitre", { price: f.inr(p.price_inr, locale) })}</p>
            <p className="text-sm text-muted">{t("price.userEntered")}</p>
          </div>
          <Button type="button" variant="ghost" onClick={() => { setDraft(""); onUserPrice(null); }}>{t("price.clearPrice")}</Button>
        </div>
      )}
      {p.state === "unavailable" && (
        <Notice tone="info" title={t("price.unavailable")}
          action={p.last_known_available ? <Button type="button" variant="secondary" onClick={onUseLastKnown}>{t("price.useLastKnown")}</Button> : undefined}>
          {t("price.unavailableBody")} {p.last_known_available && t("price.lastKnownOffer")}
        </Notice>
      )}
      {p.state !== "verified" && p.state !== "user_entered" && priceForm}
      {bad && <p className="text-sm text-danger-700">{t("price.invalidPrice")}</p>}
    </Card>
  );
}

export function CostCard({ estimate }: { estimate: Estimate }) {
  const t = useTranslations();
  const { locale } = useLocale();
  const c = estimate.cost;
  return (
    <Card data-testid="cost-card">
      <h2 className="mb-3 text-base font-bold text-navy-900">{t("cost.title")}</h2>
      {c ? (
        <div className="grid gap-2 sm:grid-cols-3">
          <Stat strong label={t("cost.base")} value={f.inr(c.base_cost, locale, 0)} />
          <Stat label={t("cost.reserve")} value={f.inr(c.reserve_cost, locale, 0)} />
          <Stat label={t("cost.planning")} value={f.inr(c.planning_cost, locale, 0)} />
        </div>
      ) : (
        <Notice tone="info" title={t("cost.unavailable")}>{t("cost.unavailableBody")}</Notice>
      )}
    </Card>
  );
}
