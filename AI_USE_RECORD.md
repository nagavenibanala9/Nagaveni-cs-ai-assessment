# AI-Assisted Engineering Use Record

## Activity
Used ChatGPT as an engineering assistant to decompose the supplied assessment, propose a minimal service design, draft a Python implementation, identify edge cases, and create focused automated tests and documentation.

## Prompt summary
1. "Review the supplied AI-assisted engineering assessment, job description, and resume; identify the exact deliverables and design decisions."
2. "Implement a bounded course enrollment, drop, and FIFO waitlist service with prerequisite checks, duplicate protection, safe promotion, and focused tests. Use an in-memory fallback because no starter project was supplied."
3. "Review the implementation for capacity, queue, invalid-input, duplicate, prerequisite, and concurrency edge cases; document assumptions and limitations."

## AI suggestions and engineering review
| AI-assisted suggestion | Decision | Review / verification |
|---|---|---|
| One service instance per course offering | Accepted | Keeps the scope within the assessment's single-offering boundary. |
| Use a lock around compound state changes | Accepted | Added a concurrent enrollment test that checks capacity is never exceeded. |
| Skip an ineligible queue entry but retain it | Accepted with explicit policy | Added a test where the head becomes ineligible, the next eligible learner is promoted, and the skipped learner remains queued. |
| Return explicit result codes for expected outcomes | Accepted | Tests assert codes for duplicate requests, prerequisite failures, invalid drops, and repeated drops. |
| Use an in-memory store | Accepted as assessment fallback | No starter project or persistence model was supplied. Documented that this is not multi-process or durable. |

## Verification performed
The implementation includes automated tests for:
- Enrollment with available capacity.
- Full capacity and waitlist insertion.
- Duplicate enrollment and waitlist requests.
- FIFO promotion after a drop.
- Prerequisite failure.
- Ineligible learner skip-and-retain behavior.
- Eligibility restoration when a seat is open.
- Invalid and repeated drops.
- Invalid capacity.
- Concurrent enrollment against a fixed capacity.

Executed locally from the submission directory with `PYTHONPATH=src python -m unittest discover -s tests -v` on 2 December 2026. Result: **10 tests passed, 0 failures, 0 errors**. The full command output is included in `TEST_RESULTS.txt`. Re-run in the evaluator environment as well.

## Human review
The candidate should personally review the service methods, run the tests, understand the lock boundary and policy, and be prepared to explain why the ineligible learner is retained rather than removed. AI-generated code is a draft, not a substitute for candidate ownership.
