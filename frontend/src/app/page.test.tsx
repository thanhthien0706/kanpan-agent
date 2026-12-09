import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import Home from "@/app/page";

const mockBoard = {
    board: { id: "1", title: "My Board" },
    columns: [
        { id: "1", title: "Backlog", position: 0, cardIds: [] },
    ],
    cards: {},
};

const mockBoardWithCard = {
    board: { id: "1", title: "My Board" },
    columns: [
        { id: "1", title: "Backlog", position: 0, cardIds: ["9"] },
    ],
    cards: {
        "9": {
            id: "9",
            title: "AI created",
            details: "From chat",
        },
    },
};

const signIn = async (password = "password") => {
    await userEvent.type(screen.getByPlaceholderText("user"), "user");
    await userEvent.type(screen.getByPlaceholderText("password"), password);
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
};

const mockBoardFetch = () =>
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockBoard,
        text: async () => "",
    } as Response);

describe("Home page", () => {
    afterEach(() => {
        localStorage.clear();
        vi.restoreAllMocks();
    });

    it("rejects wrong credentials", async () => {
        render(<Home />);
        await signIn("wrong");

        expect(screen.getByText("Incorrect username or password.")).toBeInTheDocument();
        expect(screen.queryByText("Kanban Studio")).not.toBeInTheDocument();
    });

    it("stays signed in after a reload", async () => {
        mockBoardFetch();
        const { unmount } = render(<Home />);
        await signIn();
        await screen.findByText("Kanban Studio");

        unmount();
        render(<Home />);

        expect(await screen.findByText("Kanban Studio")).toBeInTheDocument();
    });

    it("stays signed out after logout and reload", async () => {
        mockBoardFetch();
        const { unmount } = render(<Home />);
        await signIn();
        await userEvent.click(await screen.findByRole("button", { name: /log out/i }));
        expect(screen.getByText("Welcome back")).toBeInTheDocument();

        unmount();
        render(<Home />);

        expect(screen.getByText("Welcome back")).toBeInTheDocument();
    });

    it("shows the login screen by default", () => {
        render(<Home />);
        expect(screen.getByText("Welcome back")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    });

    it("allows signing in with demo credentials", async () => {
        vi.spyOn(globalThis, "fetch").mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: async () => mockBoard,
            text: async () => "",
        } as Response);

        render(<Home />);
        await userEvent.type(screen.getByPlaceholderText("user"), "user");
        await userEvent.type(screen.getByPlaceholderText("password"), "password");
        await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

        expect(await screen.findByText("Kanban Studio")).toBeInTheDocument();
        vi.restoreAllMocks();
    });

    it("applies chat updates to the board", async () => {
        vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
            const url = String(input);
            if (url.includes("/api/board")) {
                return {
                    ok: true,
                    status: 200,
                    json: async () => mockBoard,
                    text: async () => "",
                } as Response;
            }
            if (url.includes("/api/chat")) {
                return {
                    ok: true,
                    status: 200,
                    json: async () => ({
                        response: "Created a card.",
                        actions: [{ type: "create_card" }],
                        board: mockBoardWithCard,
                    }),
                    text: async () => "",
                } as Response;
            }
            return {
                ok: false,
                status: 500,
                text: async () => "Unexpected",
            } as Response;
        });

        render(<Home />);
        await userEvent.type(screen.getByPlaceholderText("user"), "user");
        await userEvent.type(screen.getByPlaceholderText("password"), "password");
        await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

        expect(await screen.findByText("Kanban Studio")).toBeInTheDocument();

        await userEvent.type(screen.getByLabelText("Chat message"), "Add a card");
        await userEvent.click(screen.getByRole("button", { name: /send/i }));

        expect(await screen.findByText("AI created")).toBeInTheDocument();
        vi.restoreAllMocks();
    });
});

