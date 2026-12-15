import type { Metadata, Viewport } from "next";
import { Noto_Sans, Noto_Sans_Devanagari } from "next/font/google";

import { Providers } from "./providers";
import "./globals.css";

// Fonts are downloaded at build time and self-hosted in the static export (works offline in the APK).
const noto = Noto_Sans({ subsets: ["latin"], variable: "--font-noto", display: "swap", weight: ["400", "500", "600", "700", "800"] });
const notoDeva = Noto_Sans_Devanagari({ subsets: ["devanagari"], variable: "--font-noto-deva", display: "swap", weight: ["400", "500", "600", "700"] });

export const metadata: Metadata = {
  title: "FuelTrip — petrol for your journey",
  description: "Estimate petrol and cost for a journey in India, and find petrol pumps along your route. No login.",
  applicationName: "FuelTrip",
  icons: { icon: [{ url: "/icon.svg", type: "image/svg+xml" }, { url: "/favicon-48.png", sizes: "48x48" }], apple: "/apple-touch-icon.png" },
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#0A1A33",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${noto.variable} ${notoDeva.variable}`}>
      <body className="antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
