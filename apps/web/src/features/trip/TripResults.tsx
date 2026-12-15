"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ArrowLeftIcon } from "@/components/Icons";
import { Badge, Button, Card, Notice, Spinner } from "@/components/ui";
import { ApiError, api, type Estimate, type Pump, type PumpsResult } from "@/lib/api/client";
import * as f from "@/lib/format";
import { useLocale, useTranslations } from "@/lib/i18n";
import { storage } from "@/lib/storage";
import { useTrip } from "@/lib/trip";

import { CostCard, FuelEstimateCard, PriceCard } from "./Cards";
import { CorridorToggle, PumpDetails, PumpList } from "./Pumps";

const RouteMap = dynamic(() => import("./RouteMap"), {
  ssr: false,
  loading: () => <div className="flex h-72 items-center justify-center rounded-2xl bg-surface text-muted"><Spinner className="h-6 w-6" /></div>,
});

type PriceChoice = "auto" | "last_known" | "user";

export function TripResults() {
  const t = useTranslations();
  const { locale } = useLocale();
  const { trip, route, setRoute, setTrip, ready } = useTrip();
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [pumpState, setPumpState] = useState<{ key: string; data: PumpsResult | null; error: string | null } | null>(null);
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [reserve, setReserve] = useState<0 | 10 | 20>(trip?.reservePct ?? 0);
  const [corridor, setCorridor] = useState(1000);
  const [priceChoice, setPriceChoice] = useState<PriceChoice>("auto");
  const [userPrice, setUserPrice] = useState<string | null>(null);
  const [selected, setSelected] = useState<Pump | null>(null);
  const savedRecent = useRef(false);

  useEffect(() => {
    storage.userPrice().then((p) => {
      if (p) {
        setUserPrice(p);
        setPriceChoice("user");
      }
    });
  }, []);

  const errText = useCallback((e: unknown) => {
    const code = e instanceof ApiError ? e.code : "generic";
    return t.has(`errors.${code}`) ? t(`errors.${code}`) : t("errors.generic");
  }, [t]);

  const reroute = useCallback(async () => {
    if (!trip) return null;
    const r = await api.route({ start: { lat: trip.from.lat, lon: trip.from.lon }, destination: { lat: trip.to.lat, lon: trip.to.lon },
      vehicle_category: trip.vehicle.category });
    setRoute(r);
    return r;
  }, [trip, setRoute]);

  // Fuel estimate (re-runs when reserve or price choice changes)
  useEffect(() => {
    if (!trip || !route) return;
    let live = true;
    const run = async (routeId: string, retry: boolean): Promise<void> => {
      try {
        const e = await api.estimate({
          route_id: routeId,
          variant_id: trip.vehicle.variantId ?? null,
          user_mileage_kmpl: trip.vehicle.userMileageKmpl ? trip.vehicle.userMileageKmpl : null,
          vehicle_age_years: trip.vehicle.ageYears ?? null,
          reserve_pct: reserve,
          region: trip.from.state ?? trip.to.state ?? null,
          price_choice: priceChoice === "user" && !userPrice ? "auto" : priceChoice,
          user_price_inr: priceChoice === "user" ? userPrice : null,
        });
        if (!live) return;
        setEstimate(e);
        setError(null);
        if (!savedRecent.current) {
          savedRecent.current = true;
          storage.addRecentTrip({ id: trip.id, from: trip.from, to: trip.to, vehicle: trip.vehicle, distanceM: route.distance_m,
            planningLitres: e.quantities?.planning_litres, createdAt: new Date().toISOString() });
        }
      } catch (err) {
        if (err instanceof ApiError && err.code === "route_expired_or_unknown" && retry) {
          const r = await reroute().catch(() => null);
          if (r) return run(r.route_id, false);
        }
        if (live) setError(errText(err));
      }
    };
    run(route.route_id, true);
    return () => { live = false; };
  }, [trip, route, reserve, priceChoice, userPrice, reroute, errText]);

  // Pumps along route (re-runs when the route, corridor or retry counter changes). Loading is derived from
  // whether the stored result belongs to the current request key.
  const pumpKey = route ? `${route.route_id}:${corridor}:${retry}` : "";
  useEffect(() => {
    if (!route || !pumpKey) return;
    let live = true;
    api.pumps(route.route_id, corridor)
      .then((p) => live && setPumpState({ key: pumpKey, data: p, error: null }))
      .catch(async (err) => {
        if (err instanceof ApiError && err.code === "route_expired_or_unknown") {
          await reroute().catch(() => null);
          return;
        }
        if (live) setPumpState((prev) => ({ key: pumpKey, data: prev?.data ?? null, error: t("pumps.error") }));
      });
    return () => { live = false; };
  }, [route, corridor, pumpKey, reroute, t]);
  const loadingPumps = !pumpState || pumpState.key !== pumpKey;
  const pumps = pumpState?.data ?? null;
  const pumpError = !loadingPumps ? pumpState?.error ?? null : null;

  if (!ready) return <main className="p-6"><Spinner className="h-6 w-6" /></main>;
  if (!trip || !route) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 text-center">
        <p className="mb-4 text-muted">{t("errors.route_expired_or_unknown")}</p>
        <Link href="/" className="font-semibold text-navy-700 underline">{t("nav.plan")}</Link>
      </main>
    );
  }

  const vehicleLabel = trip.vehicle.modelName
    ? [trip.vehicle.brandName, trip.vehicle.modelName, trip.vehicle.variantName].filter(Boolean).join(" ")
    : t(`vehicle.${trip.vehicle.category}`);

  return (
    <main className="mx-auto max-w-5xl overflow-x-hidden px-4 pb-16 pt-4">
      <div className="mb-4 flex items-center gap-2">
        <Link href="/" className="flex items-center gap-1 rounded-xl px-2 py-2 text-sm font-semibold text-navy-700 hover:bg-navy-100">
          <ArrowLeftIcon /> {t("results.recalculate")}
        </Link>
      </div>

      <Card className="mb-4 bg-navy-900 text-white">
        <p className="text-xs uppercase tracking-wide text-white/60">{t("results.title")}</p>
        <h1 className="mt-1 text-lg font-bold leading-snug sm:text-xl" data-testid="trip-title">
          {trip.from.name} <span className="text-saffron-400">→</span> {trip.to.name}
        </h1>
        <p className="text-sm text-white/70">{vehicleLabel}</p>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <div className="rounded-2xl bg-white/10 p-3">
            <p className="text-xs text-white/60">{t("results.distance")}</p>
            <p className="text-2xl font-extrabold" data-testid="distance">{t("results.km", { value: f.kmFromMeters(route.distance_m, locale) })}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-3">
            <p className="text-xs text-white/60">{t("results.duration")}</p>
            <p className="text-2xl font-extrabold">{f.duration(route.duration_s, locale)}</p>
          </div>
        </div>
        <p className="mt-2 text-xs text-white/60">
          {t("results.routeProvider", { provider: route.provider, profile: route.profile })}
          {route.is_test_fixture && <> <Badge tone="test">{t("app.testData")}</Badge></>}
        </p>
        {route.warnings.filter((w) => t.has(`warnings.${w}`)).map((w) => (
          <p key={w} className="mt-1 text-xs text-saffron-400">⚠ {t(`warnings.${w}`)}</p>
        ))}
      </Card>

      {error && <div className="mb-4"><Notice tone="error">{error}</Notice></div>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="min-w-0 space-y-4">
          {estimate ? (
            <>
              <FuelEstimateCard estimate={estimate} reservePct={reserve} onReserve={(v) => { setReserve(v); setTrip({ ...trip, reservePct: v }, route); }} />
              <PriceCard estimate={estimate} userPrice={userPrice}
                onUseLastKnown={() => setPriceChoice("last_known")}
                onUserPrice={(p) => { setUserPrice(p); setPriceChoice(p ? "user" : "auto"); storage.setUserPrice(p); }} />
              <CostCard estimate={estimate} />
            </>
          ) : !error ? (
            <Card><p className="flex items-center gap-2 text-muted"><Spinner className="h-5 w-5" /> {t("results.loading")}</p></Card>
          ) : null}
        </div>

        <div className="min-w-0 space-y-3">
          <Card className="space-y-3">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-navy-900">{t("pumps.title")}</h2>
                <p className="text-sm text-muted" data-testid="pump-count">
                  {loadingPumps ? t("pumps.loading") : pumps ? `${t("pumps.count", { count: pumps.count })} · ${t("pumps.within", { km: corridor / 1000 })}` : ""}
                </p>
              </div>
              <CorridorToggle value={corridor} onChange={(v) => { setSelected(null); setCorridor(v); }} />
            </div>
            <RouteMap route={route} pumps={pumps?.pumps ?? []} selected={selected} onSelect={setSelected} />
            {selected && <PumpDetails pump={selected} onClose={() => setSelected(null)} />}
            <p className="text-xs text-muted">{t("pumps.distanceNote")}</p>
            {pumpError && <Notice tone="error" action={<Button variant="secondary" type="button" onClick={() => setRetry((n) => n + 1)}>{t("errors.retry")}</Button>}>{pumpError}</Notice>}
            {pumps && pumps.count === 0 && <Notice tone="info">{t("pumps.noneFound")}</Notice>}
            {pumps && pumps.count > 0 && <PumpList pumps={pumps.pumps} selected={selected} onSelect={setSelected} />}
          </Card>
        </div>
      </div>
    </main>
  );
}
