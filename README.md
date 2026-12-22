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

## Tests

```sh
docker compose run --build --rm backend-tests   # pytest against a real PostgreSQL
cd frontend && npm ci && npm test               # Vitest with Testing Library, needs Node 24
```

`ruff check .` and `mypy .` (strict) run in `backend`, `npm run lint` and `npm run build` in
`frontend`.

To work on the interface, keep `docker compose up` running and start `npm run dev` in `frontend`.

Built with Claude Code. The commits were put in order before publishing, so that each pull request
can be read on its own. [MIT license](LICENSE).
