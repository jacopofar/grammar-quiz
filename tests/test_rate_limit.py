from backend.rate_limit import RateLimiter


def test_limiter_allows_limit_then_expires():
    now = 100.0

    def clock():
        return now

    limiter = RateLimiter(clock=clock)

    assert limiter.acquire('client', 3, 60) == 0
    assert limiter.acquire('client', 3, 60) == 0
    assert limiter.acquire('client', 3, 60) == 0
    assert limiter.acquire('client', 3, 60) == 60

    now = 160.0
    assert limiter.acquire('client', 3, 60) == 0


def test_recorded_events_report_retry_after_and_clear():
    now = 0.0

    def clock():
        return now

    limiter = RateLimiter(clock=clock)
    limiter.record('client', 10)
    limiter.record('client', 10)

    assert limiter.retry_after('client', 2, 10) == 10
    now = 4.0
    assert limiter.retry_after('client', 2, 10) == 6
    now = 10.0
    assert limiter.retry_after('client', 2, 10) == 0

    limiter.record('client', 10)
    limiter.clear()
    assert limiter.retry_after('client', 1, 10) == 0
