/**
 * On-device storage (IndexedDB via idb-keyval, with an in-memory fallback).
 * Recent trips, saved vehicles, the user's own mileage and price never leave the device.
 */
import { createStore, del, get, set } from "idb-keyval";

import type { Category } from "./api/client";

export interface SavedPlace {
  name: string;
  label: string;
  lat: number;
  lon: number;
  state?: string | null;
}

export interface VehicleChoice {
  category: Category;
  brandId?: string;
  brandName?: string;
  modelId?: string;
  modelName?: string;
  variantId?: string;
  variantName?: string;
  notListed?: boolean;
  ageYears?: number;
  userMileageKmpl?: string; // stays local
}

export interface SavedVehicle extends VehicleChoice {
  id: string;
  label: string;
  savedAt: string;
}

export interface RecentTrip {
  id: string;
  from: SavedPlace;
  to: SavedPlace;
  vehicle: VehicleChoice;
  distanceM?: number;
  planningLitres?: string;
  createdAt: string;
}

const memory = new Map<string, unknown>();
let store: ReturnType<typeof createStore> | null = null;
function idb() {
  if (typeof indexedDB === "undefined") return null;
  try {
    store ??= createStore("fueltrip", "kv");
    return store;
  } catch {
    return null;
  }
}

async function read<T>(key: string, fallback: T): Promise<T> {
  const s = idb();
  try {
    if (s) return ((await get<T>(key, s)) ?? fallback) as T;
  } catch {
    /* fall through to memory */
  }
  return (memory.get(key) as T) ?? fallback;
}

async function write<T>(key: string, value: T): Promise<void> {
  const s = idb();
  memory.set(key, value);
  try {
    if (s) await set(key, value, s);
  } catch {
    /* memory only */
  }
}

export const storage = {
  async recentTrips(): Promise<RecentTrip[]> {
    return read<RecentTrip[]>("recentTrips", []);
  },
  async addRecentTrip(t: RecentTrip): Promise<void> {
    const list = (await this.recentTrips()).filter((x) => x.id !== t.id);
    await write("recentTrips", [t, ...list].slice(0, 20));
  },
  async removeRecentTrip(id: string): Promise<void> {
    await write("recentTrips", (await this.recentTrips()).filter((x) => x.id !== id));
  },
  async clearRecentTrips(): Promise<void> {
    await write("recentTrips", []);
  },
  async savedVehicles(): Promise<SavedVehicle[]> {
    return read<SavedVehicle[]>("savedVehicles", []);
  },
  async saveVehicle(v: SavedVehicle): Promise<void> {
    const list = (await this.savedVehicles()).filter((x) => x.id !== v.id);
    await write("savedVehicles", [v, ...list].slice(0, 20));
  },
  async removeVehicle(id: string): Promise<void> {
    await write("savedVehicles", (await this.savedVehicles()).filter((x) => x.id !== id));
  },
  async userPrice(): Promise<string | null> {
    return read<string | null>("userPrice", null);
  },
  async setUserPrice(p: string | null): Promise<void> {
    if (p === null) {
      memory.delete("userPrice");
      const s = idb();
      if (s) await del("userPrice", s).catch(() => undefined);
      return;
    }
    await write("userPrice", p);
  },
  async draft(): Promise<unknown> {
    return read<unknown>("plannerDraft", null);
  },
  async setDraft(d: unknown): Promise<void> {
    await write("plannerDraft", d);
  },
};

export const vehicleKey = (v: VehicleChoice) =>
  [v.category, v.variantId || v.modelId || "custom", v.notListed ? "custom" : ""].join(":");
