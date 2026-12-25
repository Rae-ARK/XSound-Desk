"""One transaction per open link. A caller owns the link until the operation finishes."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field

from .links import Link
from .models import Model
from .protocol import Op, frame, unpack
from .settings import SIZES, Change, validate, validate_change

Trace = Callable[[str], None]


@dataclass
class Status:
    values: dict[Op, bytes] = field(default_factory=dict)
    errors: dict[Op, str] = field(default_factory=dict)


async def read(link: Link, model: Model, query: Op, trace: Trace | None = None) -> bytes:
    # Only reads have a reply with data. A setter can echo an empty acknowledgment.
    if query not in SIZES or (query == Op.VOLUME and not model.volume):
        raise ValueError("Unsupported read command for this speaker.")
    buf = bytearray()
    request = frame(query)
    if trace:
        trace("TX " + request.hex(" "))
    async with asyncio.timeout(4):
        await link.send(request)
        while True:
            chunk = await link.receive()
            if not chunk:
                raise ConnectionError("Bluetooth connection closed.")
            if trace:
                trace("RX " + chunk.hex(" "))
            buf.extend(chunk)
            for cmd, data in unpack(buf):
                if cmd == query:
                    validate(model, query, data)
                    return data


async def status(link: Link, model: Model, trace: Trace | None = None) -> Status:
    queries = [Op.BATTERY, Op.FIRMWARE, Op.EQ, Op.PROMPTS, Op.TIMER]
    if model.volume:
        queries.append(Op.VOLUME)
    result = Status()
    for query in queries:
        try:
            result.values[query] = await read(link, model, query, trace)
        except (TimeoutError, ValueError) as error:
            result.errors[query] = str(error) or "No reply"
    return result


async def apply(link: Link, model: Model, change: Change, trace: Trace | None = None) -> bytes:
    """Never retry a setting automatically. Fail closed on unreadable state."""
    validate_change(model, change)
    before = await read(link, model, change.query, trace)
    if change.matches(before):
        if trace:
            trace("Already set. Skipped write.")
        return before
    data = frame(change.command, change.payload)
    if trace:
        trace("TX " + data.hex(" "))
    try:
        async with asyncio.timeout(4):
            await link.send(data)
        await asyncio.sleep(link.settle)
        after = await read(link, model, change.query, trace)
        if not change.matches(after):
            raise ValueError("Readback differs from the request.")
    except Exception as error:
        detail = str(error) or type(error).__name__
        raise RuntimeError(f"Unconfirmed change. {detail} Read status before retrying.") from error
    return after
