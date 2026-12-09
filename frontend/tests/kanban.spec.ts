import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";

const headers = { "X-User": "user" };
const DEFAULT_TITLES = ["Backlog", "Discovery", "In Progress", "Review", "Done"];

// The database persists between runs, so every test starts by emptying the board
// and restoring the column titles through the API.
test.beforeEach(async ({ request }) => {
  const board = await (await request.get("/api/board", { headers })).json();
  for (const [index, column] of board.columns.entries()) {
    await request.patch(`/api/columns/${column.id}`, {
      headers,
      data: { title: DEFAULT_TITLES[index] },
    });
  }
  for (const cardId of Object.keys(board.cards)) {
    await request.delete(`/api/cards/${cardId}`, { headers });
  }
});

const seedCard = async (request: APIRequestContext, columnIndex: number, title: string) => {
  const board = await (await request.get("/api/board", { headers })).json();
  await request.post("/api/cards", {
    headers,
    data: { column_id: Number(board.columns[columnIndex].id), title, details: "Seeded." },
  });
};

const login = async (page: Page) => {
  await page.goto("/");
  await page.getByPlaceholder("user").fill("user");
  await page.getByPlaceholder("password").fill("password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
};

const columns = (page: Page) => page.locator('[data-testid^="column-"]');
const column = (page: Page, index: number) => columns(page).nth(index);

const dragCardTo = async (page: Page, card: Locator, target: Locator) => {
  const cardBox = await card.boundingBox();
  const targetBox = await target.boundingBox();
  if (!cardBox || !targetBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }
  await page.mouse.move(cardBox.x + cardBox.width / 2, cardBox.y + cardBox.height / 2);
  await page.mouse.down();
  await page.mouse.move(targetBox.x + targetBox.width / 2, targetBox.y + 120, { steps: 12 });
  await page.mouse.up();
};

test("loads an empty board with five columns", async ({ page }) => {
  await login(page);
  await expect(columns(page)).toHaveCount(5);
  await expect(page.locator("article")).toHaveCount(0);
});

test("adds a card and keeps it after a reload", async ({ page }) => {
  await login(page);
  const backlog = column(page, 0);
  await backlog.getByRole("button", { name: /add a card/i }).click();
  await backlog.getByPlaceholder("Card title").fill("Playwright card");
  await backlog.getByPlaceholder("Details").fill("Added via e2e.");
  await backlog.getByRole("button", { name: /add card/i }).click();
  await expect(backlog.getByText("Playwright card")).toBeVisible();

  await page.reload();
  await expect(column(page, 0).getByText("Playwright card")).toBeVisible();
  await expect(column(page, 0).getByText("Added via e2e.")).toBeVisible();
});

test("edits a card and keeps the change after a reload", async ({ page, request }) => {
  await seedCard(request, 0, "Draft title");
  await login(page);
  await page.getByRole("button", { name: "Edit Draft title", exact: true }).click();
  await page.getByLabel("Card title").fill("Final title");
  await page.getByLabel("Card details").fill("Final details");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Final title")).toBeVisible();

  await page.reload();
  await expect(page.getByText("Final title")).toBeVisible();
  await expect(page.getByText("Final details")).toBeVisible();
});

test("moves a card between columns and keeps it after a reload", async ({ page, request }) => {
  await seedCard(request, 0, "Move me");
  await login(page);
  await dragCardTo(page, page.locator("article", { hasText: "Move me" }), column(page, 3));
  await expect(column(page, 3).getByText("Move me")).toBeVisible();

  await page.reload();
  await expect(column(page, 3).getByText("Move me")).toBeVisible();
  await expect(column(page, 0).getByText("Move me")).toHaveCount(0);
});

test("deletes a card and keeps it gone after a reload", async ({ page, request }) => {
  await seedCard(request, 1, "Delete me");
  await login(page);
  await page.getByRole("button", { name: "Delete Delete me", exact: true }).click();
  await expect(page.getByText("Delete me")).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(page.getByText("Delete me")).toHaveCount(0);
});

test("renames a column and keeps the name after a reload", async ({ page }) => {
  await login(page);
  const title = column(page, 2).getByLabel("Column title");
  await title.fill("Doing");
  await title.press("Enter");
  await expect(title).not.toBeFocused();

  await page.reload();
  await expect(column(page, 2).getByLabel("Column title")).toHaveValue("Doing");
});

test("shows the assistant's reply and the board change it made", async ({ page, request }) => {
  // The model is mocked: the response carries the board as if the AI had added a card.
  const board = await (await request.get("/api/board", { headers })).json();
  board.columns[0].cardIds = ["9999"];
  board.cards["9999"] = { id: "9999", title: "Card from the AI", details: "Created by chat." };
  let sent: { message: string; apply_updates: boolean } | undefined;
  await page.route("**/api/chat", async (route) => {
    sent = route.request().postDataJSON();
    await route.fulfill({
      json: { response: "I added a card to Backlog.", actions: [{ type: "create_card" }], board },
    });
  });

  await login(page);
  await expect(column(page, 0).getByText("Card from the AI")).toHaveCount(0);

  await page.getByLabel("Chat message").fill("Add a card to Backlog");
  await page.getByRole("button", { name: "Send" }).click();

  const messages = page.getByTestId("chat-messages");
  await expect(messages.getByText("Add a card to Backlog")).toBeVisible();
  await expect(messages.getByText("I added a card to Backlog.")).toBeVisible();
  await expect(column(page, 0).getByText("Card from the AI")).toBeVisible();
  expect(sent).toMatchObject({ message: "Add a card to Backlog", apply_updates: true });
});
