FROM node:26-trixie-slim AS build-image

RUN apt-get update \
    && apt-get install -y --no-install-recommends make ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN npm install -g yarn@1.22.22

COPY frontend /frontend
COPY backend /backend
COPY Makefile /Makefile

RUN make build-static-frontend

FROM python:3.15-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# copy only the backend, which includes the already built stuff, no node_modules
COPY --from=build-image /backend /backend

# copy the util scripts
COPY scripts /scripts

ENV PATH="/.venv/bin:$PATH"
CMD ["uvicorn", "--host", "0.0.0.0", "backend.app:app"]
