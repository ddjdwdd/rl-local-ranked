import math
import numpy as np
import pytest
from meta_agent.softmax import softmax_t, temper_probs, sample_index


def test_t1_matches_standard_softmax():
    x = np.array([1.0, 2.0, 3.0])
    e = np.exp(x - x.max())
    assert np.allclose(softmax_t(x, 1.0), e / e.sum())


def test_low_temperature_approaches_argmax():
    p = softmax_t(np.array([1.0, 2.0, 3.0]), 0.05)
    assert p[2] > 0.999


def test_high_temperature_approaches_uniform():
    p = softmax_t(np.array([1.0, 2.0, 3.0]), 1000.0)
    assert np.allclose(p, 1 / 3, atol=1e-2)


def test_large_logits_do_not_overflow():
    p = softmax_t(np.array([1000.0, 999.0]), 1.0)
    assert math.isclose(p.sum(), 1.0) and np.all(np.isfinite(p))


@pytest.mark.parametrize("t", [0.0, -1.0])
def test_nonpositive_temperature_rejected(t):
    with pytest.raises(ValueError):
        softmax_t(np.array([1.0, 2.0]), t)


def test_temper_probs_equals_softmax_of_log_probs():
    p = np.array([0.7, 0.2, 0.1])
    assert np.allclose(temper_probs(p, 2.0), softmax_t(np.log(p), 2.0))


def test_sample_is_deterministic_for_seed():
    p = np.array([0.1, 0.2, 0.7])
    a = [sample_index(p, np.random.default_rng(3)) for _ in range(5)]
    b = [sample_index(p, np.random.default_rng(3)) for _ in range(5)]
    assert a == b
