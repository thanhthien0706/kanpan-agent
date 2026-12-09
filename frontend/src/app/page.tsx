"use client";

import {
  useCallback,
  useEffect,
  useState,
  useSyncExternalStore,
  type FormEvent,
  type SetStateAction,
} from "react";
import { ChatSidebar } from "@/components/ChatSidebar";
import { KanbanBoard } from "@/components/KanbanBoard";
import {
  fetchBoard,
  createCard,
  deleteCard,
  sendChat,
  toBoardData,
  updateCard,
  updateColumn,
  type ChatMessage,
} from "@/lib/api";
import { findCardLocation, fromCardId, fromColumnId, type BoardData } from "@/lib/kanban";

const CREDENTIALS = { username: "user", password: "password" };

// The signed-in flag lives in localStorage so it survives page reloads.
const AUTH_KEY = "pm-signed-in";
const authListeners = new Set<() => void>();

const subscribeToAuth = (listener: () => void) => {
  authListeners.add(listener);
  return () => {
    authListeners.delete(listener);
  };
};

const readSignedIn = () => localStorage.getItem(AUTH_KEY) !== null;

const setSignedIn = (signedIn: boolean) => {
  if (signedIn) {
    localStorage.setItem(AUTH_KEY, "true");
  } else {
    localStorage.removeItem(AUTH_KEY);
  }
  authListeners.forEach((listener) => listener());
};

