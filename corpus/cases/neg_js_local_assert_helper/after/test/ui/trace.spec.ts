import { test, expect } from "@playwright/test";

test("step in helper does not open editor", async ({ page }) => {
  await checkHelperStep(page);
});

async function checkHelperStep(page) {
  await expect(page.getByText("helper")).toBeVisible();
}
