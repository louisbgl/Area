# Build: install locked dependencies and the app into /app/.venv
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY alembic.ini ./

# Dependencies first, so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable


# Run: plain Python image, no uv, no build tools
FROM python:3.14-slim

RUN useradd --system --uid 10001 --no-create-home app

WORKDIR /app
COPY --from=build --chown=app:app /app/.venv /app/.venv
COPY alembic.ini ./

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

# Migrate first; exec so uvicorn is PID 1 and gets SIGTERM
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn area_server.main:app --host 0.0.0.0 --port 8000"]
