# Flight Data Enrichment — Design Spec

## Objective and scope

Accept individual flight offers, obtain current retail pricing asynchronously through SerpAPI's Google Flights API, make each request's outcome queryable, and show flights and recent enrichment work to internal staff. The upstream example is the initial supported input shape. This is a time-boxed exercise; correctness and explicit limitations take priority over production infrastructure.


## MVP and implementation order

The MVP is complete only when one offer can travel through the entire flow: submission to FastAPI, asynchronous SerpAPI lookup, persistence through Django, status retrieval by the submitting system, and visibility of the outcome in the Django UI. A successful priced match, a successful search without a match, and provider failure, including rate limiting and bounded retries, must be distinguishable. The price is an observation at search time, not a guaranteed booking price.

Build in this order, subject to an approved implementation plan for each change:

1. **Django schema and visibility.** Define the relational schema, Django models and migrations, and transactional persistence for flights, ordered legs and enrichment records. Register them in Django Admin so staff users can inspect flights and recent enrichment outcomes, including status, timestamps, price/currency or error. At this stage, records may be created through Django for verification; the end-to-end flow is not yet complete. Staff access uses Django authentication and the staff permission.
2. **Asynchronous enrichment service.** Build the FastAPI request validation and Celery processing flow, including the SerpAPI request, flight matching, and bounded handling of provider errors and rate limits. Verify this component with representative data and mocked integration boundaries until Django integration is connected.
3. **Connect the services.** Implement the internal HTTP integration so submissions and lifecycle outcomes are persisted in Django, the public status endpoint reads them, and the staff UI shows the actual results. Verify the complete path and failure outcomes. This stage completes the MVP.

The stages are a construction order, not separate deliverables that substitute for an integrated MVP. Where stage 2 requires an interface that is implemented in stage 3, use a test double rather than bypassing Django's database ownership.

Minimum verification is a meaningful automated public endpoint test, deterministic checks of the critical matching and failure behavior, and a documented end-to-end demonstration. When a real provider key is unavailable, exercise the full local flow with a controlled provider response and clearly record that a live lookup was not verified. Provide setup instructions, divergence and AI usage notes, known limitations and time spent.

After the MVP works, use any remaining time for additional tests, UI filters or search, richer detail views, broader matching, and recovery or operational improvements. These extras are not completion criteria. History and service authentication in this design are project decisions supporting traceability and service boundaries; the challenge does not explicitly require them.

## Architecture

FastAPI validates the public request and communicates with Django's internal REST API. Django owns the relational database, domain records, lifecycle updates, and server-rendered staff UI. Celery workers call SerpAPI and update Django through the internal API; they never access the database or import Django code. Redis is the broker and PostgreSQL is the database. Docker Compose runs Django, the FastAPI API, the Celery worker, Redis, and PostgreSQL. The applications have separate dependencies and configuration; FastAPI and the worker share the enrichment application.

The public API and worker communicate with Django over HTTP, authenticated using a configured shared service token. The internal API is not intended for public exposure. The staff UI uses Django's staff authentication. Public API authentication is outside this exercise; deployment must restrict access to trusted callers.

## Public API and data model

- `POST /enrichments`: accept one valid offer in the appendix's shape. On acceptance return HTTP 202, an enrichment ID, initial status, and `Location: /enrichments/{id}`. Reject invalid inputs with 422; return 503 if persistence or publication fails. A 503 after an uncertain outcome does not guarantee that a job was not created.
- `GET /enrichments/{id}`: return 200 with the execution's current status and, when available, price, currency, lookup time, or a safe error code and message. Unknown IDs return 404. The endpoint reads from Django and returns 503 when Django is unavailable.

A `Flight` has a unique upstream ID and the latest submitted offer's fields. Ordered `FlightLeg` records belong to a flight. An `Enrichment` has a unique ID, flight reference, status, creation/start/completion timestamps, attempt count, optional price and currency, lookup timestamp, and optional error code and message. Database transactions keep each flight and its legs consistent when a submission is recorded. Each submission creates a separate enrichment, even for an existing flight ID; it updates the latest flight data but never rewrites historical outcomes. Enrichments refer to the current flight data, which can change after submission. There is no submission idempotency key: a caller retry after an ambiguous failure can create another execution.

