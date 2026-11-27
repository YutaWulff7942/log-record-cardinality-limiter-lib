"""Log record cardinality limiter.

Tracks the number of distinct attribute key-value combinations emitted in
structured logs and drops or buckets new combinations beyond a configured
cardinality ceiling.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, Optional, Tuple

_MISSING = object()


class BucketResult:
    """Result of checking a record against the limiter.

    Attributes:
        allowed: True if the record should be emitted as-is.
        bucketed: True if the record should be emitted with a bucket marker.
        bucket_key: The bucket marker to attach when bucketed is True.
        dropped: True if the record should be dropped entirely.
    """

    __slots__ = ("allowed", "bucketed", "bucket_key", "dropped")

    def __init__(
        self,
        allowed: bool,
        bucketed: bool = False,
        bucket_key: Optional[str] = None,
        dropped: bool = False,
    ) -> None:
        self.allowed = allowed
        self.bucketed = bucketed
        self.bucket_key = bucket_key
        self.dropped = dropped

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return (
            f"BucketResult(allowed={self.allowed!r}, bucketed={self.bucketed!r}, "
            f"bucket_key={self.bucket_key!r}, dropped={self.dropped!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BucketResult):
            return NotImplemented
        return (
            self.allowed == other.allowed
            and self.bucketed == other.bucketed
            and self.bucket_key == other.bucket_key
            and self.dropped == other.dropped
        )

    def __hash__(self) -> int:
        return hash((self.allowed, self.bucketed, self.bucket_key, self.dropped))


class CardinalityLimiter:
    """Limits the number of distinct attribute combinations in structured logs.

    The limiter is configured with a ceiling. Each distinct combination of the
    tracked attribute keys consumes one slot. Once the ceiling is reached, new
    combinations are either bucketed into a single overflow bucket or dropped,
    depending on the mode.

    The limiter is deterministic: it does not use time or randomness.
    """

    def __init__(
        self,
        ceiling: int,
        tracked_keys: Iterable[str],
        mode: str = "bucket",
    ) -> None:
        """Create a limiter.

        Args:
            ceiling: Maximum number of distinct combinations to track.
            tracked_keys: Attribute keys that define a combination.
            mode: Either ``"bucket"`` to bucket overflow combinations into a
                single marker, or ``"drop"`` to drop them.

        Raises:
            ValueError: If ceiling is negative or mode is unknown.
        """
        if ceiling < 0:
            raise ValueError("ceiling must be non-negative")
        if mode not in ("bucket", "drop"):
            raise ValueError("mode must be 'bucket' or 'drop'")
        self._ceiling = ceiling
        self._tracked_keys = tuple(tracked_keys)
        self._mode = mode
        self._seen: Dict[Tuple[Any, ...], int] = {}
        self._overflow_count = 0

    @property
    def ceiling(self) -> int:
        return self._ceiling

    @property
    def tracked_keys(self) -> Tuple[str, ...]:
        return self._tracked_keys

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def distinct_count(self) -> int:
        """Number of distinct combinations currently tracked."""
        return len(self._seen)

    @property
    def overflow_count(self) -> int:
        """Number of records that hit overflow handling."""
        return self._overflow_count

    def _combination(self, record: Dict[str, Any]) -> Tuple[Any, ...]:
        return tuple(record.get(key, _MISSING) for key in self._tracked_keys)

    def check(self, record: Dict[str, Any]) -> BucketResult:
        """Check a single structured log record.

        The record is a mapping of attribute names to values. Only the
        configured tracked keys participate in the combination.

        Returns:
            A :class:`BucketResult` describing what should be done.
        """
        combo = self._combination(record)
        if combo in self._seen:
            self._seen[combo] += 1
            return BucketResult(allowed=True)

        if len(self._seen) < self._ceiling:
            self._seen[combo] = 1
            return BucketResult(allowed=True)

        self._overflow_count += 1
        if self._mode == "drop":
            return BucketResult(allowed=False, dropped=True)

        bucket_key = "overflow:" + ",".join(str(k) for k in self._tracked_keys)
        return BucketResult(allowed=False, bucketed=True, bucket_key=bucket_key)

    def reset(self) -> None:
        """Clear all tracked combinations and overflow statistics."""
        self._seen.clear()
        self._overflow_count = 0
