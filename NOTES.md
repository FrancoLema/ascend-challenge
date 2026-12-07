## Implementation Approach

Given the time constraints of the challenge, I prioritized delivering a functional end-to-end flow: receiving a flight offer, retrieving its retail price through SerpAPI, persisting the enrichment result, and making it visible through the internal platform.

## Technical Decisions and Trade-offs

### Project Structure

I chose a monorepo to share specifications and API contracts while maintaining clear boundaries between applications.

I followed Spec-Driven Development (SDD) and Contract-Driven Development (CDD) practices, defining project context, coding standards, business rules, contracts, and human approval workflows to guide coding agents through focused implementation tasks.

### Architecture

I separated the application into two services:

- **enrichment-platform (Django):** owns database persistence and provides internal visibility through Django Admin. Its built-in ORM, migrations, and administration tools reduced development time.
- **enrichment-external (FastAPI):** receives flight offers, orchestrates enrichment, integrates with SerpAPI, and communicates with Django through an internal REST API.

This separation allows both applications to evolve independently without sharing database access, at the cost of introducing an additional network dependency.

Internal communication is protected through shared Bearer token authentication. Public API authentication remains outside the scope of the exercise.

### Code Organization and Data Model

I used the Repository Pattern in Django to encapsulate persistence operations, while keeping FastAPI organized around endpoints, services, and external clients. I deliberately avoided unnecessary abstraction layers.

Flights, flight legs, and enrichments are modeled separately. The one-to-many relationship between flights and enrichments allows historical pricing observations to be retained and potentially extended with additional enrichment data.

Each submission creates a new enrichment. While this supports historical observations, the absence of submission-level idempotency keys means client retries may create duplicates.

Django supports idempotent terminal updates and rejects conflicting updates.

## Business Logic Assumptions

The challenge leaves several domain rules open to interpretation. I established the following assumptions:

- Pricing searches represent a one-way itinerary for one adult, using USD by default.
- The lowest valid price covering the complete itinerary is selected.
- Flight matching requires the same number and order of legs, airports, normalized flight numbers, and cabin classes.
- Departure and arrival timestamps allow a tolerance of ±60 minutes to accommodate schedule changes.
- Connections between consecutive legs must be between 60 and 180 minutes, inclusive, based on the timestamps returned by SerpAPI.
- Alternative itineraries are not considered, and provider caching is disabled to prioritize pricing freshness.

Connection limits and schedule tolerances are simplified business assumptions, not universal airline requirements. They may exclude otherwise bookable itineraries and should be validated with domain experts.

The implementation distinguishes between three outcomes:

- `completed`: a matching itinerary with a valid price.
- `not_found`: an itinerary that does not match or satisfy the business rules.
- `failed`: provider failures or insufficient response data.

The selected retail price represents a point-in-time observation, not a booking guarantee.

## Divergence Notes

The main divergences from the original design are:

- **Synchronous processing:** I prioritized completing the core functional flow before integrating Celery.
- **Pricing strategy:** I replaced the general flight search with SerpAPI's `selected_flights_json`, reducing search and matching complexity.
- **Matching rules:** I replaced strict timestamp matching with a 60-minute tolerance after observing actual schedule differences during manual provider testing.
- **Outcome classification:** Valid provider responses containing unsuitable itineraries are classified as `not_found` rather than provider failures, differing from the current `DESIGN.md`.
- **Resilience:** Automatic retries, exponential backoff, and rate-limiting policies were not implemented due to time constraints.

## Error Handling

The synchronous implementation explicitly handles external service failures:

- Django creation or processing transition failures return HTTP 503 without querying SerpAPI.
- SerpAPI failures are persisted as `failed` and return HTTP 502 when persistence succeeds.
- Failed Django updates return HTTP 503.
- Successful responses are returned only after Django confirms persistence.

Without retries or recovery mechanisms, communication failures may leave enrichments in intermediate states or introduce uncertainty about their persisted status.

## Testing

The latest execution of `make test external` completed with 81 passing tests, covering matching rules, pricing, connection boundaries, error handling, persistence, and endpoint behavior.

External HTTP calls are mocked to ensure deterministic tests. The SerpAPI integration was also manually validated using real itineraries.

Django includes tests for authentication, transactions, and idempotency, although its latest suite execution could not be completed because PostgreSQL was unavailable.

## AI Usage Notes and Time Allocation

I used ChatGPT to discuss architecture, evaluate trade-offs, and define requirements, and Codex to inspect, plan, and implement individual changes.

My workflow required reviewing implementation plans before approval and manually reviewing the resulting code. I accepted generated implementations when they aligned with the specifications, while rejecting unnecessary abstractions and independently validating external provider behavior.

The specifications evolved throughout the commit history as new requirements and integration details became apparent, reflecting my normal approach to AI-assisted development.

I spent approximately 30 additional minutes beyond the recommended time allocation, primarily reviewing and refining the implementation rather than accepting generated code without validation.

## Known Limitations and Next Steps

With additional time, I would prioritize:

1. Integrating Celery and Redis to complete the asynchronous enrichment lifecycle.
2. Returning HTTP 202 upon submission and exposing an enrichment status endpoint.
3. Implementing bounded retries, exponential backoff, and provider rate-limit handling.
4. Introducing submission-level idempotency and recovery mechanisms for interrupted tasks.
5. Verifying SerpAPI's exact response for unavailable itineraries.
6. Completing Django test execution and adding integration and end-to-end tests.
7. Better handle of the idempotency while creating a new enrichment. Actually, every POST creates a new enrichment (for historial), in future iterations i would like to set a timer for avoid saving the same enrichment with no changes.

The existing separation between HTTP handling, enrichment logic, and external clients should allow asynchronous processing to be introduced without substantial changes to the core business logic.