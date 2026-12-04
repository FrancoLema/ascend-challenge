# Flight and Enrichment Domain

## Scope

Django owns persistence and enforces these invariants. API field names and formats are defined only in `04-contracts.md`; task behavior and matching are defined in `05-enrichment-flow.md`.

## MVP implementation order

Build the schema, models, migrations and persistence first. Register the records in Django Admin for staff inspection. This stage can be verified using locally created records; it does not by itself complete the MVP. Connect the enrichment service in the third stage described in `../DESIGN.md`.

## Entities and invariants

- A flight is identified uniquely by its upstream `id` and holds the latest accepted offer. A submission for an existing ID updates its latest fields and ordered legs, and creates a new enrichment.
- A flight has one or more legs; each has a stable position within the current itinerary. Save the flight, all legs, and the enrichment in one database transaction. Reject inconsistent itinerary endpoints, sequence, or flight numbers as specified by the public contract.
- An enrichment has its own identifier and references a flight. It records the lifecycle status, creation, start and completion timestamps, attempt count, and either a price, currency and observation time or a safe error code and message where applicable. The referenced flight contains its latest data, which can change after submission.
- Use decimal-safe storage for monetary amounts; price must be nonnegative and currency must be explicit. Only `completed` has a price. Terminal outcomes remain available after later submissions and cannot be overwritten with a different terminal outcome.
- Preserve timezone-free schedule values as local values, without assuming UTC or deriving offsets. `last_seen` is offset-aware and represents an instant. Preserve the meaning and original content of other supplied fields; do not invent units for distance or layover values.

## Acceptance criteria

- The sample offer can be stored and retrieved with its legs in their original order.
- Reusing a flight ID leaves one current flight, creates a distinct enrichment, and preserves the previous outcome. Earlier executions reference the updated flight data.
- Failed persistence cannot leave a partial itinerary or enrichment.
- Illegal transitions and inconsistent terminal payloads are rejected. A repeated identical terminal update is harmless.
