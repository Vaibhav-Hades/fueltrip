"use client";

import { Card } from "@/components/ui";
import { useTranslations } from "@/lib/i18n";

export function PrivacyView() {
  const t = useTranslations();
  const keys = ["noAccount", "location", "providers", "local", "analytics", "contact"] as const;
  return (
    <main className="mx-auto max-w-3xl space-y-4 px-4 pb-16 pt-6">
      <h1 className="text-2xl font-extrabold text-navy-900">{t("privacy.title")}</h1>
      <p className="text-sm text-muted">{t("privacy.updated", { date: "2026-12-15" })}</p>
      <Card className="space-y-3 leading-relaxed">
        {keys.map((k) => <p key={k}>{t(`privacy.${k}`)}</p>)}
      </Card>
    </main>
  );
}
