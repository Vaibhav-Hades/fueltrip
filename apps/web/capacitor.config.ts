import type { CapacitorConfig } from "@capacitor/cli";

// The same static Next.js export (out/) is packaged into the Android app.
// API base URL is baked in at build time via NEXT_PUBLIC_API_BASE (see docs/android.md).
// FUELTRIP_ANDROID_DEV=1 allows a plain-HTTP local backend (e.g. http://10.0.2.2:8000) for development only;
// release builds must use an HTTPS API and leave it unset.
const dev = process.env.FUELTRIP_ANDROID_DEV === "1";

const config: CapacitorConfig = {
  // Placeholder application ID: confirm ownership of the domain/brand before any release (decision D10).
  appId: "in.fueltrip.app",
  appName: "FuelTrip",
  webDir: "out",
  server: {
    // Dev builds talk to a plain-HTTP local API, so the WebView origin must also be http (no mixed content).
    // Release builds keep https://localhost and require an HTTPS API.
    androidScheme: dev ? "http" : "https",
    ...(dev ? { cleartext: true } : {}),
  },
  android: {
    allowMixedContent: dev,
    backgroundColor: "#0A1A33",
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 1500,
      launchAutoHide: false,
      backgroundColor: "#0A1A33",
      showSpinner: false,
      androidScaleType: "CENTER_CROP",
    },
    StatusBar: { style: "DARK", backgroundColor: "#0A1A33", overlaysWebView: false },
  },
};

export default config;
