import asyncio
from unittest.mock import AsyncMock

import pytest

from xsound import services
from xsound import settings as s
from xsound.demo import initial_state, simulate
from xsound.links import Link
from xsound.models import GO, PLUS2
from xsound.protocol import REPLY, Op, frame


@pytest.mark.parametrize("model", [GO, PLUS2])
def test_transactions(model):
    async def test():
        state = initial_state()
        async with simulate(state) as link:
            snapshot = await services.status(link, model)
            assert not snapshot.errors
            assert (Op.VOLUME in snapshot.values) == model.volume
            for change in [
                s.preset(model, "jazz"),
                s.custom([-2] * 9),
                s.sleep_timer("1:30"),
                s.auto_off(False),
                s.prompts([0, 1, 0, 1, 1]),
            ]:
                assert change.matches(await services.apply(link, model, change))
            assert state[Op.TIMER] == bytes([1, 30, 0])
            await services.apply(link, model, s.sleep_timer("off"))
            assert state[Op.TIMER] == bytes([255, 255, 0])

    asyncio.run(test())


def test_redundant_write_skipped():
    link = Link(AsyncMock(), AsyncMock(return_value=frame(Op.TIMER, b"\xff\xff\x01", header=REPLY)))
    asyncio.run(services.apply(link, GO, s.auto_off(True)))
    link.send.assert_awaited_once_with(frame(Op.TIMER))


@pytest.mark.parametrize("problem", [TimeoutError(), b"", frame(Op.EQ, bytes(3), header=REPLY)])
def test_unreadable_preflight_prevents_writes(problem):
    link = Link(AsyncMock(), AsyncMock(side_effect=[problem]))
    with pytest.raises((TimeoutError, ConnectionError, ValueError)):
        asyncio.run(services.apply(link, GO, s.preset(GO, "rock")))
    link.send.assert_awaited_once_with(frame(Op.EQ))


@pytest.mark.parametrize("problem", [TimeoutError(), b"", frame(Op.EQ, bytes(10), header=REPLY)])
def test_no_retries_after_ambiguous_write(problem):
    old = frame(Op.EQ, bytes([1]) + bytes(9), header=REPLY)
    ack = frame(Op.EQ_SET, header=REPLY)
    link = Link(AsyncMock(), AsyncMock(side_effect=[old, ack, problem]), 0)
    with pytest.raises(RuntimeError, match="Unconfirmed"):
        asyncio.run(services.apply(link, PLUS2, s.preset(PLUS2, "jazz")))
    assert [call.args[0][6] for call in link.send.await_args_list] == [5, 130, 5]


def test_invalid_profile_change_rejected_before_io():
    link = Link(AsyncMock(), AsyncMock())
    with pytest.raises(ValueError):
        asyncio.run(services.apply(link, GO, s.preset(PLUS2, "xbass-off")))
    link.send.assert_not_called()


def test_partial_status_after_missing_battery(monkeypatch):
    async def test():
        async with simulate(initial_state()) as link:
            original = link.send

            async def unreliable(data):
                if data[6] == Op.BATTERY:
                    raise TimeoutError
                await original(data)

            monkeypatch.setattr(link, "send", unreliable)
            result = await services.status(link, GO)
            assert result.errors == {Op.BATTERY: "No reply"}
            assert Op.EQ in result.values

    asyncio.run(test())


@pytest.mark.parametrize("command", [Op.EQ_SET, Op.VOLUME, 0x7C])
def test_read_rejects_non_queries(command):
    link = Link(AsyncMock(), AsyncMock())
    with pytest.raises(ValueError, match="Unsupported"):
        asyncio.run(services.read(link, GO, command))
    link.send.assert_not_called()