Flight schedule values in the sample have no offset. Preserve them as local date/time values without treating them as UTC or inferring time zones; preserve the offset-aware `last_seen` as an instant. Do not infer units for fields the brief does not define. The detailed, canonical input and internal HTTP contracts are in `specs/04-contracts.md`; domain invariants are in `specs/03-domain-and-persistence.md`.

## Lifecycle and reliability

1. FastAPI validates the offer and asks Django to atomically persist the current flight, ordered legs and a `pending` enrichment.
2. FastAPI publishes a Celery task with the enrichment ID. It returns 202 only when publication succeeds. If publication reports failure, it attempts to mark the execution `failed` with `queue_unavailable`, then returns 503; the status update itself may fail.
3. The worker reads the associated current flight and legs through Django and moves the execution to `processing`. It searches SerpAPI and stores either `completed` with a price, `not_found`, or `failed`. A transient failure moves it to `retrying` before a bounded retry; the next attempt returns it to `processing`.
4. `completed`, `not_found`, and `failed` are terminal. Internal updates are idempotent for repeated delivery of the same terminal outcome and cannot overwrite another terminal outcome. Duplicate task execution may still cause duplicate external searches; exactly-once execution is not guaranteed.

A successful database write and broker publication cannot be atomic in this design. A process crash between them can leave a `pending` record without a queued task; a lost broker acknowledgement can create an ambiguous submission. A worker crash or failed status update can also leave work stuck. There is no automatic reconciler or transactional outbox in scope. Surface timestamps and status for inspection and document manual recovery and these limitations in the README. This is a deliberate exercise tradeoff, not a delivery guarantee.

## Pricing and matching

Use SerpAPI Google Flights to retrieve booking options directly for the requested itinerary through `selected_flights_json`, using a one-way search for one adult, the requested cabin, configured currency (USD by default), and `no_cache=true`.

Validate the returned itinerary against the requested flight using `selected_flights`. Matching requires:

- The same number and order of legs.
- The same origin and destination airports for each leg.
- The same flight numbers after case and whitespace normalization.
- The same cabin after normalization.
- A maximum schedule difference of 60 minutes for each leg's departure and arrival timestamps, allowing both earlier and later scheduled times.

For connecting flights, enforce a connection time between 30 and 180 minutes inclusive between the arrival of each leg and the departure of the following leg. The connection time must be calculated using the full local timestamps returned by the provider.

Select the lowest valid positive price from `booking_options[].together.price`. Validate the currency against `search_parameters.currency`.

An explicit provider confirmation that the requested itinerary is unavailable ends as `not_found`. Malformed, incomplete, ambiguous, or inconsistent provider responses that prevent validating the itinerary or determining its price are treated as failures rather than evidence of unavailability.

Schedule tolerances and minimum connection times are simplified domain rules for this implementation. They do not guarantee actual connection feasibility. The selected price is a retail observation for one adult, not a booking guarantee.

Use a finite HTTP timeout. Retry connection errors, timeouts, HTTP 5xx and 429 with bounded exponential backoff and jitter; honor a valid `Retry-After` when present, within a configured cap. After three total attempts, record `failed`. Treat exhausted search quota as a failure without repeated retries when the provider clearly identifies it; other 4xx and authentication/configuration errors fail immediately. A provider error in a successful HTTP response is interpreted using its documented search status and error fields, not treated automatically as a successful empty search. The worker must not log credentials or raw secrets.

## Staff UI and verification

Django Admin is the MVP staff UI. Staff can inspect flight records, their ordered legs and recent enrichment records, including status, timestamps, price/currency or error. A separate custom detail view is optional. Verification priorities and the end-to-end completion criterion are defined in the MVP section. External calls are mocked for deterministic tests; a real API key enables a live check. Run the service using documented Compose and migration instructions.

## Non-goals and delivery

No booking, payment, fare guarantees, savings calculation without a supplied baseline, bulk submissions, provider aggregation, automatic recovery of stuck jobs, production-grade public authentication or high-availability infrastructure. Search caching is disabled to favor freshness over quota savings. Add setup, test commands, known limitations, total time, divergence notes and AI usage notes to the README during implementation. Commit the design first and send a copy to Jeff before writing implementation code, as requested by the exercise. Obtain plan approval under the repository workflow before implementation.
