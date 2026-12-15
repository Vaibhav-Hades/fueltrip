"use client";

import { useEffect, useMemo, useState } from "react";

import { CarIcon, MotorcycleIcon, ScooterIcon } from "@/components/Icons";
import { Badge, FieldLabel, inputClass, Notice, Segmented, Spinner } from "@/components/ui";
import { api, type Brand, type Category, type Model, type Variant } from "@/lib/api/client";
import { useTranslations } from "@/lib/i18n";
import type { VehicleChoice } from "@/lib/storage";

const selectClass = `${inputClass} disabled:bg-surface disabled:text-muted`;

export function VehiclePicker({ value, onChange }: { value: VehicleChoice; onChange: (v: VehicleChoice) => void }) {
  const t = useTranslations();
  const [brands, setBrands] = useState<Brand[] | null>(null);
  const [models, setModels] = useState<Model[]>([]);
  const [variants, setVariants] = useState<Variant[]>([]);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Model[] | null>(null);
  const [error, setError] = useState(false);

  // Brands per category
  useEffect(() => {
    let live = true;
    setBrands(null);
    setError(false);
    api.brands(value.category).then((b) => live && setBrands(b)).catch(() => live && (setBrands([]), setError(true)));
    return () => { live = false; };
  }, [value.category]);

  useEffect(() => {
    if (!value.brandId) return setModels([]);
    api.models({ brand_id: value.brandId, category: value.category }).then(setModels).catch(() => setError(true));
  }, [value.brandId, value.category]);

  useEffect(() => {
    if (!value.modelId) return setVariants([]);
    api.variants(value.modelId).then(setVariants).catch(() => setError(true));
  }, [value.modelId]);

  // Search across brand/model names
  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) return setFound(null);
    const h = setTimeout(() => api.models({ q, category: value.category }).then(setFound).catch(() => setFound([])), 300);
    return () => clearTimeout(h);
  }, [query, value.category]);

  const variant = useMemo(() => variants.find((v) => v.id === value.variantId), [variants, value.variantId]);
  const set = (patch: Partial<VehicleChoice>) => onChange({ ...value, ...patch });
  const icons = { motorcycle: <MotorcycleIcon />, scooter: <ScooterIcon />, car: <CarIcon /> };

  return (
    <div className="space-y-4">
      <Segmented<Category> name="category" label={t("vehicle.category")} value={value.category}
        onChange={(c) => onChange({ category: c, ageYears: value.ageYears, userMileageKmpl: value.userMileageKmpl })}
        options={(["motorcycle", "scooter", "car"] as const).map((c) => ({ value: c, label: t(`vehicle.${c}`), icon: icons[c] }))} />

      {brands === null ? (
        <p className="flex items-center gap-2 text-sm text-muted"><Spinner className="h-4 w-4" /> {t("vehicle.loading")}</p>
      ) : error ? (
        <Notice tone="warn">{t("vehicle.loadError")}</Notice>
      ) : brands.length === 0 ? (
        <Notice tone="info">{t("vehicle.emptyCatalogue")}</Notice>
      ) : !value.notListed ? (
        <div className="space-y-3">
          <div>
            <FieldLabel htmlFor="vsearch">{t("vehicle.searchPlaceholder")}</FieldLabel>
            <input id="vsearch" className={inputClass} value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder={t("vehicle.searchPlaceholder")} />
            {found && (
              <ul className="mt-2 space-y-1">
                {found.length === 0 && <li className="text-sm text-muted">{t("vehicle.emptyCatalogue")}</li>}
                {found.slice(0, 8).map((m) => (
                  <li key={m.id}>
                    <button type="button" className="w-full rounded-xl px-3 py-2 text-left hover:bg-navy-100"
                      onClick={() => { setQuery(""); setFound(null); onChange({ ...value, brandId: m.brand_id, brandName: m.brand_name, modelId: m.id, modelName: m.name, variantId: undefined, variantName: undefined }); }}>
                      <span className="font-medium">{m.brand_name} {m.name}</span>
                      {m.is_test_fixture && <span className="ml-2"><Badge tone="test">{t("app.testData")}</Badge></span>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <FieldLabel htmlFor="brand">{t("vehicle.brand")}</FieldLabel>
              <select id="brand" data-testid="brand" className={selectClass} value={value.brandId ?? ""}
                onChange={(e) => { const b = brands.find((x) => x.id === e.target.value); set({ brandId: b?.id, brandName: b?.name, modelId: undefined, modelName: undefined, variantId: undefined, variantName: undefined }); }}>
                <option value="">{t("vehicle.choose")}</option>
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>
            <div>
              <FieldLabel htmlFor="model">{t("vehicle.model")}</FieldLabel>
              <select id="model" data-testid="model" className={selectClass} value={value.modelId ?? ""} disabled={!value.brandId}
                onChange={(e) => { const m = models.find((x) => x.id === e.target.value); set({ modelId: m?.id, modelName: m?.name, variantId: undefined, variantName: undefined }); }}>
                <option value="">{t("vehicle.choose")}</option>
                {models.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
            </div>
            <div>
              <FieldLabel htmlFor="variant">{t("vehicle.variant")}</FieldLabel>
              <select id="variant" data-testid="variant" className={selectClass} value={value.variantId ?? ""} disabled={!value.modelId}
                onChange={(e) => { const v = variants.find((x) => x.id === e.target.value); set({ variantId: v?.id, variantName: v?.name }); }}>
                <option value="">{t("vehicle.choose")}</option>
                {variants.map((v) => <option key={v.id} value={v.id}>{v.name}{v.engine_cc ? ` · ${t("vehicle.engineCc", { cc: v.engine_cc })}` : ""}</option>)}
              </select>
            </div>
          </div>
          {variant && (
            <div className="flex flex-wrap gap-2">
              <Badge tone={variant.has_approved_official_mileage ? "ok" : "warn"}>
                {variant.has_approved_official_mileage ? t("vehicle.officialAvailable") : t("vehicle.noOfficial")}
              </Badge>
              {variant.is_test_fixture && <Badge tone="test">{t("app.testData")}</Badge>}
            </div>
          )}
        </div>
      ) : null}

      <label className="flex min-h-11 items-center gap-3 text-sm font-medium text-navy-900">
        <input type="checkbox" className="h-5 w-5 accent-[#14386b]" checked={!!value.notListed} data-testid="not-listed"
          onChange={(e) => set({ notListed: e.target.checked, brandId: undefined, brandName: undefined, modelId: undefined, modelName: undefined, variantId: undefined, variantName: undefined })} />
        {t("vehicle.notListed")}
      </label>
      {value.notListed && <p className="-mt-2 text-xs text-muted">{t("vehicle.notListedHelp")}</p>}
    </div>
  );
}

export function VehicleDetails({ value, onChange }: { value: VehicleChoice; onChange: (v: VehicleChoice) => void }) {
  const t = useTranslations();
  const age = value.ageYears ?? 0;
  const mileageOk = !value.userMileageKmpl || (Number(value.userMileageKmpl) > 0 && Number(value.userMileageKmpl) < 200);
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div>
        <FieldLabel htmlFor="age">{t("vehicle.age")}</FieldLabel>
        <div className="flex items-center gap-2">
          <button type="button" aria-label="−" className="h-12 w-12 rounded-2xl border border-line bg-white text-xl font-bold"
            onClick={() => onChange({ ...value, ageYears: Math.max(0, age - 1) })}>−</button>
          <input id="age" inputMode="numeric" className={`${inputClass} text-center`} value={age}
            onChange={(e) => { const n = parseInt(e.target.value.replace(/\D/g, "") || "0", 10); onChange({ ...value, ageYears: Math.min(60, n) }); }} />
          <button type="button" aria-label="+" className="h-12 w-12 rounded-2xl border border-line bg-white text-xl font-bold"
            onClick={() => onChange({ ...value, ageYears: Math.min(60, age + 1) })}>+</button>
        </div>
        <p className="mt-1 text-xs text-muted">{t("vehicle.ageYears", { years: age })}. {t("vehicle.ageNote")}</p>
      </div>
      <div>
        <FieldLabel htmlFor="mileage" hint={t("vehicle.myMileageHelp")}>{t("vehicle.myMileage")}</FieldLabel>
        <div className="relative">
          <input id="mileage" data-testid="mileage" inputMode="decimal" className={inputClass} value={value.userMileageKmpl ?? ""}
            aria-invalid={!mileageOk}
            onChange={(e) => onChange({ ...value, userMileageKmpl: e.target.value.replace(/[^0-9.]/g, "").slice(0, 6) || undefined })} />
          <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-sm text-muted">{t("vehicle.kmpl")}</span>
        </div>
      </div>
    </div>
  );
}
