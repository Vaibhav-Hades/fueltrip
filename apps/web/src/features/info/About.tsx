"use client";

import { useEffect, useState } from "react";

import { Badge, Card } from "@/components/ui";
import { api, type DataSource } from "@/lib/api/client";
import * as f from "@/lib/format";
import { useLocale, useTranslations } from "@/lib/i18n";

export function AboutView() {
  const t = useTranslations();
  const { locale } = useLocale();
  const [sources, setSources] = useState<DataSource[] | null>(null);
  useEffect(() => {
    api.dataSources().then(setSources).catch(() => setSources([]));
  }, []);
  return (
    <main className="mx-auto max-w-3xl space-y-4 px-4 pb-16 pt-6">
      <h1 className="text-2xl font-extrabold text-navy-900">{t("about.title")}</h1>
      <Card className="space-y-3 leading-relaxed text-ink">
        <p>{t("about.p1")}</p>
        <p>{t("about.p2")}</p>
        <p>{t("about.p3")}</p>
        <p className="text-xs text-muted">{t("about.version", { version: "0.1.0" })}</p>
      </Card>
      <Card>
        <h2 className="mb-3 font-bold text-navy-900">{t("about.dataSources")}</h2>
        <ul className="space-y-3 text-sm" data-testid="data-sources">
          {(sources ?? []).map((s) => (
            <li key={s.code} className="rounded-xl bg-surface p-3">
              <p className="font-semibold">{s.name} {s.is_test_fixture && <Badge tone="test">{t("app.testData")}</Badge>}</p>
              <p className="text-muted">
                {s.licence}{s.attribution ? ` · ${s.attribution}` : ""}
                {s.records !== null && s.records !== undefined ? ` · ${f.num(s.records, locale, 0)}` : ""}
                {s.last_import_at ? ` · ${f.date(s.last_import_at, locale)}` : ""}
              </p>
            </li>
          ))}
          <li className="rounded-xl bg-surface p-3">
            <p className="font-semibold">OpenStreetMap</p>
            <p className="text-muted">Map tiles, routing and place search data © OpenStreetMap contributors (ODbL)</p>
          </li>
        </ul>
      </Card>
    </main>
  );
}
