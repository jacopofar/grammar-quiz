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
RUN pip install --no-cache-dir --upgrade pip

# copy only the backend, which includes the already built stuff, no node_modules
COPY --from=build-image /backend /backend
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# copy the util scripts
COPY scripts /scripts

CMD ["uvicorn", "--host", "0.0.0.0", "backend.app:app"]
