from engine.limits import WindowLimit


def test_new_addresses_do_not_evict_live_rate_buckets():
    now = 0
    limit = WindowLimit(60, capacity=2, clock=lambda: now)
    assert limit.take("first", 1)
    assert limit.take("second", 1)
    assert not limit.take("third", 1)
    assert not limit.take("first", 1)
    assert len(limit.buckets) == 2
    now = 60
    assert limit.take("third", 1)
    assert "first" not in limit.buckets
