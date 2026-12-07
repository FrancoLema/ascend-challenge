# Enrichment Flow

The lifecycle and pricing strategy in `../DESIGN.md` are the canonical definitions. This file specifies the conditions needed to implement and verify them.

## MVP implementation order

Build the asynchronous FastAPI/Celery provider flow after Django persistence and staff visibility. Test external boundaries with controlled responses until the Django integration is connected. The MVP is complete only after the public API, worker, Django persistence, status lookup and staff UI work together as defined in `../DESIGN.md`.

## State transitions

- `pending` → `processing` or `failed` (publication failure).
- `processing` → `completed`, `not_found`, `failed`, or `retrying`.
- `retrying` → `processing` or `failed`.
- Terminal states `completed`, `not_found`, and `failed` cannot transition to another state. An identical repeated terminal update succeeds without mutation; conflicting updates are rejected.

Increment attempt count on starting each provider attempt; set the first start time once, and a completion time on terminal state. A retried or duplicated task must first retrieve the current state and skip a terminal execution. This reduces duplicate work but is not a distributed lock: concurrent deliveries can still race. The atomicity gap, crash recovery, and publication ambiguity are documented in `DESIGN.md`.

## Provider behavior

Use the search and exact matching policy in `DESIGN.md`. Normalize flight numbers by removing whitespace and uppercasing; normalize schedule formats to local date and minute without timezone conversion. Check both provider result collections. A result without a usable price is not a priced match. If well-formed results yield no priced match, end `not_found`; malformed data that prevents deciding whether there is a match ends `failed`. Preserve the requested currency and record the observation time when persisting a price.

Transient errors, rate limiting, retry bounds, and failure classifications follow `DESIGN.md`. If saving a result to Django fails, retry that communication in a bounded way; it may leave a nonterminal record if Django remains unavailable. Do not report completion before Django confirms persistence.

## Acceptance criteria

Connection times calculated from consecutive provider segments must be between 30 and 180 minutes inclusive, using their full local timestamps.

- Submission returns an execution ID that remains queryable as work progresses and after it finishes.
- A matching priced multi-leg result produces `completed`; a successful search without a priced match produces `not_found`.
- Differences in flight number spacing do not prevent a match; a different leg, time, airport, or cabin does. Multiple priced matches select the lowest price.
- A temporary 429 or timeout is retried within the stated bounds; exhausted retries and permanent provider failures become `failed` when Django is reachable.
- A duplicate terminal update does not change a historical outcome. An unavailable Django or broker is not represented as successful completion.
