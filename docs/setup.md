[XSound Desk](../README.md) / Setup

# Connect a speaker

Use the [launch commands](../README.md#try-it-without-a-speaker) from the extracted repository root. The first launch installs locked dependencies. The CLI package leaves out Qt. The desktop needs a graphical session and a platform with PySide6 wheels.

For repeated terminal use, activate the workspace once. All examples below and in the [control reference](controls.md) assume these entry points are on your path.

```sh
uv sync --locked --all-packages --no-dev
# Linux or macOS
source .venv/bin/activate
# Windows PowerShell uses .venv\Scripts\Activate.ps1 instead
```

Start the speaker and disconnect its control session in the phone app. Leave your regular audio connection alone. Changing models in the desktop always returns to Demo. You must read a live device before its controls become available.

## Bluetooth Low Energy

For the **Plus 2**, choose **BLE**, click **Scan**, select the ID and click **Read status**. Grant the app or terminal Bluetooth permission if prompted. On Linux, BlueZ and a working D-Bus session are required.

```sh
xsound scan
xsound --device "YOUR-BLE-ID" status
```

Use the identifier returned by scan, which may be a UUID on macOS. The scanner looks for a name containing `XSound Plus 2`. Read-only `xsound status` can choose a single match automatically. The CLI requires an explicit ID for a live change. If no advertisement appears, close the mobile app, wake the speaker and retry. On Linux you can also try Classic.

## Bluetooth Classic

For the **Go** or **Plus 2**, pair the speaker in Linux first. Select the matching model and **Linux Classic**. Enter the paired MAC and click **Read status**. A Classic address goes directly to the selected channel. Check the model and address yourself.

```sh
bluetoothctl devices Paired
xsound --model go --classic AA:BB:CC:DD:EE:FF status
xsound --model plus2 --classic AA:BB:CC:DD:EE:FF status
```

Some Python builds omit the Bluetooth socket constants. Check the interpreter in the workspace.

```sh
python -c "import socket; print(socket.AF_BLUETOOTH, socket.BTPROTO_RFCOMM)"
```

If this raises an attribute error, use a Linux distribution Python with Bluetooth support. For example, if `/usr/bin/python3` is 3.11 or newer and passes the check, rebuild the environment with `uv sync --locked --all-packages --python /usr/bin/python3`. Relaunch using the entry points from that environment. A refused connection can also mean another controller is active. Wait a few seconds before reconnecting.

## First-use check

1. Read status twice. Save the existing preset or all nine custom gains and the prompt flags. Close the controller before comparing with the mobile app.
2. At a comfortable playback level, change one familiar setting and read it back. A custom EQ write may replace the speaker’s previous curve.
3. Reconnect the official app separately to check the result. Restore the saved state and verify it again.

The desktop enables only controls with readable state. The CLI returns a nonzero exit code on a partial read. If a write is unconfirmed, read status before trying again. The device might already have changed. A timer can tick between a write and its verification.

Use `--trace` before a CLI command to inspect TX frames and RX chunks. Remove Bluetooth addresses and other identifying details before sharing logs.
