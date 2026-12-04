# HTTP Contracts

This file is the canonical source for the public and internal HTTP interfaces. JSON is used for all request and response bodies. Public operations are exposed by FastAPI; internal operations are served by Django and authenticated by `Authorization: Bearer <service token>`. Identifiers for enrichments are UUIDs. All timestamps exposed for lifecycle events are ISO 8601 with a UTC offset.

The stage 2 enrichment service may use test doubles for these boundaries until stage 3 connects the services. Do not bypass Django to access its database.

## Public offer

`POST /enrichments` receives one JSON object in the shape below. All listed properties are required; additional properties are rejected. Strings must be nonempty. Airport codes are three uppercase ASCII letters. Flight numbers are nonempty strings. The offer ID is an opaque nonempty string of at most 255 characters. The supported classes are `Economy`, `Premium Economy`, `Business`, and `First`. Dates must be valid; scheduled times have no offset and use `YYYY-MM-DD HH:MM` or `YYYY-MM-DD HH:MM:SS`. `last_seen` is ISO 8601 with an explicit offset. `duration` and `distance` are nonnegative integers; `layover_time` is a nonnegative decimal string. These fields are preserved without assuming units.

```json
{
  "id": "20270312-MS-MS986-MS747",
  "travel_class": "Business",
  "origin": "JFK",
  "destination": "ATH",
  "departure_time": "2027-03-12 12:45",
  "arrival_time": "2027-03-13 12:15",
  "flight_numbers": ["MS986", "MS747"],
  "legs": [
    {"origin": "JFK", "destination": "CAI", "departure_time": "2027-03-12 12:45:00", "arrival_time": "2027-03-13 06:05:00", "flight_number": "MS986", "aircraft_type": "Airbus A350-900", "cabin_type": "Business", "duration": 620, "layover_time": "245.0", "distance": 5614},
    {"origin": "CAI", "destination": "ATH", "departure_time": "2027-03-13 10:10:00", "arrival_time": "2027-03-13 12:15:00", "flight_number": "MS747", "aircraft_type": "Airbus A320neo", "cabin_type": "Business", "duration": 125, "layover_time": "0.0", "distance": 688}
  ],
  "last_seen": "2026-11-24T03:38:05Z"
}
```

There must be at least one leg. Top-level origin, destination, departure and arrival agree with the first and last legs; adjacent leg destination and origin agree. `flight_numbers` equals the ordered leg flight numbers after removing whitespace and uppercasing. Each leg's cabin equals `travel_class`. Compare top-level and leg schedule values by local date and time at second precision, treating missing seconds as zero. Do not compare arrival and departure as UTC instants or reject international itineraries based on naive chronological comparisons.

### Responses

A successful submission returns 202, `Location: /enrichments/{id}`, and:

```json
{"id":"7d48873a-a366-41bf-aaab-b3b3bbfc978a","status":"pending","status_url":"/enrichments/7d48873a-a366-41bf-aaab-b3b3bbfc978a"}
```

The returned status is the initial state; processing can begin before the caller receives it. Validation failure returns 422; persistence or broker publication failure returns 503. Error responses use `{"error":{"code":"...","message":"..."}}`, with validation details permitted in an optional `details` property. An ambiguous 503 can still correspond to a persisted or queued request; retries are not idempotent.

`GET /enrichments/{id}` returns 200 with:

```json
{"id":"7d48873a-a366-41bf-aaab-b3b3bbfc978a","flight_id":"20270312-MS-MS986-MS747","status":"completed","created_at":"2026-11-24T03:38:05Z","started_at":"2026-11-24T03:38:06Z","completed_at":"2026-11-24T03:38:10Z","attempt_count":1,"result":{"price":"2500.00","currency":"USD","observed_at":"2026-11-24T03:38:09Z"},"error":null}
```

Nonterminal timestamps not yet known are null. `result` is null unless completed; `error` is null except for `failed` (safe `code` and `message`) or `not_found` (code `no_matching_price` and a safe message). A missing valid UUID returns 404, malformed UUID returns 422, and Django unavailability returns 503, using the error envelope above.

## Internal operations

These operations are for the enrichment application only. Django validates input, owns transactional changes and checks lifecycle invariants. Internal failures return the same error envelope: 400 for malformed payloads, 401 for invalid/missing token, 404 for unknown enrichment, and 409 for an illegal or conflicting update. Transient 5xx or connection failures are surfaced to the caller for bounded retry.

- `POST /api/v1/internal/enrichments/`: body `{"offer": <public offer>}`. In one transaction create/update the flight and ordered legs and create a `pending` enrichment. Return 201 with `{"id":"<uuid>","status":"pending"}`. Each successful call creates an execution; it is not idempotent. Therefore an uncertain response can leave a persisted pending record and must not be blindly retried as if idempotent.
- `GET /api/v1/internal/enrichments/{id}/`: return 200 with the public status representation plus `offer`, reconstructed from the associated flight's current data and ordered legs. This is the worker's input; subsequent submissions for the same flight ID can change it before processing.
- `PATCH /api/v1/internal/enrichments/{id}/`: body `{"status":"...", "attempt_count":0, "result":null, "error":null}`. All four properties are required. `result` has the public result shape and is required only for `completed`; `error` has the public error shape and is required for `not_found` and `failed`. Use null otherwise. `attempt_count` is a nonnegative integer and cannot decrease. Django assigns lifecycle timestamps server-side and validates the transitions in `05-enrichment-flow.md`. It returns the current public status representation. For an identical terminal outcome, return 200 without changing timestamps; reject conflicting updates with 409. A retry of a nonterminal update to the already-current state with the same attempt count is also harmless.

The task publisher attempts a `failed` update with `queue_unavailable` on known publication failure. A lost response or a failed status update can leave a pending execution; there is no atomic database/broker transaction or automatic reconciliation.
