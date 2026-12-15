import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CostCard, FuelEstimateCard, PriceCard } from "@/features/trip/Cards";
import { PumpDetails, PumpList } from "@/features/trip/Pumps";
import type { Estimate, Pump } from "@/lib/api/client";

import { renderIntl } from "./helpers";

const base: Estimate = {
  route_id: "r1",
  vehicle_category: "motorcycle",
  mileage: { basis: "official_claimed", kmpl: "40.00", reference: {
    id: "m1", kmpl: "40.00", category: "official_claimed", source_url: "https://fixtures.invalid/x", source_organization: "TEST FIXTURE",
    source_type: "test_fixture", test_methodology: null, verified_on: "2026-12-15", reviewer: "t", notes: null, is_test_fixture: true },
    comparisons: [] },
  quantities: { distance_km: "100.0", base_litres: "2.50", reserve_pct: 10, reserve_litres: "0.25", planning_litres: "2.75" },
  price: { state: "verified", price_inr: "100.50", displayed_previous_price_inr: null, effective_date: "2026-12-15", source_name: "Src",
    source_url: "https://fixtures.invalid/p", is_today: true, last_known_available: false, is_test_fixture: false, warnings: [] },
  cost: { price_per_litre: "100.50", base_cost: "251.25", reserve_cost: "25.13", planning_cost: "276.38" },
  vehicle_age_years: 5,
  notes: [],
};

describe("FuelEstimateCard", () => {
  it("shows base, reserve and total separately with the mileage source", () => {
    renderIntl(<FuelEstimateCard estimate={base} reservePct={10} onReserve={() => undefined} />);
    expect(screen.getByText("2.5 L")).toBeInTheDocument();
    expect(screen.getByText("Optional safety reserve (10%)")).toBeInTheDocument();
    expect(screen.getByText("2.75 L")).toBeInTheDocument();
    expect(screen.getByText("Official claimed mileage")).toBeInTheDocument();
    expect(screen.getByText(/does not reduce mileage for age/)).toBeInTheDocument();
  });

  it("shows mileage unavailable instead of inventing a value", () => {
    const e = { ...base, mileage: { basis: "unavailable" as const, kmpl: null, reference: null, comparisons: [] }, quantities: null, cost: null };
    renderIntl(<FuelEstimateCard estimate={e} reservePct={0} onReserve={() => undefined} />);
    expect(screen.getAllByText("Mileage unavailable").length).toBeGreaterThan(0);
  });

  it("changes reserve via the selector", () => {
    const onReserve = vi.fn();
    renderIntl(<FuelEstimateCard estimate={base} reservePct={0} onReserve={onReserve} />);
    fireEvent.click(screen.getByLabelText("20%"));
    expect(onReserve).toHaveBeenCalledWith(20);
  });
});

describe("PriceCard states", () => {
  it("verified: shows source and today's effective date", () => {
    renderIntl(<PriceCard estimate={base} userPrice={null} onUseLastKnown={() => undefined} onUserPrice={() => undefined} />);
    expect(screen.getByText("Verified price")).toBeInTheDocument();
    expect(screen.getByText(/Effective today/)).toBeInTheDocument();
  });

  it("under review: previous value shown with warning and explicit choice", () => {
    const onUse = vi.fn();
    const e = { ...base, cost: null, price: { ...base.price, state: "under_review" as const, price_inr: null,
      displayed_previous_price_inr: "100.00", is_today: false, warnings: ["new_price_under_review"] } };
    renderIntl(<PriceCard estimate={e} userPrice={null} onUseLastKnown={onUse} onUserPrice={() => undefined} />);
    expect(screen.getByText("New price under review")).toBeInTheDocument();
    expect(screen.queryByText(/Effective today/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Use last-known price"));
    expect(onUse).toHaveBeenCalled();
  });

  it("unavailable: lets the user enter their own price and validates it", () => {
    const onUser = vi.fn();
    const e = { ...base, cost: null, price: { ...base.price, state: "unavailable" as const, price_inr: null, effective_date: null,
      source_name: null, source_url: null, is_today: false } };
    renderIntl(<PriceCard estimate={e} userPrice={null} onUseLastKnown={() => undefined} onUserPrice={onUser} />);
    expect(screen.getByText("Petrol price unavailable")).toBeInTheDocument();
    fireEvent.change(screen.getByTestId("user-price"), { target: { value: "0" } });
    fireEvent.click(screen.getByText("Apply"));
    expect(onUser).not.toHaveBeenCalled();
    fireEvent.change(screen.getByTestId("user-price"), { target: { value: "104.5" } });
    fireEvent.click(screen.getByText("Apply"));
    expect(onUser).toHaveBeenCalledWith("104.50");
  });

  it("user entered: labelled as user-provided", () => {
    const e = { ...base, price: { ...base.price, state: "user_entered" as const, price_inr: "104.50", source_name: null } };
    renderIntl(<PriceCard estimate={e} userPrice="104.50" onUseLastKnown={() => undefined} onUserPrice={() => undefined} />);
    expect(screen.getByText("Based on the price you entered")).toBeInTheDocument();
  });

  it("last known by choice: warns it may be out of date", () => {
    const e = { ...base, price: { ...base.price, state: "last_known_by_choice" as const, effective_date: "2026-12-01", is_today: false } };
    renderIntl(<PriceCard estimate={e} userPrice={null} onUseLastKnown={() => undefined} onUserPrice={() => undefined} />);
    expect(screen.getByText(/it may be out of date/)).toBeInTheDocument();
  });
});

describe("CostCard", () => {
  it("shows expenditure unavailable when there is no usable price", () => {
    renderIntl(<CostCard estimate={{ ...base, cost: null }} />);
    expect(screen.getByText("Expenditure unavailable")).toBeInTheDocument();
  });
  it("formats INR", () => {
    renderIntl(<CostCard estimate={base} />);
    expect(screen.getByText("₹251")).toBeInTheDocument();
  });
});

const pump: Pump = {
  id: "p1", name: null, brand: "Hindustan Petroleum", brand_code: "hindustan_petroleum", lat: 17.4, lon: 78.5, address: null,
  distance_from_route_m: 420, distance_along_route_m: 12300, verification_status: "listed_unverified",
  source: "OpenStreetMap (Geofabrik extract)", source_code: "osm_geofabrik", source_licence: "ODbL-1.0", source_record_id: "n1",
  last_updated: "2026-12-15T10:00:00Z", last_verified_at: null, is_test_fixture: false,
};

describe("Pumps", () => {
  it("never invents a name and labels straight-line distance", () => {
    renderIntl(<PumpList pumps={[pump]} selected={null} onSelect={() => undefined} />);
    expect(screen.getByText("Unnamed fuel station")).toBeInTheDocument();
    expect(screen.getByText(/0.4 km from route \(straight-line\)/)).toBeInTheDocument();
    expect(screen.queryByText(/detour/i)).not.toBeInTheDocument();
  });
  it("details explain the listing is not verified as open", () => {
    renderIntl(<PumpDetails pump={pump} onClose={() => undefined} />);
    expect(screen.getByText(/Not verified as open/)).toBeInTheDocument();
    expect(screen.getByText(/ODbL-1.0/)).toBeInTheDocument();
  });
  it("renders in Hindi", () => {
    renderIntl(<PumpList pumps={[pump]} selected={null} onSelect={() => undefined} />, "hi");
    expect(screen.getByText("बिना नाम का ईंधन स्टेशन")).toBeInTheDocument();
  });
});
