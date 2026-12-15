"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, Card } from "@/components/ui";
import * as f from "@/lib/format";
import { useLocale, useTranslations } from "@/lib/i18n";
import { storage, type RecentTrip } from "@/lib/storage";

export function RecentTrips() {
  const t = useTranslations();
  const { locale } = useLocale();
  const router = useRouter();
  const [trips, setTrips] = useState<RecentTrip[] | null>(null);
  const load = () => storage.recentTrips().then(setTrips);
  useEffect(() => { load(); }, []);

  const open = async (trip: RecentTrip) => {
    await storage.setDraft({ from: trip.from, to: trip.to, vehicle: trip.vehicle });
    router.push("/");
  };

  return (
    <main className="mx-auto max-w-3xl space-y-4 px-4 pb-16 pt-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-extrabold text-navy-900">{t("recent.title")}</h1>
        {!!trips?.length && <Button variant="ghost" type="button" onClick={async () => { await storage.clearRecentTrips(); load(); }}>{t("recent.clear")}</Button>}
      </div>
      {trips && trips.length === 0 && <Card><p className="text-muted">{t("recent.empty")}</p></Card>}
      <ul className="space-y-3">
        {trips?.map((trip) => (
          <li key={trip.id}>
            <Card className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{trip.from.name} → {trip.to.name}</p>
                <p className="text-sm text-muted">
                  {trip.vehicle.modelName ?? t(`vehicle.${trip.vehicle.category}`)}
                  {trip.distanceM ? ` · ${t("results.km", { value: f.kmFromMeters(trip.distanceM, locale) })}` : ""}
                  {trip.planningLitres ? ` · ${t("results.litres", { value: f.num(trip.planningLitres, locale, 2) })}` : ""}
                  {` · ${f.date(trip.createdAt, locale)}`}
                </p>
              </div>
              <Button variant="secondary" type="button" onClick={() => open(trip)}>{t("recent.open")}</Button>
              <Button variant="ghost" type="button" onClick={async () => { await storage.removeRecentTrip(trip.id); load(); }}>{t("recent.remove")}</Button>
            </Card>
          </li>
        ))}
      </ul>
    </main>
  );
}
