"""Bluetooth adapters. A link owns one connection and yields raw byte chunks."""

import asyncio
import re
import socket
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass

from .models import Model

SERVICE = "21963523-0000-1000-8000-00805f9b34fb"
WRITE = "00007777-0000-1000-8000-00805f9b34fb"
NOTIFY = "00008888-0000-1000-8000-00805f9b34fb"


@dataclass
class Link:
    send: Callable[[bytes], Awaitable[None]]
    receive: Callable[[], Awaitable[bytes]]
    settle: float = 0.35


async def scan():
    from bleak import BleakScanner

    results = await BleakScanner.discover(timeout=6, return_adv=True)
    return [
        (dev, adv.local_name or dev.name or "")
        for dev, adv in results.values()
        if "xsound plus 2" in (adv.local_name or dev.name or "").casefold()
    ]


@asynccontextmanager
async def bluetooth(
    model: Model, *, classic: str | None = None, device: str | None = None
) -> AsyncIterator[Link]:
    if classic is not None:
        if device is not None:
            raise ValueError("Choose only one Bluetooth transport.")
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", classic):
            raise ValueError("Enter the paired speaker MAC, for example AA:BB:CC:DD:EE:FF.")
        if not sys.platform.startswith("linux") or not hasattr(socket, "AF_BLUETOOTH"):
            raise RuntimeError(
                "Classic needs Linux and Python with AF_BLUETOOTH. See docs/setup.md."
            )
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM) as sock:
            sock.settimeout(8)
            await asyncio.to_thread(sock.connect, (classic, model.channel))
            sock.settimeout(3)

            async def send(data):
                await asyncio.to_thread(sock.sendall, data)

            async def receive():
                return await asyncio.to_thread(sock.recv, 1024)

            await asyncio.sleep(0.55)
            yield Link(send, receive)
        return

    if not model.ble:
        raise ValueError("XSound Go needs a paired Classic address on Linux.")
    from bleak import BleakClient

    found = await scan()
    if device:
        found = [(d, name) for d, name in found if d.address.casefold() == device.casefold()]
    if len(found) != 1:
        raise RuntimeError(
            f"Found {len(found)} matching Plus 2 speakers. Close the phone app and select one BLE ID."
        )
    selected, _ = found[0]
    inbox = asyncio.Queue(maxsize=128)

    def notify(_, data):
        if inbox.full():
            inbox.get_nowait()
        inbox.put_nowait(bytes(data))

    async with BleakClient(selected, timeout=12) as client:
        service = client.services.get_service(SERVICE)
        if (
            not service
            or not service.get_characteristic(WRITE)
            or not service.get_characteristic(NOTIFY)
        ):
            raise RuntimeError("Missing Plus 2 control service or characteristics.")
        await client.start_notify(NOTIFY, notify)

        async def write(data):
            await client.write_gatt_char(WRITE, data, response=False)

        await asyncio.sleep(0.55)
        yield Link(write, inbox.get)
