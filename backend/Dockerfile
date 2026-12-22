FROM python:3.13-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

FROM base AS test
RUN uv sync --locked
COPY . .
CMD ["pytest"]

FROM base AS app
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations
USER nobody
EXPOSE 8000
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0"]
