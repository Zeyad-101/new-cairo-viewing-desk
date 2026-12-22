FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src/ src/
COPY data/ data/
COPY prompts/ prompts/
COPY templates/ templates/
COPY static/ static/
RUN uv sync --frozen --no-dev && useradd --create-home desk
USER desk
CMD ["uv", "run", "--no-sync", "uvicorn", "desk.api:app", "--app-dir", "src", "--host", "0.0.0.0"]
