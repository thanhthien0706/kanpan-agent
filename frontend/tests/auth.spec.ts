import { expect, test } from "@playwright/test";

test("signs in, stays signed in after reload, and logs out", async ({ page }) => {
  // The board API does not exist until Part 6, and the logout button is on the board.
  await page.route("**/api/board", (route) =>
    route.fulfill({
      json: { board: { id: "1", title: "My Board" }, columns: [], cards: {} },
    })
  );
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
