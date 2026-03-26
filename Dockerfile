FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /srv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app/ app/
COPY main.py config.yaml ./

ENV PATH="/srv/.venv/bin:$PATH"

EXPOSE 8000

CMD ["python", "main.py"]
