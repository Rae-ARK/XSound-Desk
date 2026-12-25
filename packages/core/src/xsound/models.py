"""Only differences that are supported by device evidence belong here."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str
    channel: int
    presets: tuple[str | None, ...]  # index on the wire, None means unverified
    ble: bool = False
    volume: bool = False

    def preset_name(self, number: int) -> str:
        if 0 <= number < len(self.presets) and self.presets[number]:
            return str(self.presets[number])
        return f"Unknown preset {number}"


GO = Model("XSound Go", 10, (None, "XBass", "Audiobook", "Classical", "Rock", "Jazz"))
PLUS2 = Model(
    "XSound Plus 2",
    3,
    ("XBass Off", "XBass", "Audiobook", "MaxSound Traditional", "Rock", "Jazz"),
    ble=True,
    volume=True,
)
MODELS = {"go": GO, "plus2": PLUS2}
