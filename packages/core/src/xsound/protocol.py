"""Byte-level codec. Independent of Bluetooth, time, and the two UIs."""

from enum import IntEnum

REQUEST = bytes.fromhex("08 EE 00 00 00 01")
REPLY = bytes.fromhex("09 FF 00 00 01 01")
OVERHEAD = 10
MAX_FRAME = 1024


class Op(IntEnum):
    BATTERY = 0x02
    EQ = 0x05
    FIRMWARE = 0x06
    VOLUME = 0x09
    SLEEP_SET = 0x0B
    TIMER = 0x11
    EQ_SET = 0x82
    AUTO_SET = 0x8C
    PROMPTS_SET = 0x90
    PROMPTS = 0x91


def frame(command: int, payload: bytes = b"", *, header: bytes = REQUEST) -> bytes:
    length = len(payload) + OVERHEAD
    if length > MAX_FRAME:
        raise ValueError("Oversized frame")
    body = header + bytes([command]) + length.to_bytes(2, "little") + payload
    return body + bytes([sum(body) & 255])


def unpack(buffer: bytearray, *, header: bytes = REPLY) -> list[tuple[int, bytes]]:
    """Consume complete frames in place. Leave a partial tail for the next read."""
    result = []
    while len(buffer) >= 9:
        size = int.from_bytes(buffer[7:9], "little")
        if not buffer.startswith(header) or not OVERHEAD <= size <= MAX_FRAME:
            del buffer[0]
            continue
        if len(buffer) < size:
            break
        if sum(buffer[: size - 1]) & 255 != buffer[size - 1]:
            del buffer[0]
            continue
        result.append((buffer[6], bytes(buffer[9 : size - 1])))
        del buffer[:size]
    return result
