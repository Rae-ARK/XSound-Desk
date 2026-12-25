"""An in-memory speaker for previews and tests. No radio or disk access."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from .links import Link
from .protocol import REPLY, REQUEST, Op, frame, unpack
from .settings import READBACK, custom


def initial_state() -> dict[Op, bytes]:
    return {
        Op.BATTERY: bytes([82]),
        Op.FIRMWARE: bytes([24, 11, 22, 0, 3, 1]),
        Op.VOLUME: bytes([12]),
        Op.EQ: custom([3, 2, 0, -1, 0, 1, 2, 1, 0]).payload,
        Op.TIMER: bytes([255, 255, 1]),
        Op.PROMPTS: bytes([1, 1, 1, 0, 1]),
    }


@asynccontextmanager
async def simulate(state: dict[Op, bytes]) -> AsyncIterator[Link]:
    replies = asyncio.Queue()

    async def send(data):
        [(command, payload)] = unpack(bytearray(data), header=REQUEST)
        cmd = Op(command)
        if cmd in READBACK:
            if cmd == Op.AUTO_SET:
                payload = state[Op.TIMER][:2] + payload
            elif cmd == Op.SLEEP_SET:
                payload += state[Op.TIMER][2:]
            state[READBACK[cmd]] = payload
            answer = b""
        else:
            answer = state[cmd]
        reply = frame(cmd, answer, header=REPLY)
        replies.put_nowait(reply[:6])
        replies.put_nowait(reply[6:])

    yield Link(send, replies.get, settle=0)
