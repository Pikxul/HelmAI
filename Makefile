.PHONY: install dev lint format typecheck test test-cov clean docker-up docker-down

# ─── Development ───────────────────────────────────────────────────
install:
	pip install -e .

dev:
	pip install -e ".[dev]"

# ─── Quality ───────────────────────────────────────────────────────
lint:
	ruff check .
	black --check .

format:
	ruff check --fix .
	black .

typecheck:
	mypy shared/ services/

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=shared --cov=services --cov-report=html

test-debug:
	pytest -s -vv --log-cli-level=DEBUG tests/

test-service:
	pytest -s -vv tests/test_$(SERVICE).py

# ─── Services ──────────────────────────────────────────────────────
gateway:
	cd services/gateway && uvicorn app.main:app --reload --port 8000

registry:
	cd services/ai-registry && uvicorn app.main:app --reload --port 8001

policy:
	cd services/policy-service && uvicorn app.main:app --reload --port 8002

enforcement:
	cd services/enforcement-engine && uvicorn app.main:app --reload --port 8003

risk:
	cd services/risk-engine && uvicorn app.main:app --reload --port 8004

incidents:
	cd services/incident-service && uvicorn app.main:app --reload --port 8005

alerts:
	cd services/alert-orchestration && uvicorn app.main:app --reload --port 8006

dashboard:
	cd dashboard && npm run dev

# ─── Docker ────────────────────────────────────────────────────────
docker-up:
	docker-compose up --build -d

docker-down:
	docker-compose down -v

# ─── Cleanup ───────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .mypy_cache -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf htmlcov/ .coverage