export default function Home() {
  const [board, setBoard] = useState<BoardData | null>(null);
  // The static export is prerendered signed out, hence the server value.
  const isAuthenticated = useSyncExternalStore(subscribeToAuth, readSignedIn, () => false);
  const [error, setError] = useState<string | null>(null);
  const [boardError, setBoardError] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatError, setChatError] = useState<string | null>(null);
  const [isChatSending, setIsChatSending] = useState(false);

  const { username } = CREDENTIALS;

  // Refreshing keeps the current board on screen; only the first load shows the loading screen.
  const refreshBoard = useCallback(async () => {
    try {
      setBoard(toBoardData(await fetchBoard(username)));
      return true;
    } catch (err) {
      if (process.env.NODE_ENV === "development") console.error(err);
      return false;
    }
  }, [username]);

  const loadBoard = useCallback(async () => {
    setBoardError(null);
    if (!(await refreshBoard())) {
      setBoardError("Unable to load the board from the server.");
    }
  }, [refreshBoard]);

  const handleBoardChange = useCallback(
    (updater: SetStateAction<BoardData>) => {
      setBoard((prev) => {
        if (!prev) {
          return prev;
        }
        return typeof updater === "function" ? updater(prev) : updater;
      });
    },
    []
  );

  const handleLogin = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const username = String(formData.get("username") || "").trim();
    const password = String(formData.get("password") || "").trim();

    if (username === CREDENTIALS.username && password === CREDENTIALS.password) {
      setSignedIn(true);
      setError(null);
      event.currentTarget.reset();
      return;
    }

    setError("Incorrect username or password.");
  };

  const handleLogout = () => {
    setSignedIn(false);
    setBoard(null);
    setBoardError(null);
    setChatMessages([]);
    setChatError(null);
  };

  useEffect(() => {
    if (isAuthenticated) {
      loadBoard();
    }
  }, [isAuthenticated, loadBoard]);

  // Saves a change; on failure shows the error and reloads the server's version of the board.
  const save = async (request: () => Promise<unknown>, errorMessage: string) => {
    setBoardError(null);
    try {
      await request();
    } catch (err) {
      if (process.env.NODE_ENV === "development") console.error(err);
      setBoardError(errorMessage);
    }
    // Always reload: it gives new cards their server ids and undoes a failed change.
    await refreshBoard();
  };

  const handleRenameColumn = (columnId: string, title: string) =>
    save(
      () => updateColumn(Number(fromColumnId(columnId)), { title }, username),
      "Unable to save column changes."
    );

  const handleAddCard = (columnId: string, title: string, details: string) =>
    save(
      () =>
        createCard(
          {
            column_id: Number(fromColumnId(columnId)),
            title,
            details: details || "No details yet.",
          },
          username
        ),
      "Unable to add the card."
    );

  const handleEditCard = (cardId: string, title: string, details: string) =>
    save(
      () => updateCard(Number(fromCardId(cardId)), { title, details }, username),
      "Unable to save the card."
    );

  const handleDeleteCard = (_columnId: string, cardId: string) =>
    save(() => deleteCard(Number(fromCardId(cardId)), username), "Unable to remove the card.");

  const handleMoveCard = (
    activeId: string,
    _overId: string,
    nextColumns: BoardData["columns"]
  ) => {
    const location = findCardLocation(nextColumns, activeId);
    if (!location) {
      return;
    }
    return save(
      () =>
        updateCard(
          Number(fromCardId(activeId)),
          { column_id: Number(fromColumnId(location.columnId)), position: location.index },
          username
        ),
      "Unable to move the card."
    );
  };

  const welcomeCopy =
    "Sign in to continue to your Kanban board. Use the demo credentials to explore the MVP.";

  const handleSendChat = async (message: string) => {
    setChatError(null);
    setIsChatSending(true);
    const userMessage: ChatMessage = { role: "user", content: message };
    const history = [...chatMessages];
    setChatMessages((prev) => [...prev, userMessage]);

    try {
      const response = await sendChat(
        {
          message,
          history,
          apply_updates: true,
        },
        username
      );
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: response.response,
      };
      setChatMessages((prev) => [...prev, assistantMessage]);
      if (response.board) {
        setBoard(toBoardData(response.board));
      }
    } catch (err) {
      if (process.env.NODE_ENV === "development") console.error(err);
      // The error line explains it; a fake assistant message would be sent back to the model as history.
      setChatError("The assistant could not answer. Please try again.");
    } finally {
      setIsChatSending(false);
    }
  };

  if (!isAuthenticated) {
    return (
      <div className="relative min-h-screen overflow-hidden">
        <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
        <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />

        <main className="relative mx-auto flex min-h-screen max-w-xl items-center px-6 py-16">
          <section className="w-full rounded-[32px] border border-[var(--stroke)] bg-white/90 p-8 shadow-[var(--shadow)] backdrop-blur">
            <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--gray-text)]">
              Project Management MVP
            </p>
            <h1 className="mt-3 font-display text-3xl font-semibold text-[var(--navy-dark)]">
              Welcome back
            </h1>
            <p className="mt-3 text-sm leading-6 text-[var(--gray-text)]">
              {welcomeCopy}
            </p>

            <form onSubmit={handleLogin} className="mt-6 space-y-4">
              <div>
                <label
                  htmlFor="username"
                  className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]"
                >
                  Username
                </label>
                <input
                  id="username"
                  name="username"
                  placeholder="user"
                  aria-label="Username"
                  className="mt-2 w-full rounded-xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
                  required
                />
              </div>
              <div>
                <label
                  htmlFor="password"
                  className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]"
                >
                  Password
                </label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  placeholder="password"
                  aria-label="Password"
                  className="mt-2 w-full rounded-xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
                  required
                />
              </div>
              {error ? (
                <p className="text-sm font-semibold text-[var(--secondary-purple)]">
                  {error}
                </p>
              ) : null}
              <button
                type="submit"
                className="w-full rounded-full bg-[var(--secondary-purple)] px-4 py-3 text-xs font-semibold uppercase tracking-[0.25em] text-white transition hover:brightness-110"
              >
                Sign in
              </button>
              <p className="text-xs text-[var(--gray-text)]">
                Demo credentials: user / password
              </p>
            </form>
          </section>
        </main>
      </div>
    );
  }

  if (!board) {
    return (
      <div className="relative min-h-screen overflow-hidden">
        <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
        <main className="relative mx-auto flex min-h-screen max-w-xl items-center px-6 py-16">
          <section className="w-full rounded-[32px] border border-[var(--stroke)] bg-white/90 p-8 text-center shadow-[var(--shadow)] backdrop-blur">
            {boardError ? (
              <>
                <h1 className="font-display text-2xl font-semibold text-[var(--navy-dark)]">
                  Something went wrong
                </h1>
                <p className="mt-3 text-sm font-semibold text-[var(--secondary-purple)]">
                  {boardError}
                </p>
                <div className="mt-6 flex justify-center gap-3">
                  <button
                    type="button"
                    onClick={loadBoard}
                    className="rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-white transition hover:brightness-110"
                  >
                    Try again
                  </button>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)]"
                  >
                    Log out
                  </button>
                </div>
              </>
            ) : (
              <>
                <h1 className="font-display text-2xl font-semibold text-[var(--navy-dark)]">
                  Loading your board
                </h1>
                <p className="mt-3 text-sm text-[var(--gray-text)]">
                  Fetching the latest updates from the server.
                </p>
              </>
            )}
          </section>
        </main>
      </div>
    );
  }

  return (
    <div>
      {boardError ? (
        <div className="mx-auto max-w-[1500px] px-6 pt-6">
          <div className="rounded-2xl border border-[var(--stroke)] bg-white/90 px-4 py-3 text-sm text-[var(--secondary-purple)] shadow-[var(--shadow)]">
            {boardError}
          </div>
        </div>
      ) : null}
      <KanbanBoard
        board={board}
        onBoardChange={handleBoardChange}
        onLogout={handleLogout}
        onRenameColumn={handleRenameColumn}
        onAddCard={handleAddCard}
        onDeleteCard={handleDeleteCard}
        onEditCard={handleEditCard}
        onMoveCard={handleMoveCard}
        sidebar={(
          <ChatSidebar
            messages={chatMessages}
            onSend={handleSendChat}
            isSending={isChatSending}
            error={chatError}
          />
        )}
      />
    </div>
  );
}
