.PHONY: dev test test-backend test-frontend lint-tokens verify build

PYTHON ?= python3

dev:
	./scripts/dev.sh

test: test-backend lint-tokens test-frontend

test-backend:
	$(PYTHON) -m pytest -v

test-frontend:
	cd frontend && npm test

lint-tokens:
	cd frontend && npm run lint:tokens

verify:
	$(PYTHON) -m backend.trace.verify

build:
	cd frontend && npm run build
