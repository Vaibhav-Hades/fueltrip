/**
 * Typed client for the FuelTrip API. Types are generated from the backend OpenAPI schema
 * (`pnpm gen:api`), so the contract cannot silently drift. No secrets ever live in the frontend.
 */
import type { components } from "./schema";

export type Schemas = components["schemas"];
export type Place = Schemas["PlaceOut"];
export type Brand = Schemas["BrandOut"];
export type Model = Schemas["ModelOut"];
export type Variant = Schemas["VariantOut"];
export type VariantMileage = Schemas["VariantMileageOut"];
export type MileageRef = Schemas["MileageRefOut"];
export type RouteResult = Schemas["RouteOut"];
export type Estimate = Schemas["EstimateOut"];
export type EstimateInput = Schemas["EstimateIn"];
export type PumpsResult = Schemas["PumpsOut"];
export type Pump = Schemas["PumpOut"];
export type DataSource = Schemas["DataSourceOut"];
export type Category = "motorcycle" | "scooter" | "car";

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public code: string, public status: number, public detail: Record<string, unknown> = {}) {
    super(code);
  }
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), init?.timeoutMs ?? 30000);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: init?.signal ?? ctrl.signal,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch (e) {
    if ((e as Error).name === "AbortError" && init?.signal?.aborted) throw e;
    throw new ApiError("network", 0);
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let code = "generic";
    let detail: Record<string, unknown> = {};
    try {
      const body = await res.json();
      code = body?.error?.code ?? code;
      detail = body?.error ?? {};
    } catch {
      /* non-JSON error */
    }
    throw new ApiError(code, res.status, detail);
  }
  return (await res.json()) as T;
}

const qs = (p: Record<string, string | number | undefined | null>) =>
  new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== "") as [string, string][]).toString();

export const api = {
  health: () => request<Schemas["HealthOut"]>("/api/v1/health"),
  dataSources: () => request<DataSource[]>("/api/v1/meta/data-sources"),
  searchPlaces: (q: string, lang: string, bias?: { lat: number; lon: number }, signal?: AbortSignal) =>
    request<Schemas["PlacesOut"]>(`/api/v1/locations/search?${qs({ q, lang, lat: bias?.lat, lon: bias?.lon })}`, { signal }),
  reverse: (lat: number, lon: number, lang: string) =>
    request<Place | null>(`/api/v1/locations/reverse?${qs({ lat, lon, lang })}`),
  brands: (category: Category) => request<Brand[]>(`/api/v1/vehicles/brands?${qs({ category })}`),
  models: (p: { brand_id?: string; category?: Category; q?: string }) => request<Model[]>(`/api/v1/vehicles/models?${qs(p)}`),
  variants: (model_id: string) => request<Variant[]>(`/api/v1/vehicles/variants?${qs({ model_id })}`),
  mileage: (variantId: string) => request<VariantMileage>(`/api/v1/vehicles/${variantId}/mileage`),
  route: (body: Schemas["RouteIn"]) =>
    request<RouteResult>("/api/v1/trips/route", { method: "POST", body: JSON.stringify(body), timeoutMs: 45000 }),
  estimate: (body: EstimateInput) =>
    request<Estimate>("/api/v1/fuel/estimate", { method: "POST", body: JSON.stringify(body) }),
  prices: (region: string) => request<Schemas["RegionalPriceOut"]>(`/api/v1/fuel/prices?${qs({ region })}`),
  pumps: (route_id: string, corridor_m: number) =>
    request<PumpsResult>(`/api/v1/pumps/near-route?${qs({ route_id, corridor_m })}`),
};
