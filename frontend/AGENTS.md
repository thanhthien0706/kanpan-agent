# Frontend overview

## Stack
- Next.js 16 App Router, static export (`output: "export"`, `trailingSlash: true`)
- React 19, TypeScript
- Tailwind CSS v4 (via @tailwindcss/postcss)
- Drag-and-drop via @dnd-kit
- Vitest + Testing Library for unit tests, Playwright for E2E

## Current state
The frontend is already written for a backend API: login, API-driven board and AI chat sidebar. The backend serves the static export at /, but the board and chat APIs are not rebuilt yet, so after sign-in the app stays on the loading screen.

## Files (src/)
- app/layout.tsx: app shell and fonts (next/font/google, needs network at build time)
- app/page.tsx: login screen (signed-in flag in localStorage), loading screen, and owner of board and chat state; calls the API
- app/globals.css: CSS variables for the color scheme
- components/KanbanBoard.tsx: board layout, drag-and-drop, rename/add/delete callbacks, optional sidebar. Board state is passed in as props
- components/KanbanColumn.tsx: droppable column with editable title
- components/KanbanCard.tsx: sortable card with a Remove button
- components/KanbanCardPreview.tsx: drag overlay preview
- components/NewCardForm.tsx: add-card form (title required)
- components/ChatSidebar.tsx: message list and input; Enter sends, Shift+Enter adds a line
- lib/api.ts: API client (30s timeout)
- lib/kanban.ts: types, id prefix helpers, moveCard, findCardLocation, demo data (used by tests only)

## API contract expected by lib/api.ts
Every request sends `X-User: <username>`. `NEXT_PUBLIC_API_BASE` overrides the same-origin base URL.

| Method and path | Body | Response |
| --- | --- | --- |
| GET /api/board | | `{board: {id, title}, columns: [{id, title, position, cardIds}], cards: {[id]: {id, title, details}}}` |
| PATCH /api/columns/{id} | `{title?, position?}` | any JSON, or 204 |
| POST /api/cards | `{column_id, title, details, position?}` | `{id}` |
| PATCH /api/cards/{id} | `{title?, details?, column_id?, position?}` | any JSON, or 204 |
| DELETE /api/cards/{id} | | 204 or any JSON |
| POST /api/chat | `{message, history: [{role, content}], apply_updates}` | `{response, actions: [{type, ...}], board?, model?}` |

Ids in responses are strings. The client adds `col-` and `card-` prefixes and strips them before calls. Action types: create_card, update_card, move_card, delete_card. `board` has the GET /api/board shape.

## Known gaps
- No UI for editing a card (required by the root AGENTS.md)
- Column rename sends one PATCH per keystroke
- Every board refresh replaces the board with the loading screen
- If the first board load fails, the loading screen stays forever with no error or logout
- onMoveCard is called inside a state updater, so it can fire twice in development

## Tests
- Unit: app/page.test.tsx, components/{KanbanBoard,ChatSidebar,KanbanCardPreview}.test.tsx, lib/kanban.test.ts (15 tests, passing)
- E2E: tests/auth.spec.ts (passing; mocks /api/board) and tests/kanban.spec.ts (needs the board API). Both run against http://127.0.0.1:8000 and starts it with the scripts/ start script

## Scripts
dev, build, start, lint, test, test:unit, test:unit:watch, test:e2e, test:all
