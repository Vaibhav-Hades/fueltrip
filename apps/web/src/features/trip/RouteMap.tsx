"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";

import type { Pump, RouteResult } from "@/lib/api/client";
import { watchPosition, type GeoFix } from "@/lib/geolocation";
import { useTranslations } from "@/lib/i18n";

// Tile provider adapter: configure a production tile service via env (D8). The OSM standard tile server is
// for development only and requires attribution.
const TILE_URL = process.env.NEXT_PUBLIC_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_ATTRIBUTION = process.env.NEXT_PUBLIC_TILE_ATTRIBUTION ||
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

const pin = (color: string, label: string) =>
  L.divIcon({
    className: "ft-pin",
    html: `<svg width="30" height="40" viewBox="0 0 30 40" aria-label="${label}"><path d="M15 39s13-12.6 13-23A13 13 0 0 0 2 16c0 10.4 13 23 13 23z" fill="${color}" stroke="#fff" stroke-width="2.5"/><circle cx="15" cy="16" r="5" fill="#fff"/></svg>`,
    iconSize: [30, 40],
    iconAnchor: [15, 39],
  });

const youIcon = L.divIcon({ className: "ft-pin", html: '<div class="ft-you"></div>', iconSize: [18, 18], iconAnchor: [9, 9] });

function FitBounds({ coords }: { coords: [number, number][] }) {
  const map = useMap();
  useEffect(() => {
    if (coords.length < 2) return;
    const bounds = L.latLngBounds(coords);
    const fit = () => {
      map.invalidateSize();
      map.fitBounds(bounds, { padding: [24, 24] });
    };
    fit();
    // The container can change size after first render (fonts, layout, WebView); refit when it does.
    const el = map.getContainer();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => fit()) : null;
    ro?.observe(el);
    const t = setTimeout(fit, 300);
    return () => { ro?.disconnect(); clearTimeout(t); };
  }, [coords, map]);
  return null;
}

function FlyTo({ pump }: { pump: Pump | null }) {
  const map = useMap();
  useEffect(() => {
    if (pump) map.flyTo([pump.lat, pump.lon], Math.max(map.getZoom(), 14), { duration: 0.6 });
  }, [pump, map]);
  return null;
}

export default function RouteMap({ route, pumps, selected, onSelect }: {
  route: RouteResult; pumps: Pump[]; selected: Pump | null; onSelect: (p: Pump) => void;
}) {
  const t = useTranslations();
  const [me, setMe] = useState<GeoFix | null>(null);
  const line = useMemo(
    () => (route.geometry.coordinates as [number, number][]).map(([lon, lat]) => [lat, lon] as [number, number]),
    [route.geometry],
  );
  useEffect(() => watchPosition(setMe), []);

  return (
    <div className="isolate h-[46vh] min-h-72 overflow-hidden rounded-2xl border border-line sm:h-[420px]" data-testid="route-map">
      <MapContainer center={line[0]} zoom={11} scrollWheelZoom className="h-full w-full" attributionControl>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} maxZoom={19} />
        <FitBounds coords={line} />
        <FlyTo pump={selected} />
        <Polyline positions={line} pathOptions={{ color: "#0A1A33", weight: 7, opacity: 0.35 }} />
        <Polyline positions={line} pathOptions={{ color: "#ff7a1a", weight: 4 }} />
        <Marker position={[route.start.lat, route.start.lon]} icon={pin("#0f8a4f", t("map.start"))} title={t("map.start")} />
        <Marker position={[route.destination.lat, route.destination.lon]} icon={pin("#b42318", t("map.destination"))}
          title={t("map.destination")} />
        {pumps.map((p) => (
          <CircleMarker key={p.id} center={[p.lat, p.lon]} radius={selected?.id === p.id ? 10 : 7}
            pathOptions={{ color: "#fff", weight: 2, fillColor: selected?.id === p.id ? "#e8650a" : "#14386b", fillOpacity: 1 }}
            eventHandlers={{ click: () => onSelect(p) }}>
            <Popup>{p.name ?? t("pumps.unnamed")}</Popup>
          </CircleMarker>
        ))}
        {me && <Marker position={[me.lat, me.lon]} icon={youIcon} title={t("map.you")} />}
      </MapContainer>
    </div>
  );
}
