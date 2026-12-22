# Approval inbox

Requests arrive through a webhook. A suggestion service prepares the category, the responsible team
and a draft reply. A person edits the draft and approves or rejects it. Every step is recorded, and
an approved request can be downloaded as a Word file. The interface is German, the code is English.

![An open request: the inquiry on the left, the draft reply on the right](docs/screenshot.png)

## Run it

```sh
docker compose up --build
```

Open http://localhost:8080 and sign in with any name and the access code `fahrrad-demo` or
`buch-demo`. Each code belongs to a different tenant. To see both side by side, use a private window
for the second one. To send a request of your own:

```sh
curl http://localhost:8080/api/webhook/requests \
  -H "Authorization: Bearer fahrrad-webhook-demo" -H "Content-Type: application/json" \
  -d '{"external_id": "1", "sender_name": "Max Muster", "sender_email": "max@example.com",
       "subject": "Frage zur Rechnung", "body": "Bitte prüfen Sie die Rechnung."}'
```

## How it is built

FastAPI, SQLAlchemy 2 (async), Alembic and PostgreSQL 18; React 19, TypeScript and Tailwind 4.

- **Tenants are kept apart by PostgreSQL**, with forced row-level security
  (`backend/migrations/versions/0002_tenant_isolation.py`). The app connects as a role that cannot
  bypass it and sets the tenant for each transaction (`backend/app/db.py`).
  `backend/tests/test_isolation.py` checks this in the database and through the API, including the
  negative control: with row-level security switched off, the same query returns the rows of both
  tenants.
- **A decision is a guarded state change** (`backend/app/inbox.py`). It locks the row, checks the
  allowed step and the version the reviewer has seen, and writes the audit event in the same
  transaction. A test holds the row until two approvals wait for it: one goes through, one gets 409.
- **Suggestions come from one interface with two implementations** (`backend/app/suggestions.py`):
  fixed rules by default, and a language model over HTTP (Anthropic Messages API) if
  `INBOX_LLM_API_KEY` is set. The model has a deadline, and its answer is validated. If it fails,
  the rules step in, and the audit trail says why. It never decides anything.
- **The interface** (`frontend/src`) works with the keyboard and at phone width. It keeps unsaved
  text, and when somebody else changes a request, it says so instead of swapping the text on the
  screen.

## Tests

```sh
docker compose run --build --rm backend-tests   # pytest against a real PostgreSQL
cd frontend && npm ci && npm test               # Vitest with Testing Library, needs Node 24
```

`ruff check .` and `mypy .` (strict) run in `backend`, `npm run lint` and `npm run build` in
`frontend`. The model is always stubbed, so no test needs a key or a network.

To work on the interface, keep `docker compose up` running and start `npm run dev` in `frontend`.

## Deliberate limits

- Sign-in is a demo: one shared access code per tenant and a name the reviewer types in. Real use
  needs user accounts or an identity provider, and rate limits in front of the API. Signing out only
  clears the cookie, so a copied one stays valid for up to eight hours.
- Suggestions run in the API process after the webhook has answered. If the process stops in
  between, the request stays open without a draft, and a person fills it in. There is no queue.
- The language model is only tested against a stub. With a key, the name, subject and text of every
  new request go to the provider.
- The app role can read the `tenants` table (names and key hashes), because it has to find the
  tenant before one is set. It also sets the tenant itself, so the policies catch a forgotten
  filter, not SQL injected into the app.
- Lists show the newest 200 requests, without paging or search.
- If an approval fails after you have opened the next request, no message appears there. The request
  stays in the list of open ones.
- Nothing is ever deleted. Real use needs a retention period for names, addresses and inquiries.
- Approving sends nothing. The Word file is where this app ends.

Made by Ilia Isakov, [Fudaut](https://www.fudaut.com). Built with Claude Code. The commits were put
in order before publishing, so that each pull request can be read on its own. [MIT license](LICENSE).
