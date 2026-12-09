import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { ChatSidebar } from "@/components/ChatSidebar";

const baseMessages = [
  { role: "assistant", content: "Hello there." },
  { role: "user", content: "Create a card." },
] as const;

describe("ChatSidebar", () => {
  it("renders existing messages", () => {
    render(
      <ChatSidebar
        messages={[...baseMessages]}
        onSend={() => undefined}
        isSending={false}
      />
    );

    expect(screen.getByText("Hello there.")).toBeInTheDocument();
    expect(screen.getByText("Create a card.")).toBeInTheDocument();
  });

  it("submits a new message", async () => {
    const handleSend = vi.fn();
    render(
      <ChatSidebar messages={[]} onSend={handleSend} isSending={false} />
    );

    await userEvent.type(screen.getByLabelText("Chat message"), "Add a card");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(handleSend).toHaveBeenCalledWith("Add a card");
  });

  it("sends on Enter, adds a line on Shift+Enter, and ignores empty messages", async () => {
    const handleSend = vi.fn();
    render(<ChatSidebar messages={[]} onSend={handleSend} />);
    const input = screen.getByLabelText("Chat message");

    await userEvent.type(input, "{Enter}");
    await userEvent.type(input, "   {Enter}");
    expect(handleSend).not.toHaveBeenCalled();

    await userEvent.type(input, "line one{Shift>}{Enter}{/Shift}line two");
    expect(handleSend).not.toHaveBeenCalled();
    await userEvent.keyboard("{Enter}");
    expect(handleSend).toHaveBeenCalledExactlyOnceWith("line one\nline two");
    expect(input).toHaveValue("");
  });

  it("shows a thinking indicator and blocks sending while waiting", async () => {
    const handleSend = vi.fn();
    render(<ChatSidebar messages={[]} onSend={handleSend} isSending />);

    expect(screen.getByRole("status")).toHaveTextContent("thinking");
    expect(screen.getByRole("button", { name: /sending/i })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Chat message"), "hello{Enter}");
    expect(handleSend).not.toHaveBeenCalled();
  });

  it("shows an error", () => {
    render(<ChatSidebar messages={[]} onSend={() => undefined} error="It failed." />);
    expect(screen.getByText("It failed.")).toBeInTheDocument();
  });
});
