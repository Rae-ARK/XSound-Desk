import asyncio
import socket
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import bleak
import pytest

from xsound.links import NOTIFY, SERVICE, WRITE, bluetooth
from xsound.models import GO, PLUS2
from xsound.protocol import REPLY, Op, frame
from xsound.services import read


@pytest.mark.parametrize(("model", "channel"), [(GO, 10), (PLUS2, 3)])
def test_rfcomm_socket(model, channel):
    address = "00:11:22:33:44:55"
    sock = MagicMock()
    sock.__enter__.return_value = sock
    sock.recv.return_value = frame(Op.BATTERY, b"\x64", header=REPLY)

    async def use():
        # Windows asyncio needs the real socket.socket type for its wakeup pipe.
        adapter = SimpleNamespace(
            AF_BLUETOOTH=31,
            BTPROTO_RFCOMM=3,
            SOCK_STREAM=socket.SOCK_STREAM,
            socket=MagicMock(return_value=sock),
        )
        with (
            patch("xsound.links.sys", SimpleNamespace(platform="linux")),
            patch("xsound.links.socket", adapter),
        ):
            assert isinstance(socket.socket, type)
            async with bluetooth(model, classic=address) as link:
                assert await read(link, model, Op.BATTERY) == b"\x64"
        adapter.socket.assert_called_once_with(31, socket.SOCK_STREAM, 3)
        sock.connect.assert_called_once_with((address, channel))
        sock.sendall.assert_called_once_with(frame(Op.BATTERY))
        sock.__exit__.assert_called_once()

    asyncio.run(use())


def test_ble_subscription_before_write_and_explicit_target():
    found = {
        key: (SimpleNamespace(address=key), SimpleNamespace(local_name="LE_Tribit XSound Plus 2"))
        for key in ["first", "second"]
    }
    client = MagicMock()
    client.__aenter__.return_value = client
    client.start_notify = AsyncMock()

    async def respond(uuid, packet, *, response):
        assert uuid == WRITE and not response
        assert packet == frame(Op.BATTERY)
        characteristic, cb = client.start_notify.await_args.args
        assert characteristic == NOTIFY
        cb(None, frame(Op.BATTERY, b"\x32", header=REPLY))

    client.write_gatt_char = respond

    async def use():
        with pytest.raises(RuntimeError, match="2 matching"):
            async with bluetooth(PLUS2):
                pytest.fail("Ambiguous target")
        async with bluetooth(PLUS2, device="SECOND") as link:
            assert await read(link, PLUS2, Op.BATTERY) == b"\x32"

    with (
        patch.object(bleak.BleakScanner, "discover", AsyncMock(return_value=found)),
        patch.object(bleak, "BleakClient", return_value=client) as connect,
        patch("xsound.links.asyncio.sleep", AsyncMock()),
    ):
        asyncio.run(use())
    connect.assert_called_once_with(found["second"][0], timeout=12)
    client.services.get_service.assert_called_once_with(SERVICE)
    client.__aexit__.assert_awaited_once()
