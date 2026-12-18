.PHONY: up migrate superuser test lint format mobile-check

BACKEND = docker compose run --rm --no-deps backend

up:
	docker compose up --build

migrate:
	docker compose run --rm backend python manage.py migrate

superuser:
	docker compose run --rm backend python manage.py createsuperuser

test:
	docker compose --profile tools run --rm --build backend-test

lint:
	$(BACKEND) black --check .
	$(BACKEND) isort --check-only .
	$(BACKEND) flake8 .
	$(BACKEND) mypy .
	$(BACKEND) python manage.py spectacular --validate --fail-on-warn --file /dev/null

format:
	$(BACKEND) isort .
	$(BACKEND) black .

mobile-check:
	docker compose --profile tools run --rm --build mobile-check
