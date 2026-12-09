# Database model

Approved. The definition is in [kanban-schema.json](kanban-schema.json).

## Tables

```
users 1--1 boards 1--* columns 1--* cards
```

| Table | Fields |
| --- | --- |
| users | id, username |
| boards | id, user_id, title |
| columns | id, board_id, title, position |
| cards | id, column_id, title, details, position |

## Rationale

- Multiple users are supported. `boards.user_id` is unique, giving one board per user; dropping that constraint later allows more.
- No password column: the MVP checks the login in the frontend only.
- Ownership is stored once and reached by joins (card, column, board, user).
- `position` is a 0-based integer, kept contiguous by the API. Moving a card renumbers the affected columns in one transaction.
- Card positions have no unique constraint, because SQLite checks it row by row and renumbering would fail midway. Columns never move, so theirs is unique.
- Card ids use AUTOINCREMENT so a deleted id is never reused. The AI and open pages may still refer to old ids.
- Deletes cascade. SQLite needs `PRAGMA foreign_keys = ON` on every connection.
- Input rules such as non-empty titles are validated by the API.
- No timestamps: nothing in the MVP reads them.

## New users

The first request from an unknown username creates the user, a board named "My Board" and five empty columns: Backlog, Discovery, In Progress, Review, Done.

## Location and migration

- File: `backend/data/pm.db` (in the container, `/app/backend/data/pm.db` on a Docker volume).
- On startup the backend creates the file and tables if missing, and sets `PRAGMA user_version = 1`.
- Later schema changes: a numbered step per version, applied at startup when `user_version` is lower. No migration tool.
