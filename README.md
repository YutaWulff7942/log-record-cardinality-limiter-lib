# log-record-cardinality-limiter-lib

Tracks the number of distinct attribute key-value combinations emitted in structured logs and drops or buckets new combinations beyond a configured cardinality ceiling.

```python
from log_record_cardinality_limiter_lib import CardinalityLimiter

limiter = CardinalityLimiter(ceiling=2, tracked_keys=["user", "action"])

# First two distinct combinations are allowed.
print(limiter.check({"user": "alice", "action": "login"}))
print(limiter.check({"user": "bob", "action": "login"}))

# The third distinct combination overflows the ceiling.
result = limiter.check({"user": "carol", "action": "login"})
if result.bucketed:
    record = {"user": "carol", "action": "login", result.bucket_key: True}
else:
    record = {"user": "carol", "action": "login"}
print(record)
```

## Why this exists

Structured logs with high-cardinality attributes (user IDs, request IDs, arbitrary labels) can blow up storage and query costs. A common approach is to sample or drop records, but that loses the shape of the data. This library instead tracks how many distinct combinations of a chosen set of keys have been seen. Once the ceiling is reached, new combinations are either bucketed into a single marker or dropped. The trade-off is that you lose the exact values of the overflow combinations, but you keep a bounded, predictable cardinality and still see that overflow happened.

## Edge cases

- A missing tracked key and a tracked key explicitly set to `None` are treated as different combinations. This matches the behaviour of structured logging systems that distinguish absent fields from null fields.
- A ceiling of zero means every combination overflows immediately.
- The limiter is deterministic and does not depend on time or randomness. If you need time-based windows, create a new limiter for each window.
- Untracked attributes never affect the combination, so adding a high-cardinality field that you do not track will not increase the limiter's internal count.
