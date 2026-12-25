"""Optional offline cross-check against exactly two reference files."""

import ast
import hashlib
import zipfile
from pathlib import Path

from xsound.models import GO, PLUS2
from xsound.protocol import REQUEST, Op, frame
from xsound.settings import BANDS, CUSTOM, custom

APK_SHA = "3c3a52fd075e9fe04eac4f9c19c307f126162f7b2c5cb7415ca183c270f5f983"
GO_SHA = "2155380f995fa5ad1ec73d9eec8b19f3d37806ef4113142c2bca39487c839c45"


def literal(dex: bytes, base: int, offset: int) -> int:
    # Dalvik const/16 is two 16-bit code units. The offset counts units.
    pos = base + offset * 2
    if dex[pos] != 0x13:
        raise ValueError("Expected a const/16 instruction.")
    return int.from_bytes(dex[pos + 2 : pos + 4], "little")


def go_values(source: Path) -> list[int]:
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != GO_SHA:
        raise ValueError("Expected ritiek's tribit.py at df3b0a9 with LF endings.")
    tree = ast.parse(raw)
    constants = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in {"CMD_SET_EQ", "EQ_CUSTOM", "EQ_BANDS", "RFCOMM_CHANNEL"}
    }
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    builder = functions["packet"]
    header = next(n for n in ast.walk(builder) if isinstance(n, ast.List))
    cost = next(
        n.left.value
        for n in ast.walk(builder)
        if isinstance(n, ast.BinOp)
        and isinstance(n.op, ast.Add)
        and isinstance(n.left, ast.Constant)
    )
    bias = next(
        n.right.value
        for n in ast.walk(functions["set_eq_custom"])
        if isinstance(n, ast.BinOp) and isinstance(n.right, ast.Constant)
    )
    if constants["RFCOMM_CHANNEL"] != GO.channel:
        raise ValueError("Go channel disagrees with reference.")
    return [
        constants["CMD_SET_EQ"],
        constants["EQ_CUSTOM"],
        len(constants["EQ_BANDS"]),
        bias,
        *[ast.literal_eval(v) for v in header.elts[:2]],
        cost,
    ]


def audit(apk: Path, source: Path | None) -> None:
    with apk.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != APK_SHA:
            raise ValueError("Different APK. These offsets require the documented 5.1.0 build.")
        file.seek(0)
        with zipfile.ZipFile(file) as z:
            core, ui = z.read("classes.dex"), z.read("classes3.dex")
    old = go_values(source) if source else [130, 254, 9, 8, 8, 238, 10]
    now = [
        literal(core, 0x3E9300, 0x3E),
        literal(ui, 0x4AF4A8, 0x21),
        literal(ui, 0x237EC4, 3),
        literal(ui, 0x237EC4, 0x23),
        *[literal(core, 0x3E922C, pc) for pc in (0, 6, 0x20)],
    ]
    ours = [
        int(Op.EQ_SET),
        CUSTOM,
        len(BANDS),
        custom([0] * 9).payload[1],
        *REQUEST[:2],
        len(frame(Op.EQ)),
    ]
    fields = [
        "EQ write",
        "Custom ID",
        "Band count",
        "Gain bias",
        "Header byte 0",
        "Header byte 1",
        "Overhead",
    ]
    print("Go reference from", source or "embedded values (use --go for direct comparison)")
    print("Field                Go    APK   Desk")
    for label, a, b, c in zip(fields, old, now, ours, strict=True):
        print(f"{label:16} {a:6d} {b:6d} {c:6d}")
    if old != now or now != ours:
        raise ValueError("Reference mismatch.")
    print(f"Separate transport profiles • Go channel {GO.channel}, Plus 2 channel {PLUS2.channel}")
