import { expect, test } from "@playwright/test";

test("signs in, stays signed in after reload, and logs out", async ({ page }) => {
  const board = page.getByRole("heading", { name: "Kanban Studio" });
  const login = page.getByRole("heading", { name: "Welcome back" });

  await page.goto("/");
  await expect(login).toBeVisible();
  await page.getByPlaceholder("user").fill("user");
  await page.getByPlaceholder("password").fill("password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(board).toBeVisible();

  await page.reload();
  await expect(board).toBeVisible();

  await page.getByRole("button", { name: /log out/i }).click();
  await expect(login).toBeVisible();
  await page.reload();
  await expect(login).toBeVisible();
});
