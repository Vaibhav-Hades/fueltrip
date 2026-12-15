"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PinIcon, SwapIcon } from "@/components/Icons";
import { Button, Card, Notice } from "@/components/ui";
import { ApiError, api } from "@/lib/api/client";
import { useTranslations } from "@/lib/i18n";
import { storage, type SavedPlace, type SavedVehicle, type VehicleChoice } from "@/lib/storage";
import { newId, useTrip } from "@/lib/trip";

import { PlaceSearch } from "./PlaceSearch";
import { StartLocation } from "./StartLocation";
import { VehicleDetails, VehiclePicker } from "./VehiclePicker";

interface Draft {
  from: SavedPlace | null;
  to: SavedPlace | null;
  vehicle: VehicleChoice;
}

export function TripPlanner() {
  const t = useTranslations();
  const router = useRouter();
  const { setTrip } = useTrip();
  const [from, setFrom] = useState<SavedPlace | null>(null);
  const [to, setTo] = useState<SavedPlace | null>(null);
  const [vehicle, setVehicle] = useState<VehicleChoice>({ category: "motorcycle", ageYears: 0 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    storage.draft().then((d) => {
      const draft = d as Draft | null;
      if (draft) {
        setFrom(draft.from);
        setTo(draft.to);
        if (draft.vehicle) setVehicle(draft.vehicle);
      }
      setLoaded(true);
    });
  }, []);
  useEffect(() => {
    if (loaded) storage.setDraft({ from, to, vehicle } satisfies Draft);
  }, [from, to, vehicle, loaded]);

  const validate = () => {
    const p: string[] = [];
    if (!from) p.push(t("planner.needStart"));
    if (!to) p.push(t("planner.needDestination"));
    const hasMileage = !!vehicle.userMileageKmpl && Number(vehicle.userMileageKmpl) > 0;
    if (!vehicle.variantId && !hasMileage) p.push(t("planner.needVehicle"));
    setProblems(p);
    return p.length === 0;
  };

  const calculate = async () => {
    setError(null);
    if (!validate() || !from || !to) return;
    setBusy(true);
    try {
      const route = await api.route({ start: { lat: from.lat, lon: from.lon }, destination: { lat: to.lat, lon: to.lon },
        vehicle_category: vehicle.category });
      setTrip({ id: newId(), from, to, vehicle, reservePct: 0 }, route);
      router.push("/results/");
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      setError(t.has(`errors.${code}`) ? t(`errors.${code}`) : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  };

  const saveVehicle = async () => {
    const label = vehicle.notListed || !vehicle.modelName
      ? `${t(`vehicle.${vehicle.category}`)} · ${vehicle.userMileageKmpl ?? "?"} ${t("vehicle.kmpl")}`
      : [vehicle.brandName, vehicle.modelName, vehicle.variantName].filter(Boolean).join(" ");
    const v: SavedVehicle = { ...vehicle, id: newId(), label, savedAt: new Date().toISOString() };
    await storage.saveVehicle(v);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <main className="mx-auto max-w-3xl px-4 pb-16 pt-5 sm:pt-8">
      <div className="mb-5">
        <h1 className="text-2xl font-extrabold tracking-tight text-navy-900 sm:text-3xl">{t("planner.title")}</h1>
        <p className="mt-1 text-muted">{t("app.tagline")}</p>
      </div>

      <div className="space-y-4">
        <Card className="animate-in relative z-30 space-y-4">
          <StartLocation value={from} onChange={setFrom} />
          <div className="flex justify-center">
            <button type="button" onClick={() => { setFrom(to); setTo(from); }} aria-label={t("planner.swap")}
              className="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-white text-navy-700 hover:bg-navy-100">
              <SwapIcon />
            </button>
          </div>
          <PlaceSearch id="to" testId="to-input" label={t("planner.to")} placeholder={t("planner.toPlaceholder")} value={to}
            onChange={setTo} bias={from ? { lat: from.lat, lon: from.lon } : null}
            adornment={<span className="flex min-h-12 shrink-0 items-center px-1 text-saffron-600"><PinIcon /></span>} />
        </Card>

        <Card className="animate-in relative z-20 space-y-4">
          <h2 className="text-base font-bold text-navy-900">{t("planner.vehicle")}</h2>
          <VehiclePicker value={vehicle} onChange={setVehicle} />
        </Card>

        <Card className="animate-in space-y-4">
          <h2 className="text-base font-bold text-navy-900">{t("planner.details")}</h2>
          <VehicleDetails value={vehicle} onChange={setVehicle} />
          <div className="flex justify-end">
            <Button variant="ghost" type="button" onClick={saveVehicle}>{saved ? t("vehicle.saved") : t("vehicle.saveVehicle")}</Button>
          </div>
        </Card>

        {problems.length > 0 && (
          <Notice tone="warn"><ul className="list-disc pl-5">{problems.map((p) => <li key={p}>{p}</li>)}</ul></Notice>
        )}
        {error && <Notice tone="error">{error}</Notice>}

        <div className="sticky bottom-3 z-10">
          <Button type="button" className="w-full text-lg" busy={busy} onClick={calculate} data-testid="calculate">
            {busy ? t("planner.calculating") : t("planner.calculate")}
          </Button>
        </div>
      </div>
    </main>
  );
}
