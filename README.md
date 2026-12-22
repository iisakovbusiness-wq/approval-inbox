# Approval inbox

An inbox for requests in which a machine prepares the reply and a person decides. The interface is
German, the code is English.

## Run it

```sh
docker compose up --build
```

Open http://localhost:8080.

## How it is built

FastAPI, SQLAlchemy 2 (async), Alembic and PostgreSQL 18; React 19, TypeScript and Tailwind 4.

- **Tenants are kept apart by PostgreSQL**, with forced row-level security
  (`backend/migrations/versions/0002_tenant_isolation.py`). The app connects as a role that cannot
  bypass it and sets the tenant for each transaction (`backend/app/db.py`).
  `backend/tests/test_isolation.py` checks this in the database and through the API, including the
  negative control: with row-level security switched off, the same query returns the rows of both
  tenants.

## Tests

```sh
docker compose run --build --rm backend-tests   # pytest against a real PostgreSQL
cd frontend && npm ci && npm test               # Vitest with Testing Library, needs Node 24
```

`ruff check .` and `mypy .` (strict) run in `backend`, `npm run lint` and `npm run build` in
`frontend`.

To work on the interface, keep `docker compose up` running and start `npm run dev` in `frontend`.

## Deliberate limits

- Sign-in is a demo: one shared access code per tenant and a name the reviewer types in. Real use
  needs user accounts or an identity provider, and rate limits in front of the API.
- The app role can read the `tenants` table (names and key hashes), because it has to find the
  tenant before one is set. It also sets the tenant itself, so the policies catch a forgotten
  filter, not SQL injected into the app.
- Lists show the newest 200 requests, without paging or search.

Built with Claude Code. The commits were put in order before publishing, so that each pull request
can be read on its own. [MIT license](LICENSE).
