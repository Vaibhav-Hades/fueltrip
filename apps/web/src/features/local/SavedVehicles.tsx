"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, Card } from "@/components/ui";
import { useTranslations } from "@/lib/i18n";
import { storage, type SavedVehicle } from "@/lib/storage";

export function SavedVehicles() {
  const t = useTranslations();
  const router = useRouter();
  const [list, setList] = useState<SavedVehicle[] | null>(null);
  const load = () => storage.savedVehicles().then(setList);
  useEffect(() => { load(); }, []);

  const use = async (v: SavedVehicle) => {
    const draft = ((await storage.draft()) as Record<string, unknown> | null) ?? {};
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    const { id, label, savedAt, ...vehicle } = v;
    await storage.setDraft({ from: null, to: null, ...draft, vehicle });
    router.push("/");
  };

  return (
    <main className="mx-auto max-w-3xl space-y-4 px-4 pb-16 pt-6">
      <h1 className="text-2xl font-extrabold text-navy-900">{t("saved.title")}</h1>
      {list && list.length === 0 && <Card><p className="text-muted">{t("saved.empty")}</p></Card>}
      <ul className="space-y-3">
        {list?.map((v) => (
          <li key={v.id}>
            <Card className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{v.label}</p>
                <p className="text-sm text-muted">
                  {t(`vehicle.${v.category}`)}{v.userMileageKmpl ? ` · ${v.userMileageKmpl} ${t("vehicle.kmpl")}` : ""}
                  {v.ageYears !== undefined ? ` · ${t("vehicle.ageYears", { years: v.ageYears })}` : ""}
                </p>
              </div>
              <Button variant="secondary" type="button" onClick={() => use(v)}>{t("saved.use")}</Button>
              <Button variant="ghost" type="button" onClick={async () => { await storage.removeVehicle(v.id); load(); }}>{t("saved.remove")}</Button>
            </Card>
          </li>
        ))}
      </ul>
    </main>
  );
}
