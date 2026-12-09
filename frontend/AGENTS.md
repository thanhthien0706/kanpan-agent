# Frontend overview

## Stack
- Next.js 16 App Router, static export (`output: "export"`, `trailingSlash: true`)
- React 19, TypeScript
- Tailwind CSS v4 (via @tailwindcss/postcss)
- Drag-and-drop via @dnd-kit
- Vitest + Testing Library for unit tests, Playwright for E2E

## Current state
The board works against the backend: load, add, edit, move, delete and rename persist. The AI chat sidebar is wired to /api/chat, which the backend provides (Part 9); the sidebar was checked against it in Part 10.

## Files (src/)
- app/layout.tsx: app shell and fonts (next/font/google, needs network at build time)
- app/page.tsx: login screen (signed-in flag in localStorage), loading and first-load error screens, and owner of board and chat state; every save goes through `save()`, which reloads the board afterwards (and shows an error if the save failed)
- app/globals.css: CSS variables for the color scheme
- components/KanbanBoard.tsx: board layout, drag-and-drop, rename/add/edit/delete/move callbacks, optional sidebar. Board state is passed in as props
- components/KanbanColumn.tsx: droppable column; the title is saved on blur or Enter (Escape cancels, empty is ignored)
- components/KanbanCard.tsx: sortable card with Edit (inline title and details form) and Remove buttons
- components/KanbanCardPreview.tsx: drag overlay preview
- components/NewCardForm.tsx: add-card form (title required)
- components/ChatSidebar.tsx: message list, thinking indicator, error line and input; Enter sends, Shift+Enter adds a line
- lib/api.ts: API client (30s timeout)
- lib/kanban.ts: types, id prefix helpers, moveCard, findCardLocation, demo data (used by tests only)

## API contract expected by lib/api.ts
Every request sends `X-User: <username>`. `NEXT_PUBLIC_API_BASE` overrides the same-origin base URL.

| Method and path | Body | Response |
| --- | --- | --- |
| GET /api/board | | `{board: {id, title}, columns: [{id, title, position, cardIds}], cards: {[id]: {id, title, details}}}` |
| PATCH /api/columns/{id} | `{title}` (rename only) | 204 |
| POST /api/cards | `{column_id, title, details, position?}` | `{id}` (201) |
| PATCH /api/cards/{id} | `{title?, details?, column_id?, position?}` | 204 |
| DELETE /api/cards/{id} | | 204 or any JSON |
| POST /api/chat | `{message, history: [{role, content}], apply_updates}` | `{response, actions: [{type, ...}], board?, model?}` |

Ids in responses are strings. The client adds `col-` and `card-` prefixes and strips them before calls. Action types: create_card, update_card, move_card, delete_card. `board` has the GET /api/board shape.

## Tests
- Unit (28, passing): app/page.test.tsx, components/{KanbanBoard,ChatSidebar,KanbanCardPreview}.test.tsx, lib/kanban.test.ts
- E2E (8, passing; the chat test mocks /api/chat): tests/auth.spec.ts and tests/kanban.spec.ts run against http://127.0.0.1:8000 (Playwright starts it with the scripts/ start script, or reuses a running one). The database persists, so kanban.spec.ts empties the board and restores the column titles through the API before each test

## Scripts
dev, build, start, lint, test, test:unit, test:unit:watch, test:e2e, test:all
