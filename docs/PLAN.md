# Project plan (detailed)

This plan is the single source of truth for the MVP. Each part includes a checklist, tests, and success criteria.

Testing policy: aim for 80% unit test coverage only where it is sensible. Write tests that are valuable; never add tests just to reach a number. Falling short of 80% is fine. Prioritize integration tests and meaningful unit tests.

## Rebuild context

The backend, scripts and schema docs were deleted on purpose and are rebuilt from scratch. The existing frontend is kept and changed only where needed (see frontend/AGENTS.md for its API contract).

Decisions
- Backend is designed fresh; do not copy the old code from git history.
- One part at a time. Stop for user review after each part.
- Columns are fixed: rename only, no create or delete.
- Login is checked in the frontend only. The API identifies the user by the X-User header and is not secured; local use only.
- The user provides OPENROUTER_API_KEY in .env before Part 8.
- Database (Part 5, see docs/DB_MODEL.md): SQLite with users, boards, columns, cards. One board per user. No password is stored. Positions are 0-based and contiguous. Card ids are AUTOINCREMENT so deleted ids are never reused (the AI must not hit a new card through an old id). No timestamps.
- New users get an empty board with five columns (Backlog, Discovery, In Progress, Review, Done), created on first request. No sample cards.
- The schema file docs/kanban-schema.json is the single source: the backend builds the database from it (copied into the image at /app/docs), and the schema test reads it. Versioned with PRAGMA user_version.
- The database file is backend/data/pm.db (PM_DB_PATH overrides it). In Docker it lives on the named volume pm-data. Stopping the container keeps the data; `docker volume rm pm-data` wipes it.
- API conventions (Part 6): the X-User header is required (400 without). Ids in responses are strings. Another user's ids return 404, invalid input 422. PATCH and DELETE return 204, POST /api/cards returns 201 `{id}`. A card moved to another column without a position goes last. Positions past the end are clamped. Column PATCH accepts only a title.
- AI client (Part 8): backend/app/ai.py calls OpenRouter chat completions with httpx2 (a runtime dependency), model and URL hardcoded, 60s timeout. A missing key returns 500, an OpenRouter failure returns 502. POST /api/chat needs X-User and validates the body (message 1-4000 characters, history roles user or assistant). The live test skips itself when the running server reports no key.
- AI actions (Part 9): the model gets two system messages (instructions, and the current board as JSON with numeric ids), then the history and the message. It answers with strict structured output `{response, actions[]}`; each action has type, card_id, column_id, title, details, position, with unused fields null. The reply is validated with Pydantic (required fields per type). Actions run in order through the same functions as the card endpoints (create_card_row, update_card_row, delete_card_row), in one transaction: if any action is invalid or names an unknown id (or another user's), nothing is applied and the request returns 502. A card created in a reply has no id yet, so later actions in that reply cannot refer to it. With apply_updates false the actions are returned but not applied. The response includes `board` whenever updates are applied.
- Chat prompt order (Part 10): the current board is sent as a system message right before the new user message, after the history. Placed before the history, the model trusted older turns over the board and invented duplicate cards in summaries. The prompt tells it to refer to cards by title and never show ids.
- Chat UI (Part 10): a failed chat call shows an error line under the messages and adds no fake assistant message, so only real turns are sent back as history. The sidebar shows a "thinking" indicator while waiting and scrolls to the newest message.
- Every save in the frontend (Part 7) is followed by a reload of the board, so the screen always shows the server's version, and a failed save shows an error and restores the server's version.
- E2E tests share the persistent database, so kanban.spec.ts empties the board and restores column titles through the API before each test.

## Part 1: Plan

Checklist
- [x] Review root AGENTS.md and existing documentation.
- [x] Enrich this plan with detailed steps, tests, and success criteria.
- [x] Update frontend/AGENTS.md to document the existing frontend code.
- [x] Get user approval before starting Part 2.

Tests
- None for this step. Baseline: frontend unit tests and lint pass.

Success criteria
- Plan is detailed, actionable, and approved by the user.
- frontend/AGENTS.md accurately reflects current frontend architecture.

## Part 2: Scaffolding (Docker + FastAPI + scripts)

Checklist
- [x] Create backend/app/ FastAPI app with GET /health and GET /api/hello.
- [x] Serve a minimal static HTML response at /.
- [x] Declare Python dependencies and install them with uv in the container.
- [x] Review the existing Dockerfile and adjust it to the new backend.
- [x] Add start and stop scripts for Mac, PC and Linux in scripts/. Start builds the image, runs it detached with .env if present, and waits for /health.
- [x] Write backend/AGENTS.md and update scripts/AGENTS.md and README.

Tests
- [x] Backend unit tests for /health and /api/hello.
- [x] Integration test against the running container (PM_BASE_URL).

Success criteria
- One command starts the container, serving HTML at / and JSON at the API.
- Mac scripts verified; PC and Linux scripts reported as unverified if not run.

Result: 2 unit and 2 integration tests pass, backend coverage 100%. Mac and Linux wrapper scripts run on macOS; not tested on a Linux host. Windows scripts not run.

## Part 3: Add in Frontend (static build served by backend)

Checklist
- [x] Serve the static export (frontend/out) at / from FastAPI.
- [x] Build the frontend in the Docker image.

Tests
- [x] Frontend unit tests pass.
- [x] Integration test that / serves the exported frontend and its assets load.

Success criteria
- The login screen renders at / in the container. The board needs the API (Part 6).

Result: 12 frontend unit, 2 backend unit and 3 integration tests pass. Login screen checked in headless Chrome.

## Part 4: Fake user sign-in experience

Checklist
- [x] Verify the existing login and logout (user/password).
- [x] Keep the user signed in across page reloads until logout.

Tests
- [x] Unit tests for wrong credentials, login, logout and reload.
- [x] E2E test for login and logout.
- [x] Check that Playwright's webServer works with the detached start script.

Success criteria
- Unauthenticated users see only the login screen; logout returns to it.

Result: 15 frontend unit tests and 1 login E2E test pass. The E2E test mocks the board API until Part 6. Playwright starts the container with the Mac script; the Windows command is unverified.

## Part 5: Database modeling

Checklist
- [x] Propose a SQLite schema for users, boards, columns, cards and ordering.
- [x] Save the proposal as docs/kanban-schema.json.
- [x] Document rationale and migration approach in docs/DB_MODEL.md.
- [x] Get user sign-off before implementation.

Tests
- [x] Unit test validating the schema JSON structure.

Success criteria
- Schema is normalized, supports multiple users, and is approved.

Result: approved; new boards start empty with five columns.

## Part 6: Backend API (persistent Kanban)

Checklist
- [x] Create the database if missing; seed one board with five columns for a new user.
- [x] Implement GET /api/board, PATCH /api/columns/{id}, and POST, PATCH, DELETE for cards, matching the contract in frontend/AGENTS.md.
- [x] Keep card positions contiguous on create, move and delete.
- [x] Scope every operation to the X-User user; return 404 for another user's ids.
- [x] Validate requests with Pydantic.
- [x] Persist the database across container restarts (Docker volume).

Tests
- [x] Unit tests per endpoint, including ordering, validation and user scoping.
- [x] Integration tests for card flows and column rename.

Success criteria
- Data survives a container restart and all tests pass.

Result: 36 backend tests pass (unit, plus integration against the container). Data survived a container restart. Card ids are strings in responses; PATCH and DELETE return 204.

## Part 7: Frontend + Backend integration

Checklist
- [x] Verify the existing API calls against the new backend.
- [x] Add card editing (title and details).
- [x] Save column rename on blur or Enter, not per keystroke.
- [x] Refresh the board without showing the loading screen.
- [x] Call the move API outside the state updater.
- [x] Show an error and reload the board when a save fails.
- [x] Show an error and a logout control when the first board load fails.

Tests
- [x] Unit tests for the changes above.
- [x] E2E tests for add, edit, move, delete and rename, including persistence after reload. Each run starts from a known database.

Success criteria
- All board changes persist across reloads and E2E tests pass repeatedly.

Result: 23 unit and 7 E2E tests pass, the E2E suite twice in a row against the same database. The AI chat still has no backend (Part 8).

## Part 8: AI connectivity (OpenRouter)

Checklist
- [x] Add a backend client for OpenRouter with model openai/gpt-oss-120b and a hardcoded base URL.
- [x] Read OPENROUTER_API_KEY from the environment (.env passed to the container).
- [x] Add POST /api/chat to verify connectivity.

Tests
- [x] Unit test returning 500 when the key is missing.
- [x] Live integration test asking "2+2" (skipped if no key).

Success criteria
- A live response is received from OpenRouter.

Result: 41 backend unit tests pass with a mocked OpenRouter, and the live test passes against the container with the key from .env (the reply to 2+2 contained 4).

## Part 9: AI structured outputs for Kanban updates

Checklist
- [x] Define a structured output schema: response text and a list of actions (create_card, update_card, move_card, delete_card).
- [x] Send the current board JSON, history and message to the model.
- [x] Apply actions through the same logic as the card endpoints and return the updated board.
- [x] Reject actions that reference unknown ids.

Tests
- [x] Unit tests for schema validation and each action (mocked model).
- [x] One live integration test that creates a card (skipped if no key).

Success criteria
- Model actions update the persisted board without errors.

Result: 59 backend unit tests pass with a mocked model. Against the container with the real model all 66 pass, including the live "creates a card" test (run 4 times, no failures). One earlier run failed because the container disappeared mid-run; the cause was not found, and a restart and rerun passed.

## Part 10: AI chat sidebar UI (awaiting review)

Checklist
- [x] Verify the existing sidebar against the real /api/chat.
- [x] Fix any layout or color scheme issues.
- [x] Refresh the board when the AI changes it.

Tests
- [x] Unit tests for the chat UI.
- [x] E2E test for a chat-driven board update (mocked response).

Success criteria
- Chat is clear and stable, and AI changes appear immediately.

Result: 28 frontend unit, 8 E2E and 66 backend tests pass (the E2E suite twice in a row). Checked in a real browser against the real model: it created and moved cards and the board updated at once. Chat history is kept in page state only, so it is cleared on reload and logout.

## Testing notes
- Start with scripts/start-mac.sh (or equivalent); it runs detached and waits for /health.
- Backend integration tests: PM_BASE_URL=http://127.0.0.1:8000
- Frontend: npm run test:all from frontend/ (unit + Playwright against port 8000).
- Stop with scripts/stop-mac.sh (or equivalent).
