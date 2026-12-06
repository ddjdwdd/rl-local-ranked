MAX_FRAME = 2**16 - 1


def pack_frame(data: bytes) -> bytes:
    if len(data) > MAX_FRAME:
        raise ValueError("frame too large for 16-bit length prefix")
    return len(data).to_bytes(2, "big") + data


class FrameReader:
    """Incremental reader for RLBot v5 frames (16-bit big-endian length + payload)."""

    def __init__(self):
        self._buf = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        self._buf += chunk
        out = []
        while len(self._buf) >= 2:
            n = int.from_bytes(self._buf[:2], "big")
            if len(self._buf) < 2 + n:
                break
            out.append(bytes(self._buf[2:2 + n]))
            del self._buf[:2 + n]
        return out
