# Course Enrollment & FIFO Waitlist — Assessment Submission

## Scope
A minimal, runnable Python service for one course offering, using an in-memory store because no starter project or persistence model was included with the supplied assessment materials. It implements enrollment, dropping, FIFO promotion, prerequisite checks, duplicate protection, and a focused test suite. No frontend, catalog, payment, identity integration, or database is added.

## Requirements
- Python 3.10+
- No third-party dependencies

## Run
From this directory:

```bash
python -m unittest discover -s tests -v
```

The tests import from `src`, so set the source path first:

**Linux/macOS**
```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

**Windows PowerShell**
```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Quick example
```python
from course_waitlist import EnrollmentService, Learner

offering = EnrollmentService(capacity=1)
print(offering.enroll(Learner("learner-001", prerequisites_met=True)))
print(offering.enroll(Learner("learner-002", prerequisites_met=True)))
print(offering.drop("learner-001"))
print(offering.snapshot())
```

## Design decisions
See [DESIGN.md](DESIGN.md). AI usage and verification are documented in [AI_USE_RECORD.md](AI_USE_RECORD.md).

## Important implementation notes
- One `EnrollmentService` instance represents one offering.
- A single re-entrant lock protects each state transition, including capacity check plus write and drop plus promotion.
- The service returns explicit result codes rather than relying on exceptions for expected business outcomes.
- `snapshot()` returns immutable tuples so callers cannot mutate internal state.
- Assertions check core invariants after mutations; the test suite also verifies them through observable state.
