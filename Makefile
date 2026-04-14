.PHONY: install setup run migrate seed test coverage lint format check docker-build docker-up docker-down docker-seed load-test clean superuser schema

# ── Setup ────────────────────────────────────────────────────────────────────
install:
	pip install -r requirements.txt

setup: install
	cp -n .env.example .env || true
	python manage.py migrate
	@echo ""
	@echo "Setup complete. Run 'make seed' then 'make run'."

# ── Local Development ─────────────────────────────────────────────────────────
run:
	python manage.py runserver 0.0.0.0:8000

migrate:
	python manage.py makemigrations
	python manage.py migrate

seed:
	python manage.py seed_demo_data

superuser:
	python manage.py createsuperuser

# ── Testing ───────────────────────────────────────────────────────────────────
test:
	pytest tests/ -v

coverage:
	coverage run -m pytest tests/
	coverage report -m
	coverage html
	@echo "HTML report: htmlcov/index.html"

# ── Load Testing ──────────────────────────────────────────────────────────────
load-test:
	@echo "Starting load test (50 users, 10/s ramp, 60s duration)..."
	locust -f tests/load/locustfile.py \
	       --host=http://localhost:8000 \
	       --headless -u 50 -r 10 --run-time 60s

load-test-ui:
	@echo "Open http://localhost:8089 to configure and run the load test."
	locust -f tests/load/locustfile.py --host=http://localhost:8000

# ── Code Quality ─────────────────────────────────────────────────────────────
lint:
	flake8 apps/ scalable_service/ --max-line-length=110 --exclude=migrations

format:
	black apps/ scalable_service/ tests/ --line-length=110
	isort apps/ scalable_service/ tests/ --profile=black

check: lint
	black apps/ scalable_service/ tests/ --check --line-length=110
	isort apps/ scalable_service/ tests/ --check-only --profile=black

# ── Docker ────────────────────────────────────────────────────────────────────
docker-build:
	docker compose build

docker-up:
	docker compose up --build

docker-down:
	docker compose down

docker-seed:
	docker compose exec web python manage.py seed_demo_data

docker-shell:
	docker compose exec web python manage.py shell

# ── Docs ──────────────────────────────────────────────────────────────────────
schema:
	python manage.py spectacular --color --file docs/openapi_schema.yml
	@echo "Schema exported → docs/openapi_schema.yml"

# ── Cleanup ───────────────────────────────────────────────────────────────────
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	rm -rf htmlcov/ .coverage .pytest_cache/ staticfiles/
