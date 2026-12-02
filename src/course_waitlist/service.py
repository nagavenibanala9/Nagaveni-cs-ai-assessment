"""Thread-safe, in-memory enrollment and FIFO waitlist service.

One service instance represents one course offering.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock
from typing import Dict, List, Optional, Tuple


class ResultCode(str, Enum):
    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"
    PREREQUISITE_NOT_MET = "PREREQUISITE_NOT_MET"
    DROPPED = "DROPPED"
    NOT_ENROLLED = "NOT_ENROLLED"
    INVALID_LEARNER = "INVALID_LEARNER"
    INVALID_CAPACITY = "INVALID_CAPACITY"


@dataclass(frozen=True)
class Result:
    code: ResultCode
    learner_id: Optional[str] = None
    promoted_learner_id: Optional[str] = None
    message: str = ""

    @property
    def successful(self) -> bool:
        return self.code in {
            ResultCode.ENROLLED, ResultCode.WAITLISTED, ResultCode.DROPPED,
            ResultCode.ALREADY_ENROLLED, ResultCode.ALREADY_WAITLISTED,
        }


@dataclass(frozen=True)
class Learner:
    learner_id: str
    prerequisites_met: bool


@dataclass(frozen=True)
class OfferingSnapshot:
    capacity: int
    enrolled: Tuple[str, ...]
    waitlist: Tuple[str, ...]
    available_seats: int


class EnrollmentService:
    """Manage a single offering; all state transitions are protected by one lock."""

    def __init__(self, capacity: int):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self._capacity = capacity
        self._enrolled: List[str] = []
        self._waitlist: List[str] = []
        self._prerequisites: Dict[str, bool] = {}
        self._lock = RLock()

    def enroll(self, learner: Learner) -> Result:
        if not isinstance(learner, Learner) or not learner.learner_id.strip():
            return Result(ResultCode.INVALID_LEARNER, message="A non-empty learner ID is required.")

        with self._lock:
            learner_id = learner.learner_id
            # Refresh prerequisite state so eligibility is evaluated at request time.
            self._prerequisites[learner_id] = bool(learner.prerequisites_met)

            if learner_id in self._enrolled:
                return Result(ResultCode.ALREADY_ENROLLED, learner_id,
                              message="Learner is already enrolled.")
            if learner_id in self._waitlist:
                return Result(ResultCode.ALREADY_WAITLISTED, learner_id,
                              message="Learner is already on the waitlist.")
            if not learner.prerequisites_met:
                return Result(ResultCode.PREREQUISITE_NOT_MET, learner_id,
                              message="Prerequisites must be met before enrollment or waitlisting.")

            if len(self._enrolled) < self._capacity:
                self._enrolled.append(learner_id)
                self._assert_invariants()
                return Result(ResultCode.ENROLLED, learner_id,
                              message="Enrollment confirmed.")

            self._waitlist.append(learner_id)
            self._assert_invariants()
            return Result(ResultCode.WAITLISTED, learner_id,
                          message="Course is full; learner added to the waitlist.")

    def drop(self, learner_id: str) -> Result:
        if not isinstance(learner_id, str) or not learner_id.strip():
            return Result(ResultCode.INVALID_LEARNER, message="A non-empty learner ID is required.")

        with self._lock:
            if learner_id not in self._enrolled:
                return Result(ResultCode.NOT_ENROLLED, learner_id,
                              message="Learner is not currently enrolled.")

            self._enrolled.remove(learner_id)
            promoted = self._promote_one_eligible()
            self._assert_invariants()
            return Result(ResultCode.DROPPED, learner_id, promoted,
                          "Enrollment dropped." if promoted is None
                          else f"Enrollment dropped; {promoted} was promoted.")

    def update_prerequisites(self, learner_id: str, prerequisites_met: bool) -> Result:
        """Update eligibility for an existing waitlisted learner.

        A newly eligible learner is promoted immediately if a seat is already open.
        """
        if not isinstance(learner_id, str) or not learner_id.strip():
            return Result(ResultCode.INVALID_LEARNER, message="A non-empty learner ID is required.")
        with self._lock:
            self._prerequisites[learner_id] = bool(prerequisites_met)
            promoted = None
            if prerequisites_met and len(self._enrolled) < self._capacity:
                promoted = self._promote_one_eligible()
            self._assert_invariants()
            return Result(ResultCode.ENROLLED if promoted == learner_id else ResultCode.WAITLISTED,
                         learner_id, promoted,
                         "Eligibility updated." if promoted is None
                         else f"Eligibility updated; {promoted} was promoted.")

    def snapshot(self) -> OfferingSnapshot:
        with self._lock:
            return OfferingSnapshot(
                capacity=self._capacity,
                enrolled=tuple(self._enrolled),
                waitlist=tuple(self._waitlist),
                available_seats=self._capacity - len(self._enrolled),
            )

    def _promote_one_eligible(self) -> Optional[str]:
        """Promote earliest eligible learner; retain ineligible entries in queue."""
        for index, learner_id in enumerate(self._waitlist):
            if self._prerequisites.get(learner_id, False):
                self._waitlist.pop(index)
                self._enrolled.append(learner_id)
                return learner_id
        return None

    def _assert_invariants(self) -> None:
        assert len(self._enrolled) <= self._capacity, "capacity exceeded"
        assert len(set(self._enrolled)) == len(self._enrolled), "duplicate enrollment"
        assert len(set(self._waitlist)) == len(self._waitlist), "duplicate waitlist entry"
        assert not (set(self._enrolled) & set(self._waitlist)), "learner in both collections"