describe("Home page board saves", () => {
    const boardWithCard = {
        board: { id: "1", title: "My Board" },
        columns: [{ id: "1", title: "Backlog", position: 0, cardIds: ["9"] }],
        cards: { "9": { id: "9", title: "Write docs", details: "Draft" } },
    };

    // Answers GET /api/board with `board`; other calls get `writeStatus`.
    const mockServer = (writeStatus = 204, board: unknown = boardWithCard) =>
        vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
            const isRead = String(input).includes("/api/board");
            const status = isRead ? 200 : writeStatus;
            return {
                ok: status < 400,
                status,
                json: async () => (isRead ? board : { id: "10" }),
                text: async () => (status < 400 ? "" : "nope"),
            } as Response;
        });

    const writes = (spy: ReturnType<typeof mockServer>) =>
        spy.mock.calls
            .filter(([url]) => !String(url).includes("/api/board"))
            .map(([url, init]) => ({
                url: String(url),
                method: init?.method,
                body: init?.body ? JSON.parse(String(init.body)) : undefined,
            }));

    afterEach(() => {
        localStorage.clear();
        vi.restoreAllMocks();
    });

    it("shows an error with log out and retry when the first load fails", async () => {
        const spy = vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("down"));
        render(<Home />);
        await signIn();

        expect(await screen.findByText("Unable to load the board from the server.")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /log out/i })).toBeInTheDocument();

        spy.mockResolvedValue({
            ok: true,
            status: 200,
            json: async () => boardWithCard,
            text: async () => "",
        } as Response);
        await userEvent.click(screen.getByRole("button", { name: /try again/i }));
        expect(await screen.findByText("Write docs")).toBeInTheDocument();
    });

    it("saves a card edit and keeps the board on screen while refreshing", async () => {
        const spy = mockServer();
        render(<Home />);
        await signIn();
        await userEvent.click(await screen.findByRole("button", { name: "Edit Write docs" }));

        const title = screen.getByLabelText("Card title");
        await userEvent.clear(title);
        await userEvent.type(title, "Ship docs");
        await userEvent.click(screen.getByRole("button", { name: "Save" }));

        expect(screen.queryByText("Loading your board")).not.toBeInTheDocument();
        await vi.waitFor(() => expect(writes(spy)).toHaveLength(1));
        expect(writes(spy)[0]).toEqual({
            url: "/api/cards/9",
            method: "PATCH",
            body: { title: "Ship docs", details: "Draft" },
        });
    });

    it("saves a column rename on blur and not per keystroke", async () => {
        const spy = mockServer();
        render(<Home />);
        await signIn();
        const input = await screen.findByLabelText("Column title");

        await userEvent.clear(input);
        await userEvent.type(input, "Ideas");
        expect(writes(spy)).toHaveLength(0);

        await userEvent.keyboard("{Enter}");
        await vi.waitFor(() => expect(writes(spy)).toHaveLength(1));
        expect(writes(spy)[0]).toMatchObject({ url: "/api/columns/1", method: "PATCH", body: { title: "Ideas" } });
    });

    it("shows an error and reloads the board when a save fails", async () => {
        mockServer(500);
        render(<Home />);
        await signIn();
        const input = await screen.findByLabelText("Column title");

        await userEvent.clear(input);
        await userEvent.type(input, "Ideas{Enter}");

        expect(await screen.findByText("Unable to save column changes.")).toBeInTheDocument();
        await vi.waitFor(() => expect(screen.getByLabelText("Column title")).toHaveValue("Backlog"));
    });

    it("adds a card through the API and shows the server's version", async () => {
        const spy = mockServer(201);
        render(<Home />);
        await signIn();
        await userEvent.click(await screen.findByRole("button", { name: /add a card/i }));
        await userEvent.type(screen.getByPlaceholderText("Card title"), "New one");
        await userEvent.click(screen.getByRole("button", { name: /add card/i }));

        await vi.waitFor(() => expect(writes(spy)).toHaveLength(1));
        expect(writes(spy)[0]).toMatchObject({
            url: "/api/cards",
            method: "POST",
            body: { column_id: 1, title: "New one", details: "No details yet." },
        });
    });
});

describe("Home page chat", () => {
    const board = {
        board: { id: "1", title: "My Board" },
        columns: [{ id: "1", title: "Backlog", position: 0, cardIds: [] }],
        cards: {},
    };

    const mockChatServer = (chat: () => Partial<Response>) =>
        vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
            if (String(input).includes("/api/chat")) {
                return chat() as Response;
            }
            return { ok: true, status: 200, json: async () => board, text: async () => "" } as Response;
        });

    const chatBodies = (spy: ReturnType<typeof mockChatServer>) =>
        spy.mock.calls
            .filter(([url]) => String(url).includes("/api/chat"))
            .map(([, init]) => JSON.parse(String(init?.body)));

    afterEach(() => {
        localStorage.clear();
        vi.restoreAllMocks();
    });

    it("sends earlier messages as history and shows the reply", async () => {
        let n = 0;
        const spy = mockChatServer(() => {
            n += 1;
            return { ok: true, status: 200, json: async () => ({ response: `Reply ${n}`, actions: [] }), text: async () => "" };
        });
        render(<Home />);
        await signIn();
        const input = await screen.findByLabelText("Chat message");

        await userEvent.type(input, "First{Enter}");
        expect(await screen.findByText("Reply 1")).toBeInTheDocument();
        await userEvent.type(input, "Second{Enter}");
        expect(await screen.findByText("Reply 2")).toBeInTheDocument();

        expect(chatBodies(spy)).toEqual([
            { message: "First", history: [], apply_updates: true },
            {
                message: "Second",
                history: [
                    { role: "user", content: "First" },
                    { role: "assistant", content: "Reply 1" },
                ],
                apply_updates: true,
            },
        ]);
    });

    it("shows an error when the assistant fails and keeps the board", async () => {
        mockChatServer(() => ({ ok: false, status: 502, text: async () => "bad" }));
        render(<Home />);
        await signIn();
        await userEvent.type(await screen.findByLabelText("Chat message"), "Add a card{Enter}");

        expect(await screen.findByText("The assistant could not answer. Please try again.")).toBeInTheDocument();
        expect(within(screen.getByTestId("chat-messages")).getByText("Add a card")).toBeInTheDocument();
        expect(screen.queryByText(/something went wrong/i)).not.toBeInTheDocument();
        expect(screen.getByLabelText("Column title")).toHaveValue("Backlog");
    });
});

