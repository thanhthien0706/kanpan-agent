# Project plan (detailed)

This plan is the single source of truth for the MVP. Each part includes a checklist, tests, and success criteria.

Testing policy: aim for 80% unit test coverage only where it is sensible. Write tests that are valuable; never add tests just to reach a number. Falling short of 80% is fine. Prioritize integration tests and meaningful unit tests.

## Rebuild context

The backend, scripts and schema docs were deleted on purpose and are rebuilt from scratch. The existing frontend is kept and changed only where needed (see frontend/AGENTS.md for its API contract and known gaps).

Decisions
- Backend is designed fresh; do not copy the old code from git history.
- One part at a time. Stop for user review after each part.
- Columns are fixed: rename only, no create or delete.
- Login is checked in the frontend only. The API identifies the user by the X-User header and is not secured; local use only.
- The user provides OPENROUTER_API_KEY in .env before Part 8.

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

## Part 4: Fake user sign-in experience (awaiting review)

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
- [ ] Propose a SQLite schema for users, boards, columns, cards and ordering.
- [ ] Save the proposal as docs/kanban-schema.json.
- [ ] Document rationale and migration approach in docs/DB_MODEL.md.
- [ ] Get user sign-off before implementation.

Tests
- [ ] Unit test validating the schema JSON structure.

Success criteria
- Schema is normalized, supports multiple users, and is approved.

## Part 6: Backend API (persistent Kanban)

Checklist
- [ ] Create the database if missing; seed one board with five columns for a new user.
- [ ] Implement GET /api/board, PATCH /api/columns/{id}, and POST, PATCH, DELETE for cards, matching the contract in frontend/AGENTS.md.
- [ ] Keep card positions contiguous on create, move and delete.
- [ ] Scope every operation to the X-User user; return 404 for another user's ids.
- [ ] Validate requests with Pydantic.
- [ ] Persist the database across container restarts (Docker volume).

Tests
- [ ] Unit tests per endpoint, including ordering, validation and user scoping.
- [ ] Integration tests for card flows and column rename.

Success criteria
- Data survives a container restart and all tests pass.

## Part 7: Frontend + Backend integration

Checklist
- [ ] Verify the existing API calls against the new backend.
- [ ] Add card editing (title and details).
- [ ] Save column rename on blur or Enter, not per keystroke.
- [ ] Refresh the board without showing the loading screen.
- [ ] Call the move API outside the state updater.
- [ ] Show an error and reload the board when a save fails.
- [ ] Show an error and a logout control when the first board load fails.

Tests
- [ ] Unit tests for the changes above.
- [ ] E2E tests for add, edit, move, delete and rename, including persistence after reload. Each run starts from a known database.

Success criteria
- All board changes persist across reloads and E2E tests pass repeatedly.

## Part 8: AI connectivity (OpenRouter)

Checklist
- [ ] Add a backend client for OpenRouter with model openai/gpt-oss-120b and a hardcoded base URL.
- [ ] Read OPENROUTER_API_KEY from the environment (.env passed to the container).
- [ ] Add POST /api/chat to verify connectivity.

Tests
- [ ] Unit test returning 500 when the key is missing.
- [ ] Live integration test asking "2+2" (skipped if no key).

Success criteria
- A live response is received from OpenRouter.

## Part 9: AI structured outputs for Kanban updates

Checklist
- [ ] Define a structured output schema: response text and a list of actions (create_card, update_card, move_card, delete_card).
- [ ] Send the current board JSON, history and message to the model.
- [ ] Apply actions through the same logic as the card endpoints and return the updated board.
- [ ] Reject actions that reference unknown ids.

Tests
- [ ] Unit tests for schema validation and each action (mocked model).
- [ ] One live integration test that creates a card (skipped if no key).

Success criteria
- Model actions update the persisted board without errors.

## Part 10: AI chat sidebar UI

Checklist
- [ ] Verify the existing sidebar against the real /api/chat.
- [ ] Fix any layout or color scheme issues.
- [ ] Refresh the board when the AI changes it.

Tests
- [ ] Unit tests for the chat UI.
- [ ] E2E test for a chat-driven board update (mocked response).

Success criteria
- Chat is clear and stable, and AI changes appear immediately.

## Testing notes
- Start with scripts/start-mac.sh (or equivalent); it runs detached and waits for /health.
- Backend integration tests: PM_BASE_URL=http://127.0.0.1:8000
- Frontend: npm run test:all from frontend/ (unit + Playwright against port 8000).
- Stop with scripts/stop-mac.sh (or equivalent).
