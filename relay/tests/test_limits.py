# SPDX-License-Identifier: AGPL-3.0-only
from __future__ import annotations

from relay.limits import PushRateLimiter


def test_push_rate_limit_is_per_node_and_per_hour():
    window = ["2026-11-21T10"]
    limiter = PushRateLimiter(2, clock=lambda: window[0])
    assert limiter.allow("owner-a")
    assert limiter.allow("owner-a")
    assert not limiter.allow("owner-a")
    assert limiter.remaining("owner-a") == 0
    # Another owner has its own window.
    assert limiter.allow("owner-b")
    # A new UTC hour resets the window.
    window[0] = "2026-11-21T11"
    assert limiter.remaining("owner-a") == 2
    assert limiter.allow("owner-a")


def test_push_rate_limit_never_drops_below_one():
    limiter = PushRateLimiter(0)
    assert limiter.allow("owner")
    assert not limiter.allow("owner")


def test_code_attempts_are_limited_per_source_and_expire():
    from relay.limits import CodeAttemptLimiter

    now = [0.0]
    limiter = CodeAttemptLimiter(2, 10.0, clock=lambda: now[0])
    assert not limiter.blocked("a")
    limiter.failure("a")
    limiter.failure("b")
    assert limiter.failures("a") == 1 and limiter.failures("b") == 1
    limiter.failure("a")
    assert limiter.blocked("a")
    assert not limiter.blocked("b")
    now[0] = 11.0
    assert not limiter.blocked("a")
    assert limiter.failures("a") == 0
    limiter.failure("a")
    limiter.success("a")
    assert limiter.failures("a") == 0
