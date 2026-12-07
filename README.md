# Ascend Flight Data Enrichment

The Enrichment Platform is the Django application that owns flight and enrichment data. Flight itineraries, ordered legs and enrichment records are stored in PostgreSQL and are available read-only in Django Admin. The FastAPI application also provides a synchronous validation endpoint.

## Prerequisites

- Python 3.14 and Poetry 2.x
- Docker and Docker Compose

## Local setup

From the repository root, create the local configuration if the files do not
already exist:

```bash
test -f enrichment-platform/.env || cp enrichment-platform/.env.example enrichment-platform/.env
test -f enrichment-external/.env || cp enrichment-external/.env.example enrichment-external/.env
```

Set `SERPAPI_API_KEY` in `enrichment-external/.env` for a real lookup. Set the
same `INTERNAL_SERVICE_TOKEN` in both `.env` files. `LOG_LEVEL` controls external
application logging. Compose sets `DJANGO_BASE_URL` to the Django container's
address; the example value `http://localhost:8000` is for running outside Compose.
The example token and database credentials are for local development only.
Change `DJANGO_SECRET_KEY` and credentials for any other environment.

Build and start the containers:

```bash
make build
```

`make build` builds the images, starts the services, applies Django migrations,
and creates the local superuser `admin` with password `admin` if it does not
already exist. An existing `admin` account is left unchanged. These credentials
are only for local development.

To start existing containers without rebuilding, or apply migrations separately:

```bash
make up
make migrate
```

Rebuild with `make build` after changing application code or image dependencies.
Recreate the affected containers after changing their `.env` files, for example:

```bash
docker compose -f infra/docker-compose.yaml up -d --force-recreate enrichment-api enrichment-platform
```

Inspect running services and logs:

```bash
docker compose -f infra/docker-compose.yaml ps
docker compose -f infra/docker-compose.yaml logs -f enrichment-api enrichment-platform
```

Stop containers while preserving database data with:

```bash
docker compose -f infra/docker-compose.yaml stop
```

`make down` removes the containers **and PostgreSQL volume**, deleting persisted
data. PostgreSQL credentials are applied when the volume is initialized; changing
them later in `.env` does not update an existing database user or password.

## Check the running application

Check the FastAPI health endpoint:

```bash
curl -i http://127.0.0.1:8001/health
```

It returns `200` and `{"status":"ok"}`. Interactive API documentation is
available at http://127.0.0.1:8001/docs.

For a real enrichment, save the public offer JSON from `specs/04-contracts.md`
to a local file such as `offer.json`, then run:

```bash
curl -i -X POST http://127.0.0.1:8001/api/v1/enrichments \
  -H 'Content-Type: application/json' \
  --data-binary @offer.json
```

The request waits for SerpAPI and the Django update. A successful match returns
`completed`, a price and currency; an itinerary that does not meet the matching
rules returns `no_valid_flight`. The SerpAPI response captured in the spec has
a four-hour connection and is rejected by the current 30–180 minute connection
rule. A live provider response may differ, so that example does not guarantee a
successful match.

Visit http://127.0.0.1:8000/admin/ and inspect the enrichment by the ID returned
by the API. Django stores `completed`, `not_found` for a nonmatching itinerary,
or `failed` for a provider error. Provider errors return HTTP 502; a Django
persistence failure returns 503. The internal Django API under
`/api/v1/internal/enrichments/` is intended for trusted services and requires
the configured Bearer token.

## Tests

Install each application's dependencies in its own environment:

```bash
cd enrichment-platform
poetry install
poetry run python manage.py check
cd ..
cd enrichment-external
poetry install
cd ..
```

Run the suites from the repository root:

```bash
make test platform
make test external
```

The external tests mock external HTTP calls; no SerpAPI key is required. The
platform suite requires a running PostgreSQL instance and permission for its
configured user to create a test database. `make build` starts PostgreSQL via
Compose; the example local settings connect to it on `localhost:5432`.

Format all Python files in the repository with `make format` after installing the development dependencies.

## Known limitations

The asynchronous enrichment service is future work. The synchronous flow has no
retries; a failed or ambiguous Django update can leave the outcome uncertain or
the record in a nonterminal state. The provider's explicit unavailability response
has not been verified and ambiguous responses are treated as provider errors.
Enrichments reference the latest flight data, which can change after submission.
Layover values are limited to 14 integer digits and 6 decimal places; retail
prices are limited to 18 integer digits and 2 decimal places. The public contract
currently specifies no such limits.

## Divergence notes

The application is named Enrichment Platform. The FastAPI enrichment flow is
synchronous; the worker, Redis, asynchronous submission and public status
endpoint remain deferred to later stages. For this flow, nonmatching itineraries
are recorded as `not_found`, a practical decision that differs from the
unavailability criterion currently described in `DESIGN.md`.

## AI usage notes

The application scaffold and configuration were developed with Codex under a user-approved plan. Review and validation of the resulting code, including any changes made after generation, must be completed and documented before final submission.
