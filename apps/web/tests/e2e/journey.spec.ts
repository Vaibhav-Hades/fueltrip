import { expect, test, type Page } from "@playwright/test";

// Fixture coordinates (see services/api/tests/fixtures): Secunderabad -> Bhongir has a recorded route.
const SECUNDERABAD = { latitude: 17.4399, longitude: 78.5011 };

async function freshPage(page: Page) {
  await page.goto("/");
  await page.evaluate(async () => {
    localStorage.clear();
    sessionStorage.clear();
    await new Promise((r) => { const req = indexedDB.deleteDatabase("fueltrip"); req.onsuccess = req.onerror = req.onblocked = () => r(null); });
  });
  await page.goto("/");
}

async function chooseDestination(page: Page, text: string, pick: string) {
  await page.getByTestId("to-input").fill(text);
  await page.getByRole("option", { name: new RegExp(pick) }).first().click();
}

async function chooseStartBySearch(page: Page) {
  await page.getByTestId("from-input").fill("Secunder");
  await page.getByRole("option", { name: /Secunderabad/ }).first().click();
}

async function selectMatching(page: Page, testId: string, pattern: RegExp) {
  const select = page.getByTestId(testId);
  const option = select.locator("option", { hasText: pattern }).first();
  await expect(option).toBeAttached();
  await expect(select).toBeEnabled();
  await select.selectOption({ value: (await option.getAttribute("value"))! });
  await expect(select).not.toHaveValue("");
}

async function chooseFixtureVehicle(page: Page, category: "Motorcycle" | "Scooter" | "Car", model: RegExp, variant: RegExp) {
  await page.getByText(category, { exact: true }).click();
  await expect(page.getByText("Loading vehicles…")).toHaveCount(0);
  await selectMatching(page, "brand", /TEST FIXTURE Motors/);
  await selectMatching(page, "model", model);
  await selectMatching(page, "variant", variant);
}

test.describe("FuelTrip journey (test fixtures)", () => {
  test("location detection, destination search, motorcycle estimate, route and pumps", async ({ page, context }) => {
    await context.grantPermissions(["geolocation"]);
    await context.setGeolocation(SECUNDERABAD);
    await freshPage(page);
    await expect(page.getByText("Test data — not real")).toBeVisible();

    await page.getByTestId("locate").click();
    await expect(page.getByTestId("from-input")).toHaveValue(/Secunderabad/);
    await expect(page.getByText(/Using your current location/)).toBeVisible();

    await chooseDestination(page, "Bhong", "Bhongir");
    await chooseFixtureVehicle(page, "Motorcycle", /Fixture Motorcycle/i, /official figure/i);
    await page.getByTestId("calculate").click();

    await expect(page).toHaveURL(/\/results\/?$/);
    await expect(page.getByTestId("distance")).toContainText("47.2 km");
    const fuel = page.getByTestId("fuel-card");
    await expect(fuel).toContainText("Official claimed mileage");
    await expect(fuel).toContainText("40 km/l");
    await expect(fuel).toContainText("1.18 L"); // 47.19 km / 40 km/l
    await expect(fuel).toContainText("Independent test (for comparison)");

    // Reserve is separate and never changes the base figure
    await fuel.getByText("20%", { exact: true }).click();
    await expect(fuel.getByLabel("20%")).toBeChecked();
    await expect(fuel).toContainText("Optional safety reserve (20%)");
    await expect(fuel).toContainText("1.18 L");
    await expect(fuel).toContainText("1.42 L");

    // Verified (fixture) price for Telangana, so the cost is shown
    await expect(page.getByTestId("price-card")).toContainText("Verified price");
    await expect(page.getByTestId("cost-card")).toContainText("₹");

    // Route + pumps
    await expect(page.getByTestId("route-map").locator("path.leaflet-interactive").first()).toBeVisible();
    await expect(page.getByTestId("pump-count")).toContainText(/3 pumps found · Within 1 km/);
    const list = page.getByTestId("pump-list");
    await expect(list).toContainText("Unnamed fuel station");
    await expect(list).not.toContainText("duplicate");
    await page.getByText("3 km", { exact: true }).click();
    await expect(page.getByTestId("pump-count")).toContainText(/4 pumps found · Within 3 km/);
    await list.getByText("TEST FIXTURE Pump A").click();
    await expect(page.getByTestId("pump-details")).toContainText("Not verified as open");
    await expect(page.getByTestId("pump-details")).toContainText("straight-line");

    // No horizontal overflow on a phone-sized screen
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);

    // Recent trip saved locally
    await page.goto("/recent/");
    await expect(page.getByText(/Secunderabad → Bhongir/)).toBeVisible();
  });

  test("GPS denied falls back to manual entry", async ({ page }) => {
    await freshPage(page);
    await page.getByTestId("locate").click();
    await expect(page.getByText(/permission was denied|not available right now|took too long/)).toBeVisible();
    await chooseStartBySearch(page);
    await expect(page.getByTestId("from-input")).toHaveValue(/Secunderabad/);
  });

  test("scooter with own mileage and user-entered price", async ({ page }) => {
    await freshPage(page);
    await chooseStartBySearch(page);
    await chooseDestination(page, "Bhong", "Bhongir");
    await page.getByText("Scooter", { exact: true }).click();
    await page.getByTestId("not-listed").check();
    await page.getByTestId("mileage").fill("45");
    await page.getByTestId("calculate").click();
    await expect(page.getByTestId("fuel-card")).toContainText("Your own mileage");
    await expect(page.getByTestId("fuel-card")).toContainText("1.05 L"); // 47.19 / 45
  });

  test("car variant without verified mileage shows mileage unavailable", async ({ page }) => {
    await freshPage(page);
    await chooseStartBySearch(page);
    await chooseDestination(page, "Bhong", "Bhongir");
    await chooseFixtureVehicle(page, "Car", /Fixture Car/i, /without mileage/i);
    await page.getByTestId("calculate").click();
    await expect(page.getByTestId("fuel-card")).toContainText("We don't have a verified mileage figure");
    await expect(page.getByTestId("cost-card")).toContainText("Expenditure unavailable");
  });

  test("invalid destination shows a clear error", async ({ page }) => {
    await freshPage(page);
    await chooseStartBySearch(page);
    await chooseDestination(page, "Nowhere", "Nowhere Island");
    await page.getByTestId("not-listed").check();
    await page.getByTestId("mileage").fill("40");
    await page.getByTestId("calculate").click();
    await expect(page.getByText("We couldn't find a road route between these places.")).toBeVisible();
  });

  test("routing provider unavailable is handled", async ({ page }) => {
    await freshPage(page);
    await page.getByTestId("from-input").fill("Bengal");
    await page.getByRole("option", { name: /Bengaluru/ }).first().click();
    await chooseDestination(page, "Chenn", "Chennai");
    await page.getByTestId("not-listed").check();
    await page.getByTestId("mileage").fill("18");
    await page.getByTestId("calculate").click();
    await expect(page.getByText("A map service is unavailable right now.")).toBeVisible();
  });

  test("place search unavailable is handled", async ({ page }) => {
    await freshPage(page);
    await page.getByTestId("to-input").fill("unavailable place");
    await expect(page.getByText("Place search is unavailable right now.")).toBeVisible();
  });

  test("Hindi interface", async ({ page }) => {
    await freshPage(page);
    await page.getByLabel("Language").selectOption("hi");
    await expect(page.getByRole("heading", { name: "अपनी यात्रा प्लान करें" })).toBeVisible();
    await expect(page.getByText("मोटरसाइकिल", { exact: true })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  });
});
