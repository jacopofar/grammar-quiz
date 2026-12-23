.PHONY: local-install
# also re-install if something already there
local-install:
	rm -rf frontend/node_modules
	cd frontend && \
		npm install
	uv sync
	uv run pre-commit install


.PHONY: install-hooks
install-hooks:
	uv run pre-commit install


.PHONY: initial-setup
initial-setup:
	bash scripts/initial_setup.sh

.PHONY: build-static-frontend
build-static-frontend:
	cd frontend && \
		npm ci && npm run build
	rm -rf backend/static
	mv frontend/build/ backend/static/

.PHONY: global-backend-install
global-backend-install:
	uv sync --frozen --no-dev

.PHONY: local-run-backend
local-run-backend:
	uv run uvicorn backend.app:app --reload --host 0.0.0.0


.PHONY: run-bundled-backend
run-bundled-backend: build-static-frontend
	uv run uvicorn backend.app:app --host 0.0.0.0 --port 8002


.PHONY: local-run-frontend
local-run-frontend:
	cd frontend && \
		npm start


.PHONY: test-frontend
test-frontend:
	cd frontend && \
		CI=true npm test


.PHONY: test-backend
test-backend:
	uv run python -m pytest tests


.PHONY: lint-backend
lint-backend:
	uv run ruff check .
	uv run ruff format --check .
	uv run ty check .


.PHONY: test-all
test-all: test-backend test-frontend

.PHONY: build-docker-image
build-docker-image:
	docker build -t grammarquiz:$(shell git describe --always) -t grammarquiz:latest .
