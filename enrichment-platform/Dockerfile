FROM python:3.14-slim

WORKDIR /app

ENV POETRY_VIRTUALENVS_CREATE=false \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir "poetry>=2.0,<3.0"

COPY pyproject.toml ./
RUN poetry install --only main --no-interaction --no-ansi

COPY manage.py ./
COPY enrichment_platform ./enrichment_platform
COPY flights ./flights
COPY enrichments ./enrichments

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
