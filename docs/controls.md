[XSound Desk](../README.md) / Controls

# Control reference

Use the [activated environment](setup.md). The desktop and CLI call the same services. The model defaults to `plus2` in the CLI. Place global flags before the command.

| Mode | Behavior |
| --- | --- |
| Desktop Demo | Each model has independent in-memory state until exit. |
| Desktop live | Select a target and read status. Editing a field creates a draft. Click the corresponding action to send. A full refresh discards drafts. |
| CLI preview | A setting command without `--apply` prints its bytes without opening Bluetooth. |
| CLI simulation | Add `--demo --apply` to exercise one transaction with fresh sample state. |
| CLI live | Choose the model and [device identifier](setup.md) and include `--apply` for a change. |

## Equalizer

| Model | Available preset names |
| --- | --- |
| Both | XBass, Audiobook, Rock, Jazz |
| Go only | Classical |
| Plus 2 only | XBass Off, MaxSound Traditional |

Names are case-insensitive. Quote spaces or replace them with hyphens. Select **Custom** to edit individual bands. **Flatten** puts the custom draft at zero dB. Built-in presets supply a name without individual gains.

```sh
xsound --model go eq classical
xsound eq maxsound-traditional
xsound eq custom -3 -2 -1 0 1 2 1 0 0
xsound --demo --apply eq jazz
```

The nine whole-number gains range from −8 to +8 dB. In order, the bands are 80, 150, 300, 600, 1200, 2500, 5000, 9000 and 13000 Hz. The custom example cuts bass and lifts the middle frequencies slightly.

## Prompts and power

```sh
xsound voice 1 1 1 0 1
xsound voice on
xsound sleep 1:30
xsound sleep off
xsound autooff on
```

The five flags mean power, pairing, low battery, maximum volume and stereo pairing, in that order. The first line mutes only the maximum-volume beep. A single `on` or `off` sets all five.

Sleep counts down from 0:01 to 23:59. Use `off` to cancel. Auto-off governs idle shutdown independently. The Plus 2 volume indicator shows the reported step out of 31. Volume is read-only.

## Sending one change

These examples write to a speaker. Replace the sample identifiers after completing the [first-use check](setup.md#first-use-check).

```sh
xsound --model go --classic AA:BB:CC:DD:EE:FF --apply eq jazz
xsound --model plus2 --device "YOUR-BLE-ID" --apply sleep 0:45
```

For scripts, exit code 0 indicates success, 1 indicates a failed operation or incomplete read, 2 indicates argument parsing failed, and 130 indicates interruption.
