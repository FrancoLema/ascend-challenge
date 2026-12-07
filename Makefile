.PHONY: up migrate down format test platform external

build:
	docker compose -f infra/docker-compose.yaml up -d --build
	$(MAKE) migrate
	@exists=$$(docker compose -f infra/docker-compose.yaml exec -T enrichment-platform python manage.py shell -v 0 -c "from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(username='admin').exists())") || exit $$?; \
	if [ "$$exists" = "True" ]; then \
		echo "User admin already exists; unchanged."; \
	else \
		docker compose -f infra/docker-compose.yaml exec -T -e DJANGO_SUPERUSER_PASSWORD=admin enrichment-platform python manage.py createsuperuser --noinput --username admin --email ''; \
	fi

up:
	docker compose -f infra/docker-compose.yaml up -d


migrate:
	docker compose -f infra/docker-compose.yaml exec enrichment-platform python manage.py migrate

format:
	cd enrichment-platform && poetry run black ..

test:
	@:

platform:
	cd enrichment-platform && poetry run pytest

external:
	cd enrichment-external && poetry run pytest

down:
	docker compose -f infra/docker-compose.yaml down -v
