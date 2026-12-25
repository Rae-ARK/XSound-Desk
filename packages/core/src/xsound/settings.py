"""Convert user units into bounded changes and interpret speaker state."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .models import Model
from .protocol import Op

BANDS = (80, 150, 300, 600, 1200, 2500, 5000, 9000, 13000)
PROMPTS = ("Power", "Pairing", "Low battery", "Max volume", "Stereo pairing")
CUSTOM = 254
OFF = b"\xff\xff"
SIZES = {Op.EQ: 10, Op.TIMER: 3, Op.BATTERY: 1, Op.PROMPTS: 5, Op.FIRMWARE: 6, Op.VOLUME: 1}
READBACK = {
    Op.EQ_SET: Op.EQ,
    Op.AUTO_SET: Op.TIMER,
    Op.SLEEP_SET: Op.TIMER,
    Op.PROMPTS_SET: Op.PROMPTS,
}


@dataclass(frozen=True)
class Change:
    command: Op
    payload: bytes

    @property
    def query(self) -> Op:
        return READBACK[self.command]

    def matches(self, reply: bytes) -> bool:
        # The timer and idle policy are separate writes sharing one read.
        if self.command == Op.AUTO_SET:
            return reply[2:] == self.payload
        if self.command == Op.SLEEP_SET:
            return reply[:2] == self.payload
        if self.command == Op.EQ_SET and self.payload[0] != CUSTOM:
            return reply[:1] == self.payload[:1]
        return reply == self.payload


def preset(model: Model, name: str) -> Change:
    if name.casefold() == "maxsound":
        name = "MaxSound Traditional"
    for index, label in enumerate(model.presets):
        if label and name.casefold().replace("-", " ") == label.casefold():
            return Change(Op.EQ_SET, bytes([index]) + bytes(9))
    names = ", ".join(x for x in model.presets if x)
    raise ValueError(f"Choose a preset for {model.name} from {names}")


def custom(gains: Sequence[int]) -> Change:
    if len(gains) != 9 or any(type(g) is not int or not -8 <= g <= 8 for g in gains):
        raise ValueError("Provide nine whole numbers from -8 to +8 dB.")
    return Change(Op.EQ_SET, bytes([CUSTOM]) + bytes(g + 8 for g in gains))


def prompts(flags: Sequence[int]) -> Change:
    if len(flags) != 5 or any(x not in (0, 1) for x in flags):
        raise ValueError("Expected five 0/1 flags in order " + ", ".join(PROMPTS))
    return Change(Op.PROMPTS_SET, bytes(flags))


def sleep_timer(value: str) -> Change:
    if value == "off":
        return Change(Op.SLEEP_SET, OFF)
    if not re.fullmatch(r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Use a duration from 0:01 to 23:59 or off.")
    h, m = map(int, value.split(":"))
    if not h and not m:
        raise ValueError("Use off to cancel the sleep timer.")
    return Change(Op.SLEEP_SET, bytes([h, m]))


def auto_off(enabled: bool) -> Change:
    return Change(Op.AUTO_SET, bytes([int(enabled)]))


def validate(model: Model, cmd: Op, data: bytes) -> None:
    if len(data) != SIZES[cmd]:
        raise ValueError(f"{cmd.name} reply has {len(data)} bytes, expected {SIZES[cmd]}.")
    if cmd == Op.BATTERY and data[0] > 100:
        raise ValueError("Battery outside 0–100%.")
    if cmd == Op.VOLUME and (not model.volume or data[0] > 31):
        raise ValueError("Unexpected volume.")
    if cmd == Op.EQ and data[0] == CUSTOM and max(data[1:]) > 16:
        raise ValueError("Custom EQ outside the supported range.")
    if cmd == Op.PROMPTS and max(data) > 1:
        raise ValueError("Unexpected prompt flags.")
    if cmd == Op.TIMER and (data[2] > 1 or (data[:2] != OFF and (data[0] > 23 or data[1] > 59))):
        raise ValueError("Unexpected timer or idle setting.")


def validate_change(model: Model, change: Change) -> None:
    """Check even callers that constructed Change directly."""
    cmd, payload = change.command, change.payload
    if cmd not in READBACK:
        raise ValueError("Unknown write command.")
    if cmd == Op.AUTO_SET:
        validate(model, Op.TIMER, OFF + payload)
    elif cmd == Op.SLEEP_SET:
        validate(model, Op.TIMER, payload + b"\0")
        if payload == bytes(2):
            raise ValueError("Use off to cancel the sleep timer.")
    else:
        validate(model, change.query, payload)
        if cmd == Op.EQ_SET and payload[0] != CUSTOM:
            if change != preset(model, model.preset_name(payload[0])):
                raise ValueError("Unexpected preset padding.")


def timer_text(data: bytes) -> str:
    return "off" if data[:2] == OFF else f"{data[0]}:{data[1]:02}"


def describe(model: Model, cmd: Op, data: bytes) -> str:
    validate(model, cmd, data)
    if cmd == Op.EQ:
        if data[0] != CUSTOM:
            return model.preset_name(data[0])
        return "Custom  " + "  ".join(
            f"{hz}Hz {v - 8:+d}dB" for hz, v in zip(BANDS, data[1:], strict=True)
        )
    if cmd == Op.FIRMWARE:
        return "v" + ".".join(map(str, data[3:]))
    if cmd == Op.BATTERY:
        return f"{data[0]}%"
    if cmd == Op.VOLUME:
        return f"{data[0]}/31"
    if cmd == Op.TIMER:
        return f"Sleep {timer_text(data)}   Auto-off {('off', 'on')[data[2]]}"
    return "  ".join(f"{label}={('off', 'on')[v]}" for label, v in zip(PROMPTS, data, strict=True))
