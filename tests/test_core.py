import unittest

from log_record_cardinality_limiter_lib import CardinalityLimiter, BucketResult


class TestCardinalityLimiter(unittest.TestCase):
    def test_allows_new_combinations_under_ceiling(self):
        limiter = CardinalityLimiter(ceiling=3, tracked_keys=["user", "action"])
        self.assertEqual(
            limiter.check({"user": "a", "action": "login"}),
            BucketResult(allowed=True),
        )
        self.assertEqual(
            limiter.check({"user": "b", "action": "login"}),
            BucketResult(allowed=True),
        )
        self.assertEqual(limiter.distinct_count, 2)
        self.assertEqual(limiter.overflow_count, 0)

    def test_repeated_combination_is_allowed_and_counted_once(self):
        limiter = CardinalityLimiter(ceiling=1, tracked_keys=["user"])
        first = limiter.check({"user": "a"})
        second = limiter.check({"user": "a"})
        self.assertTrue(first.allowed)
        self.assertTrue(second.allowed)
        self.assertEqual(limiter.distinct_count, 1)
        self.assertEqual(limiter.overflow_count, 0)

    def test_bucket_mode_buckets_overflow(self):
        limiter = CardinalityLimiter(ceiling=1, tracked_keys=["user"], mode="bucket")
        self.assertTrue(limiter.check({"user": "a"}).allowed)
        result = limiter.check({"user": "b"})
        self.assertFalse(result.allowed)
        self.assertTrue(result.bucketed)
        self.assertFalse(result.dropped)
        self.assertEqual(result.bucket_key, "overflow:user")
        self.assertEqual(limiter.overflow_count, 1)

    def test_drop_mode_drops_overflow(self):
        limiter = CardinalityLimiter(ceiling=1, tracked_keys=["user"], mode="drop")
        self.assertTrue(limiter.check({"user": "a"}).allowed)
        result = limiter.check({"user": "b"})
        self.assertFalse(result.allowed)
        self.assertFalse(result.bucketed)
        self.assertTrue(result.dropped)
        self.assertIsNone(result.bucket_key)
        self.assertEqual(limiter.overflow_count, 1)

    def test_zero_ceiling_buckets_everything(self):
        limiter = CardinalityLimiter(ceiling=0, tracked_keys=["user"], mode="bucket")
        result = limiter.check({"user": "a"})
        self.assertFalse(result.allowed)
        self.assertTrue(result.bucketed)
        self.assertEqual(limiter.distinct_count, 0)
        self.assertEqual(limiter.overflow_count, 1)

    def test_missing_tracked_keys_are_distinct_from_none(self):
        limiter = CardinalityLimiter(ceiling=2, tracked_keys=["user"])
        self.assertTrue(limiter.check({}).allowed)
        self.assertTrue(limiter.check({"user": None}).allowed)
        self.assertEqual(limiter.distinct_count, 2)

    def test_untracked_attributes_do_not_affect_combination(self):
        limiter = CardinalityLimiter(ceiling=1, tracked_keys=["user"])
        self.assertTrue(limiter.check({"user": "a", "trace": "1"}).allowed)
        self.assertTrue(limiter.check({"user": "a", "trace": "2"}).allowed)
        self.assertEqual(limiter.distinct_count, 1)

    def test_reset_clears_state(self):
        limiter = CardinalityLimiter(ceiling=1, tracked_keys=["user"])
        limiter.check({"user": "a"})
        limiter.check({"user": "b"})
        self.assertEqual(limiter.overflow_count, 1)
        limiter.reset()
        self.assertEqual(limiter.distinct_count, 0)
        self.assertEqual(limiter.overflow_count, 0)
        self.assertTrue(limiter.check({"user": "b"}).allowed)

    def test_invalid_ceiling_raises(self):
        with self.assertRaises(ValueError):
            CardinalityLimiter(ceiling=-1, tracked_keys=["user"])

    def test_invalid_mode_raises(self):
        with self.assertRaises(ValueError):
            CardinalityLimiter(ceiling=1, tracked_keys=["user"], mode="nope")

    def test_properties_expose_configuration(self):
        limiter = CardinalityLimiter(ceiling=5, tracked_keys=["a", "b"], mode="drop")
        self.assertEqual(limiter.ceiling, 5)
        self.assertEqual(limiter.tracked_keys, ("a", "b"))
        self.assertEqual(limiter.mode, "drop")


if __name__ == "__main__":
    unittest.main()
