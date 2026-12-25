import pytest

from xsound import settings as s
from xsound.models import GO, PLUS2
from xsound.protocol import Op, frame, unpack

# Independent byte examples, including the battery capture referenced in docs/protocol.md.
BATTERY = bytes.fromhex("09 ff 00 00 01 01 02 0b 00 64 7b")


def test_battery_query_and_flat_eq():
    assert frame(Op.BATTERY) == bytes.fromhex("08 ee 00 00 00 01 02 0a 00 03")
    change = s.custom([0] * 9)
    assert frame(change.command, change.payload) == bytes.fromhex(
        "08 ee 00 00 00 01 82 14 00 fe 08 08 08 08 08 08 08 08 08 d3"
    )


@pytest.mark.parametrize("i", range(len(BATTERY) + 1))
def test_every_split(i):
    acc = bytearray(BATTERY[:i])
    first = unpack(acc)
    acc.extend(BATTERY[i:])
    assert first + unpack(acc) == [(Op.BATTERY, b"\x64")]
    assert not acc


def test_resync_and_skip_host_frames():
    damaged = BATTERY[:-1] + b"\x00"
    oversized = BATTERY[:7] + b"\xff\xff"
    ack = bytes.fromhex("09 ff 00 00 01 01 82 0a 00 96")
    buf = bytearray(frame(Op.EQ) + damaged + oversized + ack + BATTERY + BATTERY[:5])
    assert unpack(buf) == [(Op.EQ_SET, b""), (Op.BATTERY, b"\x64")]
    assert buf == BATTERY[:5]


@pytest.mark.parametrize("gain", range(-8, 9))
def test_every_gain_in_every_slot(gain):
    for index, hz in enumerate(s.BANDS):
        curve = [0] * 9
        curve[index] = gain
        change = s.custom(curve)
        packet = frame(change.command, change.payload)
        assert len(packet) == 20 and packet[9] == 254
        assert packet[10 + index] == gain + 8
        assert packet[-1] == 0xD3 + gain
        assert f"{hz}Hz {gain:+d}dB" in s.describe(GO, Op.EQ, change.payload)


def test_models_diverge():
    assert (GO.channel, PLUS2.channel) == (10, 3)
    assert s.preset(PLUS2, "MaxSound Traditional") == s.preset(GO, "Classical")
    assert s.preset(PLUS2, "xbass-off").payload == bytes(10)
    with pytest.raises(ValueError):
        s.preset(GO, "xbass-off")
    assert s.describe(GO, Op.EQ, bytes(10)) == "Unknown preset 0"
    assert s.describe(PLUS2, Op.VOLUME, b"\x1f") == "31/31"


@pytest.mark.parametrize(
    ("fn", "bad"),
    [
        (s.sleep_timer, "1:60"),
        (s.sleep_timer, "0:00"),
        (s.sleep_timer, "24:00"),
        (s.custom, [0] * 8),
        (s.custom, [0] * 10),
        (s.custom, [9] * 9),
        (s.custom, [-9] * 9),
        (s.custom, [0.2] * 9),
        (s.prompts, [0] * 4),
        (s.prompts, [2] * 5),
    ],
)
def test_bad_input(fn, bad):
    with pytest.raises(ValueError):
        fn(bad)


@pytest.mark.parametrize(
    ("op", "data"),
    [
        (Op.EQ, bytes([254, 17]) + bytes(8)),
        (Op.EQ, bytes(9)),
        (Op.PROMPTS, bytes([0, 0, 0, 0, 8])),
        (Op.TIMER, b"\xff\x33\x01"),
        (Op.TIMER, b"\x01\x23\x02"),
        (Op.BATTERY, b"\x65"),
        (Op.VOLUME, b"\x20"),
        (Op.FIRMWARE, bytes(3)),
    ],
)
def test_reject_bad_state(op, data):
    with pytest.raises(ValueError):
        s.describe(PLUS2, op, data)
