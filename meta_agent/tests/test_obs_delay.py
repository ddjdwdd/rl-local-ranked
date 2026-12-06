import pytest
from meta_agent.obs_delay import ObsDelayBuffer


def feed(buf, n):
    return [buf.push(i) for i in range(n)]


def test_zero_delay_returns_latest():
    assert feed(ObsDelayBuffer(max_delay=10, delay=0), 5) == [0, 1, 2, 3, 4]


def test_delay_returns_item_from_n_ticks_ago():
    out = feed(ObsDelayBuffer(max_delay=10, delay=3), 8)
    assert out[3:] == [0, 1, 2, 3, 4]


def test_before_enough_history_returns_oldest_available():
    out = feed(ObsDelayBuffer(max_delay=10, delay=3), 3)
    assert out == [0, 0, 0]


def test_delay_can_change_at_runtime_without_losing_history():
    b = ObsDelayBuffer(max_delay=10, delay=1)
    feed(b, 6)
    b.set_delay(4)
    assert b.push(6) == 2


def test_delay_above_capacity_is_rejected():
    with pytest.raises(ValueError):
        ObsDelayBuffer(max_delay=5, delay=6)
    b = ObsDelayBuffer(max_delay=5, delay=1)
    with pytest.raises(ValueError):
        b.set_delay(6)
