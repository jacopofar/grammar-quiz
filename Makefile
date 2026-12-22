.PHONY: local-install
# also re-install if something already there
local-install:
	rm -rf frontend/node_modules
	cd frontend && \
		yarn install
	uv sync


.PHONY: build-static-frontend
build-static-frontend:
	cd frontend && \
		yarn install && yarn build
	rm -rf backend/static
	mv frontend/build/ backend/static/

.PHONY: global-backend-install
global-backend-install:
	uv sync --frozen --no-dev

.PHONY: local-run-backend
local-run-backend:
	uv run uvicorn backend.app:app --reload


.PHONY: local-run-frontend
local-run-frontend:
	cd frontend && \
		yarn start


.PHONY: test-frontend
test-frontend:
	cd frontend && \
		CI=true yarn test


.PHONY: test-backend
test-backend:
	uv run python -m pytest tests


.PHONY: test-all
test-all: test-backend test-frontend

.PHONY: build-docker-image
build-docker-image:
	docker build -t grammarquiz:$(shell git describe --always) -t grammarquiz:latest .
