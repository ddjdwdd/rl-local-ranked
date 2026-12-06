import numpy as np


def softmax_t(logits, temperature: float = 1.0) -> np.ndarray:
    if temperature <= 0:
        raise ValueError("temperature must be > 0")
    x = np.asarray(logits, dtype=np.float64) / temperature
    x = x - x.max()
    e = np.exp(x)
    return e / e.sum()


def temper_probs(probs, temperature: float = 1.0) -> np.ndarray:
    """Temperature-scale a probability vector (equivalent to softmax(log p / T))."""
    return softmax_t(np.log(np.clip(np.asarray(probs, dtype=np.float64), 1e-12, None)), temperature)


def sample_index(probs, rng: np.random.Generator) -> int:
    p = np.asarray(probs, dtype=np.float64)
    return int(rng.choice(len(p), p=p / p.sum()))
