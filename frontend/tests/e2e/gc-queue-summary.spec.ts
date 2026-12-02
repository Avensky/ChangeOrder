import { expect, test } from "@playwright/test";
import type { ChangeOrder } from "../../src/features/change-orders/types";
import { mockAuth, signIn } from "./staff-session";

const now = new Date("2026-12-02T12:00:00Z");
const report: ChangeOrder = {
  id: "1", code: "TEST-1", title: "Extra shelf", description: "Fit a shelf.",
  project_id: "harbor", submitted_by: "field", author: "Demo field worker",
  created_at: "2026-11-01", severity: "normal", status: "submitted",
  proposed_cost_cents: 12525, amount: 125.25, impact_days: 0, currency: "USD",
  sent_for_approval: false, approved_scope: null, photo_keys: [], history: [], suggestion: null,
};

function sendEvent(changeId: string, kind: string, time: string) {
  return { id: changeId + time, changeId, kind, time, title: "Sent to GC", person: "Estimator" };
}

for (const role of ["estimator", "manager"] as const) {
  test(`${role} overview follows changes sent to and decided by the GC`, async ({ page }) => {
    await page.clock.install({ time: now });
    await mockAuth(page, role);
    // The Postgres adapter still uses awaiting_client for the status and send event.
    const first = { ...report, status: "awaiting_client", sent_for_approval: true, history: [
      sendEvent("1", "awaiting_client", "2026-11-02T12:00:00Z"),
      sendEvent("1", "awaiting_client", "2026-11-30T12:00:00Z"),
    ] };
    const second = { ...report, id: "2", status: "awaiting_gc", sent_for_approval: true,
      proposed_cost_cents: null, amount: 74.80,
      history: [sendEvent("2", "awaiting_gc", "2026-12-02T09:01:00Z")] };
    let records = [{ ...first, status: "submitted" }, { ...second, status: "in_review" }];
    await page.route("**/api/v1/changes", route => route.fulfill({ json: records }));
    await signIn(page);
    const empty = page.getByText("No changes waiting on the GC.", { exact: true });
    await expect(empty).toBeVisible();

    records = [first, second];
    await page.clock.fastForward(5100);
    await expect(page.getByText("2 waiting", { exact: true })).toBeVisible();
    await expect(page.getByText("$200.05", { exact: true })).toBeVisible();
    await expect(page.getByText("Oldest wait · 2 days", { exact: true })).toBeVisible();

    records = [{ ...first, status: "approved" }, second];
    await page.clock.fastForward(5100);
    await expect(page.getByText("1 waiting", { exact: true })).toBeVisible();
    await expect(page.getByText("$74.80", { exact: true })).toBeVisible();
    await expect(page.getByText("Oldest wait · 2 hours", { exact: true })).toBeVisible();
    await page.clock.fastForward(60_000);
    await expect(page.getByText("Oldest wait · 3 hours", { exact: true })).toBeVisible();

    records = [{ ...first, status: "approved" }, { ...second, status: "declined" }];
    await page.clock.fastForward(5100);
    await expect(empty).toBeVisible();
    await expect(page.getByText(/Oldest .*wait/)).toHaveCount(0);
  });
}

test("an undated proposal still counts and currencies stay separate", async ({ page }) => {
  await mockAuth(page, "manager");
  await page.route("**/api/v1/changes", route => route.fulfill({ json: [
    { ...report, status: "awaiting_gc", amount: 0, proposed_cost_cents: 0 },
    { ...report, id: "2", status: "awaiting_gc", currency: "CAD" },
  ] }));
  await signIn(page);
  await expect(page.getByText("2 waiting", { exact: true })).toBeVisible();
  await expect(page.getByText("$0.00", { exact: true })).toBeVisible();
  await expect(page.getByText("CA$125.25", { exact: true })).toBeVisible();
  await expect(page.getByText(/Oldest .*wait/)).toHaveCount(0);
});
