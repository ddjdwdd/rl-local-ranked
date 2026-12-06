import pytest
from meta_agent.framing import pack_frame, FrameReader


def test_pack_prefixes_16bit_big_endian_length():
    assert pack_frame(b"abc") == b"\x00\x03abc"


def test_pack_rejects_oversize():
    with pytest.raises(ValueError):
        pack_frame(b"x" * 65536)


def test_reader_reassembles_across_chunks():
    r = FrameReader()
    data = pack_frame(b"hello") + pack_frame(b"w")
    out = []
    for i in range(len(data)):
        out += r.feed(data[i:i + 1])
    assert out == [b"hello", b"w"]


def test_reader_handles_multiple_frames_in_one_chunk():
    r = FrameReader()
    assert r.feed(pack_frame(b"a") + pack_frame(b"bb")) == [b"a", b"bb"]
