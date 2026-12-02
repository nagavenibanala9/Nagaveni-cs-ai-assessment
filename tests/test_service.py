import unittest
from concurrent.futures import ThreadPoolExecutor

from course_waitlist import EnrollmentService, Learner, ResultCode


class EnrollmentServiceTests(unittest.TestCase):
    def test_enrolls_when_capacity_available(self):
        service = EnrollmentService(2)
        result = service.enroll(Learner("A", True))
        self.assertEqual(result.code, ResultCode.ENROLLED)
        self.assertEqual(service.snapshot().available_seats, 1)
        self.assertEqual(service.snapshot().enrolled, ("A",))

    def test_full_course_adds_once_and_duplicate_is_idempotent(self):
        service = EnrollmentService(1)
        service.enroll(Learner("A", True))
        first = service.enroll(Learner("B", True))
        second = service.enroll(Learner("B", True))
        self.assertEqual(first.code, ResultCode.WAITLISTED)
        self.assertEqual(second.code, ResultCode.ALREADY_WAITLISTED)
        self.assertEqual(service.snapshot().waitlist, ("B",))

    def test_duplicate_enrollment_does_not_duplicate_record(self):
        service = EnrollmentService(2)
        service.enroll(Learner("A", True))
        result = service.enroll(Learner("A", True))
        self.assertEqual(result.code, ResultCode.ALREADY_ENROLLED)
        self.assertEqual(service.snapshot().enrolled, ("A",))

    def test_drop_promotes_fifo_eligible_learner(self):
        service = EnrollmentService(1)
        service.enroll(Learner("A", True))
        service.enroll(Learner("B", True))
        service.enroll(Learner("C", True))
        result = service.drop("A")
        self.assertEqual(result.code, ResultCode.DROPPED)
        self.assertEqual(result.promoted_learner_id, "B")
        self.assertEqual(service.snapshot().enrolled, ("B",))
        self.assertEqual(service.snapshot().waitlist, ("C",))

    def test_prerequisite_failure_is_not_enrolled_or_waitlisted(self):
        service = EnrollmentService(1)
        result = service.enroll(Learner("A", False))
        self.assertEqual(result.code, ResultCode.PREREQUISITE_NOT_MET)
        self.assertEqual(service.snapshot().enrolled, ())
        self.assertEqual(service.snapshot().waitlist, ())

    def test_ineligible_at_front_is_skipped_but_retained(self):
        service = EnrollmentService(1)
        service.enroll(Learner("A", True))
        service.enroll(Learner("B", True))
        service.enroll(Learner("C", True))
        service.update_prerequisites("B", False)
        result = service.drop("A")
        self.assertEqual(result.promoted_learner_id, "C")
        self.assertEqual(service.snapshot().waitlist, ("B",))

    def test_becoming_eligible_promotes_if_seat_is_open(self):
        service = EnrollmentService(1)
        service.enroll(Learner("A", True))
        service.enroll(Learner("B", True))
        service.update_prerequisites("B", False)
        service.drop("A")
        result = service.update_prerequisites("B", True)
        self.assertEqual(result.promoted_learner_id, "B")
        self.assertEqual(service.snapshot().enrolled, ("B",))

    def test_invalid_and_repeated_drop_do_not_change_state(self):
        service = EnrollmentService(1)
        self.assertEqual(service.drop("").code, ResultCode.INVALID_LEARNER)
        service.enroll(Learner("A", True))
        self.assertEqual(service.drop("A").code, ResultCode.DROPPED)
        before = service.snapshot()
        self.assertEqual(service.drop("A").code, ResultCode.NOT_ENROLLED)
        self.assertEqual(service.snapshot(), before)

    def test_invalid_capacity_rejected(self):
        for capacity in (0, -1, True, 1.5):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValueError):
                    EnrollmentService(capacity)

    def test_concurrent_enrollment_never_exceeds_capacity(self):
        service = EnrollmentService(5)
        learners = [Learner(f"L{i}", True) for i in range(30)]
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(service.enroll, learners))
        snapshot = service.snapshot()
        self.assertEqual(len(snapshot.enrolled), 5)
        self.assertEqual(len(snapshot.waitlist), 25)
        self.assertEqual(snapshot.available_seats, 0)
        self.assertEqual(len(set(snapshot.enrolled)), 5)
        self.assertEqual(len(set(snapshot.waitlist)), 25)


if __name__ == "__main__":
    unittest.main()
