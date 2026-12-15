"use client";

/** Current trip request shared between the planner and results pages (kept in sessionStorage only). */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import type { RouteResult } from "./api/client";
import type { SavedPlace, VehicleChoice } from "./storage";

export interface TripRequest {
  id: string;
  from: SavedPlace;
  to: SavedPlace;
  vehicle: VehicleChoice;
  reservePct: 0 | 10 | 20;
}

interface TripCtx {
  trip: TripRequest | null;
  route: RouteResult | null;
  setTrip: (t: TripRequest | null, r?: RouteResult | null) => void;
  setRoute: (r: RouteResult | null) => void;
  ready: boolean;
}

const Ctx = createContext<TripCtx>({ trip: null, route: null, setTrip: () => undefined, setRoute: () => undefined, ready: false });
const KEY = "fueltrip.trip";

export function TripProvider({ children }: { children: ReactNode }) {
  const [trip, setTripState] = useState<TripRequest | null>(null);
  const [route, setRouteState] = useState<RouteResult | null>(null);
  const [ready, setReady] = useState(false);
  // One-time restore from sessionStorage after mount (storage is not available during the static build).
  /* eslint-disable react-hooks/set-state-in-effect -- hydration-safe one-time read of device storage */
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(KEY);
      if (raw) {
        const v = JSON.parse(raw);
        setTripState(v.trip ?? null);
        setRouteState(v.route ?? null);
      }
    } catch {
      /* ignore */
    }
    setReady(true);
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */
  const persist = (t: TripRequest | null, r: RouteResult | null) => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify({ trip: t, route: r }));
    } catch {
      /* quota: keep in memory */
    }
  };
  const setTrip = useCallback((t: TripRequest | null, r: RouteResult | null = null) => {
    setTripState(t);
    setRouteState(r);
    persist(t, r);
  }, []);
  const setRoute = useCallback((r: RouteResult | null) => {
    setRouteState(r);
    setTripState((t) => {
      persist(t, r);
      return t;
    });
  }, []);
  return <Ctx.Provider value={{ trip, route, setTrip, setRoute, ready }}>{children}</Ctx.Provider>;
}

export const useTrip = () => useContext(Ctx);
export const newId = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
