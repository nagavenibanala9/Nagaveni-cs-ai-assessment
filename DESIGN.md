# Design Specification

## Service boundary
`EnrollmentService` owns the state and lifecycle for exactly one course offering. It exposes `enroll`, `drop`, `update_prerequisites`, and `snapshot`. A caller supplies a learner identifier and whether prerequisites are currently met. The service does not own learner identity, course catalog, prerequisite calculation, authentication, or persistence.

## Data model
- `capacity`: positive integer fixed at service construction.
- `enrolled`: ordered collection of learner IDs.
- `waitlist`: ordered FIFO collection of learner IDs.
- `prerequisites`: current eligibility flag per learner ID.

A learner ID can exist in at most one of `enrolled` or `waitlist`.

## Assumptions and policy
1. Prerequisites must be satisfied at the time of an enrollment request. An ineligible learner is rejected and is not added to the waitlist.
2. Prerequisite status can change after a learner joins the waitlist. This models the explicit assessment case where a learner at the queue head may become ineligible.
3. **Skip-but-retain policy:** during promotion, scan from the head and promote the earliest currently eligible learner. Ineligible learners are skipped for that promotion but remain in their original relative queue position. This avoids losing a learner's queue position if eligibility is later restored.
4. If an ineligible waitlisted learner becomes eligible while a seat is open, `update_prerequisites` attempts promotion immediately.
5. Duplicate enrollment calls are idempotent: an already-enrolled or already-waitlisted learner receives a clear result and no second record is created.
6. A drop for a learner who is not enrolled is rejected without changing state.
7. Capacity is immutable for the lifetime of this one-offering service instance.

## Invariants
- `0 <= len(enrolled) <= capacity`.
- No duplicate learner IDs in enrolled.
- No duplicate learner IDs in waitlist.
- Enrolled and waitlisted sets are disjoint.
- A successful promotion consumes exactly one open seat.
- A failed/duplicate drop does not change state.

## Concurrency and persistence
A single `threading.RLock` serializes all state-changing operations. In particular, checking capacity and appending to enrollment happen in one critical section; dropping and promoting happen in one critical section. This prevents over-enrollment and double promotion within one process.

The assessment did not include a starter project, database, or concurrency convention. Therefore this fallback uses in-memory state and process-local locking. It is not durable across restarts and does not coordinate multiple processes or hosts. A production implementation would use a transactional database operation (for example, a row lock or serializable transaction) and a durable, ordered waitlist. If requests can be retried across a network, an idempotency key and persisted request outcome would also be appropriate.

## Complexity
Enrollment and duplicate checks are O(n) with list-backed collections; promotion is O(n) because it scans the waitlist for the earliest eligible learner. This is intentionally simple and proportionate to a single-offering exercise. A production-scale queue could use indexed records while preserving FIFO ordering and transactional eligibility checks.

## API outcomes
`ResultCode` distinguishes enrolled, waitlisted, duplicates, prerequisite failure, drop success, missing enrollment, and invalid learner input. `Result` includes the affected learner, optional promoted learner, and a human-readable message. `snapshot` provides an immutable view of capacity and queue state.
