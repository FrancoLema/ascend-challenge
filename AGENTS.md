# Project Overview

This project is a technical challenge for the Senior Python Backend Developer position at Ascend (formerly FlyFlat).

The exercise emulates a real-world use case from Ascend's engineering team: receiving flight offers from an upstream search pipeline, enriching them with current retail pricing through an external provider, and making the enrichment results available to internal staff.

The solution prioritizes maintainability, reliability, separation of concerns, and simplicity.

# Architecture

The project is organized as a monorepo containing two independently deployable Python applications.

## Django Core Application

The Django application acts as the central system and the authoritative owner of persistent data.

Its main responsibilities are:

- Domain models and business rules.
- Database schema management and migrations.
- Flight and enrichment data persistence.
- Internal REST API.
- Internal staff dashboard.
- Enrichment lifecycle management.

Django is the only application allowed to access the relational database directly.

## Enrichment Service

The enrichment service uses FastAPI and Celery to orchestrate and execute asynchronous flight pricing enrichment.

Its main responsibilities are:

- Public REST API for upstream systems.
- Incoming request validation.
- Asynchronous task orchestration and execution.
- Integration with SerpAPI.
- Flight matching and retail pricing retrieval.
- External service failure handling.
- Communication with the Django application through its internal REST API.

The enrichment service must not access the Django database or import Django application code.

# Technology Stack

| Component | Technology |
|---|---|
| Core application | Django |
| Internal REST API | Django REST Framework |
| Staff dashboard | Django Templates and Django Admin |
| Enrichment API | FastAPI |
| Request validation | Pydantic |
| Background processing | Celery |
| Message broker | Redis |
| Relational database | PostgreSQL |
| External pricing provider | SerpAPI |
| HTTP client | HTTPX |
| Testing | pytest |
| Containerization | Docker |
| Local orchestration | Docker Compose |

# Project Setup

Each application must maintain its own:

- Python virtual environment.
- Dependency management configuration.
- Environment variables and `.env.example` file.
- Dockerfile.
- Application configuration.
- Source code and test suite.

FastAPI and Celery belong to the same enrichment application and may share a Docker image while running as independent processes.

Docker Compose must provide a reproducible local development environment from the repository root.

The runtime services are:

- `enrichment-platform`
- `enrichment-api`
- `enrichment-worker`
- `postgres`
- `redis`

Secrets and environment-specific configuration must not be committed to version control.

# Spec-Driven Development

This project follows a Spec-Driven Development approach.

Before implementing any functionality, agents must read:

1. The root `AGENTS.md`.
2. `DESIGN.md`.
3. `specs/01-rules.md`.
4. The relevant shared specifications.
5. The relevant application-specific specifications.

## Single Source of Truth

- `DESIGN.md` defines architectural decisions.
- `specs/01-rules.md` defines development standards.
- Shared specifications define cross-service contracts and behavior.
- Application-specific specifications define local requirements.

Shared contracts must not be duplicated across applications.

If specifications are missing, ambiguous, or contradictory, report the issue before making architectural assumptions.

Do not modify specifications without explicit approval.

## Requirements and Implementation Workflow

All agents must follow the mandatory workflow defined in
`specs/02-requirements-and-planning.md`.

No code changes are permitted before explicit user approval
of the implementation plan.

# AI-Assisted Development

AI-generated code must be reviewed and validated before acceptance.

Significant implementation decisions, deviations from the original design, and relevant AI-assisted development outcomes must be documented for the final submission.

# Project Scope

This is a time-boxed technical exercise, not a production-ready platform.

Avoid introducing infrastructure, frameworks, dependencies, or architectural patterns that are not justified by the project requirements.

Prioritize correctness, reliability, clear service boundaries, and a working end-to-end enrichment flow.

