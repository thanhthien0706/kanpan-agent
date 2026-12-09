import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { vi } from "vitest";
import { KanbanBoard } from "@/components/KanbanBoard";
import { initialData, type BoardData } from "@/lib/kanban";

const getFirstColumn = () => screen.getAllByTestId(/column-/i)[0];

describe("KanbanBoard", () => {
  const renderBoard = () => {
    const Wrapper = () => {
      const [board, setBoard] = useState<BoardData>(() => initialData);
      return <KanbanBoard board={board} onBoardChange={setBoard} />;
    };

    render(<Wrapper />);
  };

  it("renders five columns", () => {
    renderBoard();
    expect(screen.getAllByTestId(/column-/i)).toHaveLength(5);
  });

  it("renames a column", async () => {
    renderBoard();
    const column = getFirstColumn();
    const input = within(column).getByLabelText("Column title");
    await userEvent.clear(input);
    await userEvent.type(input, "New Name{Enter}");
    expect(within(getFirstColumn()).getByLabelText("Column title")).toHaveValue("New Name");
  });

  it("calls onRenameColumn once on blur, and ignores an empty title", async () => {
    const onRename = vi.fn();
    const Wrapper = () => {
      const [board, setBoard] = useState<BoardData>(() => initialData);
      return <KanbanBoard board={board} onBoardChange={setBoard} onRenameColumn={onRename} />;
    };
    render(<Wrapper />);
    const input = within(getFirstColumn()).getByLabelText("Column title");

    await userEvent.clear(input);
    await userEvent.type(input, "Ideas");
    expect(onRename).not.toHaveBeenCalled();
    await userEvent.tab();
    expect(onRename).toHaveBeenCalledExactlyOnceWith("col-backlog", "Ideas");

    const renamed = within(getFirstColumn()).getByLabelText("Column title");
    await userEvent.clear(renamed);
    await userEvent.tab();
    expect(onRename).toHaveBeenCalledTimes(1);
    expect(within(getFirstColumn()).getByLabelText("Column title")).toHaveValue("Ideas");
  });

  it("edits a card's title and details", async () => {
    const onEdit = vi.fn();
    const Wrapper = () => {
      const [board, setBoard] = useState<BoardData>(() => initialData);
      return <KanbanBoard board={board} onBoardChange={setBoard} onEditCard={onEdit} />;
    };
    render(<Wrapper />);
    const column = getFirstColumn();

    await userEvent.click(within(column).getByRole("button", { name: "Edit Align roadmap themes" }));
    const title = within(column).getByLabelText("Card title");
    await userEvent.clear(title);
    await userEvent.type(title, "Roadmap");
    const details = within(column).getByLabelText("Card details");
    await userEvent.clear(details);
    await userEvent.type(details, "Q3 only");
    await userEvent.click(within(column).getByRole("button", { name: "Save" }));

    expect(within(column).getByText("Roadmap")).toBeInTheDocument();
    expect(within(column).getByText("Q3 only")).toBeInTheDocument();
    expect(onEdit).toHaveBeenCalledExactlyOnceWith("card-1", "Roadmap", "Q3 only");
  });

  it("cancelling an edit changes nothing", async () => {
    const onEdit = vi.fn();
    const Wrapper = () => {
      const [board, setBoard] = useState<BoardData>(() => initialData);
      return <KanbanBoard board={board} onBoardChange={setBoard} onEditCard={onEdit} />;
    };
    render(<Wrapper />);
    const column = getFirstColumn();

    await userEvent.click(within(column).getByRole("button", { name: "Edit Align roadmap themes" }));
    await userEvent.type(within(column).getByLabelText("Card title"), " extra");
    await userEvent.click(within(column).getByRole("button", { name: "Cancel" }));

    expect(within(column).getByText("Align roadmap themes")).toBeInTheDocument();
    expect(onEdit).not.toHaveBeenCalled();
  });

  it("adds and removes a card", async () => {
    renderBoard();
    const column = getFirstColumn();
    const addButton = within(column).getByRole("button", {
      name: /add a card/i,
    });
    await userEvent.click(addButton);

    const titleInput = within(column).getByPlaceholderText(/card title/i);
    await userEvent.type(titleInput, "New card");
    const detailsInput = within(column).getByPlaceholderText(/details/i);
    await userEvent.type(detailsInput, "Notes");

    await userEvent.click(within(column).getByRole("button", { name: /add card/i }));

    expect(within(column).getByText("New card")).toBeInTheDocument();

    const deleteButton = within(column).getByRole("button", {
      name: /delete new card/i,
    });
    await userEvent.click(deleteButton);

    expect(within(column).queryByText("New card")).not.toBeInTheDocument();
  });
});
