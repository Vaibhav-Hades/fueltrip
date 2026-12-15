import { afterEach, describe, expect, it, vi } from "vitest";

import en from "@/messages/en.json";
import hi from "@/messages/hi.json";
import { ApiError, api } from "@/lib/api/client";
import * as f from "@/lib/format";
import { inIndia } from "@/lib/geolocation";

function keys(o: Record<string, unknown>, prefix = ""): string[] {
  return Object.entries(o).flatMap(([k, v]) => (v && typeof v === "object" ? keys(v as Record<string, unknown>, `${prefix}${k}.`) : [`${prefix}${k}`]));
}

describe("i18n catalogues", () => {
  it("Hindi has exactly the same keys as English (no missing translations)", () => {
    expect(keys(hi).sort()).toEqual(keys(en).sort());
  });
  it("no empty strings", () => {
    for (const cat of [en, hi]) for (const k of keys(cat)) expect(k.split(".").reduce((o: any, p) => o[p], cat)).not.toBe("");
  });
});

describe("formatting", () => {
  it("formats INR with Indian grouping", () => {
    expect(f.inr("123456.5", "en")).toBe("₹1,23,456.50");
  });
  it("formats km", () => {
    expect(f.kmFromMeters(149012, "en")).toBe("149");
    expect(f.kmFromMeters(4200, "en")).toBe("4.2");
  });
  it("formats durations", () => {
    expect(f.duration(2805, "en")).toBe("47 min");
    expect(f.duration(7500, "en")).toBe("2 h 5 min");
  });
});

describe("geolocation helpers", () => {
  it("knows the India bounding box", () => {
    expect(inIndia(17.38, 78.48)).toBe(true);
    expect(inIndia(51.5, -0.12)).toBe(false);
  });
});

describe("API client error mapping", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("maps backend error codes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: "route_not_found" } }), { status: 422 })));
    await expect(api.health()).rejects.toMatchObject({ code: "route_not_found", status: 422 });
  });
  it("maps network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const err = await api.health().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("network");
  });
  it("sends estimate requests as JSON POST", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.estimate({ route_id: "abcdefgh", reserve_pct: 10, price_choice: "auto" });
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain("/api/v1/fuel/estimate");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body).reserve_pct).toBe(10);
  });
});
