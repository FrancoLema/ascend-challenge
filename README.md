# Ascend Flight Data Enrichment

The Enrichment Platform is the Django application that owns flight and enrichment data. Flight itineraries, ordered legs and enrichment records are stored in PostgreSQL and are available read-only in Django Admin. The independent FastAPI application currently provides a health endpoint; the enrichment flow is not implemented yet.

## Prerequisites

- Python 3.14 and Poetry 2.x
- Docker and Docker Compose

## Local setup

From the repository root, create the local configuration and start PostgreSQL:

```bash
cp enrichment-platform/.env.example enrichment-platform/.env
cp enrichment-external/.env.example enrichment-external/.env
make up
```

The database credentials in `.env.example` are for local development only. Change `DJANGO_SECRET_KEY` and credentials for any other environment. PostgreSQL data is stored in the Compose volume `postgres_data`; changing initialization credentials in `.env` after the volume is initialized does not update the existing database user or password.

`make up` applies Django's migrations and creates the local development superuser `admin` with password `admin` if it does not already exist. An existing `admin` account is left unchanged. These credentials are only for local development.

To apply migrations separately:

```bash
docker compose -f infra/docker-compose.yaml exec enrichment-platform python manage.py migrate
```

The Django admin is available at `http://127.0.0.1:8000/admin/`. The project reads `.env` from the application directory when running locally; environment variables already set in the process take precedence. Compose passes those settings to the containers and configures the database host as `postgres`.

The FastAPI health endpoint is at `http://127.0.0.1:8001/health`, and its interactive documentation is at `http://127.0.0.1:8001/docs`.

The internal Django API is under `/api/v1/internal/enrichments/`. Set `INTERNAL_SERVICE_TOKEN` in `enrichment-platform/.env` and send it as a Bearer token; add this setting manually if the file was created before it appeared in `.env.example`. The example token is for local development only. The internal API is intended for trusted services.

## Tests

```bash
cd enrichment-platform
poetry install
poetry run python manage.py check
cd ..
make test
```

Run the FastAPI tests in its own environment:

```bash
cd enrichment-external
poetry install
poetry run pytest
```

Format all Python files in the repository with `make format` after installing the development dependencies.

The current admin redirect test does not require database access. Tests using the Django database will require a running PostgreSQL instance and permission for the configured user to create a test database.

## Known limitations

The asynchronous enrichment service is future work. Enrichments reference the latest flight data, which can change after submission. Layover values are limited to 14 integer digits and 6 decimal places; retail prices are limited to 18 integer digits and 2 decimal places. The public contract currently specifies no such limits.

## Divergence notes

The application is named Enrichment Platform. The FastAPI service is initialized, while its enrichment flow, worker and Redis remain deferred to later stages.

## AI usage notes

The application scaffold and configuration were developed with Codex under a user-approved plan. Review and validation of the resulting code, including any changes made after generation, must be completed and documented before final submission.
