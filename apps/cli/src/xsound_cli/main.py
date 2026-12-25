"""Command-line client. A setting without --apply is always an offline preview."""

import argparse
import asyncio
import sys
from pathlib import Path

from xsound import services, settings
from xsound.demo import initial_state, simulate
from xsound.links import bluetooth, scan
from xsound.models import MODELS
from xsound.protocol import frame

from .audit import audit


def parser():
    p = argparse.ArgumentParser(prog="xsound", description=__doc__, allow_abbrev=False)
    p.add_argument("--model", choices=MODELS, default="plus2", help="default plus2")
    target = p.add_mutually_exclusive_group()
    target.add_argument("--classic", metavar="MAC", help="Linux paired speaker address")
    target.add_argument("--device", metavar="ID", help="Plus 2 BLE identifier from scan")
    target.add_argument("--demo", action="store_true", help="use a simulated speaker")
    p.add_argument("--apply", action="store_true", help="commit one change and check the result")
    p.add_argument("--trace", action="store_true", help="show TX frames and RX chunks")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("scan", help="list nearby Plus 2 BLE advertisements")
    sub.add_parser("status", help="read device state")
    sub.add_parser("demo", help="offline sample status")
    check = sub.add_parser(
        "audit", help="compare the documented 5.1.0 APK with Go reference values"
    )
    check.add_argument("apk", type=Path)
    check.add_argument("--go", type=Path, help="path to pinned tribit.py")
    eq = sub.add_parser("eq", help="preset name or custom followed by nine dB gains")
    eq.add_argument("mode", help="e.g. rock, xbass, custom")
    eq.add_argument("gains", type=int, nargs="*", help=f"-8 to 8 in order {settings.BANDS} Hz")
    sub.add_parser("voice", help="on/off or five 0/1 flags").add_argument(
        "flags", nargs="+", help=", ".join(settings.PROMPTS)
    )
    sub.add_parser("sleep", help="countdown or off").add_argument("duration", help="H:MM or off")
    sub.add_parser("autooff", help="idle shutdown").add_argument("state", choices=["on", "off"])
    return p


def change(args):
    if args.command == "eq":
        if args.mode == "custom":
            return settings.custom(args.gains)
        if args.gains:
            raise ValueError("Only custom EQ accepts gains.")
        return settings.preset(MODELS[args.model], args.mode)
    if args.command == "voice":
        if args.flags in (["on"], ["off"]):
            return settings.prompts([int(args.flags == ["on"])] * 5)
        return settings.prompts([int(x) for x in args.flags])
    if args.command == "sleep":
        return settings.sleep_timer(args.duration)
    if args.command == "autooff":
        return settings.auto_off(args.state == "on")
    return None


async def run(args):
    model = MODELS[args.model]
    if args.command == "scan":
        if not model.ble or args.classic is not None or args.device is not None or args.demo:
            raise ValueError("Use xsound scan for live Plus 2 BLE discovery.")
        found = await scan()
        for dev, name in found:
            print(dev.address, name)
        if not found:
            raise RuntimeError("No Plus 2 found. Wake the speaker and close the phone controller.")
        return 0
    demo = args.demo or args.command == "demo"
    setting = change(args)
    if setting:
        print(model.name, "• preview", frame(setting.command, setting.payload).hex(" "))
        if not args.apply:
            print("Offline only. Place --apply before the command to commit.")
            return 0
        if not demo and not (args.classic or args.device):
            raise ValueError("For a live write specify --device ID or --classic MAC.")
    if demo:
        print("SIMULATED •", model.name)
    trace = print if args.trace else None
    connection = (
        simulate(initial_state())
        if demo
        else bluetooth(model, classic=args.classic, device=args.device)
    )
    async with connection as link:
        if setting:
            value = await services.apply(link, model, setting, trace)
            print("Confirmed", settings.describe(model, setting.query, value))
            return 0
        snapshot = await services.status(link, model, trace)
        for cmd, value in snapshot.values.items():
            print(f"{cmd.name:10} {settings.describe(model, cmd, value)}")
        for cmd, error in snapshot.errors.items():
            print(cmd.name, error, file=sys.stderr)
        return int(bool(snapshot.errors))


def main():
    p = parser()
    args = p.parse_args()
    if args.command in ("demo", "audit", "scan", "status") and args.apply:
        p.error("--apply is only for setting changes")
    if args.command in ("demo", "audit") and (args.classic is not None or args.device is not None):
        p.error("Offline commands take no device address")
    try:
        if args.command == "audit":
            audit(args.apk, args.go)
            return 0
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("Cancelled. Check status before repeating a write.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(str(exc) or type(exc).__name__, file=sys.stderr)
        return 1
