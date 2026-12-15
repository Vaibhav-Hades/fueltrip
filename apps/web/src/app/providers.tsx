"use client";

import { useEffect, useState, type ReactNode } from "react";

import { Header } from "@/components/Header";
import { Badge } from "@/components/ui";
import { api } from "@/lib/api/client";
import { I18nProvider, useTranslations } from "@/lib/i18n";
import { TripProvider } from "@/lib/trip";

function FixtureBanner() {
  const t = useTranslations();
  const [fixtures, setFixtures] = useState(false);
  useEffect(() => {
    api.health().then((h) => setFixtures(h.test_fixtures_enabled)).catch(() => undefined);
  }, []);
  if (!fixtures) return null;
  return (
    <div className="bg-danger-100 py-1 text-center text-xs text-danger-700" role="note">
      <Badge tone="test">{t("app.testData")}</Badge>
    </div>
  );
}

function NativeShell() {
  useEffect(() => {
    (async () => {
      const { Capacitor } = await import("@capacitor/core");
      if (!Capacitor.isNativePlatform()) return;
      const [{ StatusBar, Style }, { SplashScreen }] = await Promise.all([
        import("@capacitor/status-bar"),
        import("@capacitor/splash-screen"),
      ]);
      await StatusBar.setStyle({ style: Style.Dark }).catch(() => undefined);
      await StatusBar.setBackgroundColor({ color: "#0A1A33" }).catch(() => undefined);
      await SplashScreen.hide().catch(() => undefined);
    })();
  }, []);
  return null;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <I18nProvider>
      <TripProvider>
        <NativeShell />
        <Header />
        <FixtureBanner />
        <div className="safe-bottom">{children}</div>
      </TripProvider>
    </I18nProvider>
  );
}
