/**
 * Location access for web (navigator.geolocation) and Android (Capacitor Geolocation).
 * Every failure is mapped to a reason code so the UI can fall back to manual entry; nothing blocks the app.
 */
import { Capacitor } from "@capacitor/core";

export type GeoFailure = "denied" | "unavailable" | "timeout" | "unsupported";
export interface GeoFix {
  lat: number;
  lon: number;
  accuracy: number;
}
export class GeoError extends Error {
  constructor(public reason: GeoFailure) {
    super(reason);
  }
}

const OPTIONS = { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 };

function mapWebError(e: GeolocationPositionError): GeoFailure {
  if (e.code === e.PERMISSION_DENIED) return "denied";
  if (e.code === e.TIMEOUT) return "timeout";
  return "unavailable";
}

async function nativeFix(): Promise<GeoFix> {
  const { Geolocation } = await import("@capacitor/geolocation");
  let perm = await Geolocation.checkPermissions();
  if (perm.location !== "granted" && perm.coarseLocation !== "granted") {
    perm = await Geolocation.requestPermissions({ permissions: ["location", "coarseLocation"] });
  }
  if (perm.location !== "granted" && perm.coarseLocation !== "granted") throw new GeoError("denied");
  try {
    const p = await Geolocation.getCurrentPosition(OPTIONS);
    return { lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy };
  } catch (e) {
    const msg = String((e as Error)?.message || "").toLowerCase();
    if (msg.includes("timeout")) throw new GeoError("timeout");
    if (msg.includes("denied") || msg.includes("permission")) throw new GeoError("denied");
    throw new GeoError("unavailable");
  }
}

export async function getCurrentFix(): Promise<GeoFix> {
  if (Capacitor.isNativePlatform()) return nativeFix();
  if (typeof navigator === "undefined" || !navigator.geolocation) throw new GeoError("unsupported");
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy }),
      (e) => reject(new GeoError(mapWebError(e))),
      OPTIONS,
    );
  });
}

/** Watches position for the "you are here" marker. Returns a stop function. Positions are never sent anywhere. */
export function watchPosition(onFix: (f: GeoFix) => void): () => void {
  if (Capacitor.isNativePlatform()) {
    let id: string | null = null;
    let stopped = false;
    import("@capacitor/geolocation").then(({ Geolocation }) =>
      Geolocation.watchPosition(OPTIONS, (p) => p && onFix({ lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy }))
        .then((wid) => {
          id = wid;
          if (stopped) Geolocation.clearWatch({ id: wid });
        })
        .catch(() => undefined),
    );
    return () => {
      stopped = true;
      if (id) import("@capacitor/geolocation").then(({ Geolocation }) => Geolocation.clearWatch({ id: id! }));
    };
  }
  if (typeof navigator === "undefined" || !navigator.geolocation) return () => undefined;
  const id = navigator.geolocation.watchPosition(
    (p) => onFix({ lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy }),
    () => undefined,
    OPTIONS,
  );
  return () => navigator.geolocation.clearWatch(id);
}

export const inIndia = (lat: number, lon: number) => lat >= 6 && lat <= 37.2 && lon >= 68 && lon <= 97.5;
