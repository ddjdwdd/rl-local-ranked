from collections import deque


class ObsDelayBuffer:
    """Ring buffer returning the item pushed `delay` ticks ago (oldest available until warm)."""

    def __init__(self, max_delay: int, delay: int = 0):
        if delay > max_delay or delay < 0:
            raise ValueError("delay must be within 0..max_delay")
        self.max_delay = max_delay
        self.delay = delay
        self._buf = deque(maxlen=max_delay + 1)

    def set_delay(self, delay: int) -> None:
        if delay > self.max_delay or delay < 0:
            raise ValueError("delay must be within 0..max_delay")
        self.delay = delay

    def push(self, item):
        self._buf.append(item)
        return self._buf[max(0, len(self._buf) - 1 - self.delay)]
