![XSound Desk, two illustrated Bluetooth speakers and an orange equalizer](docs/assets/cover.png)

<p align="center">
  <strong>A desktop remote for the Tribit XSound Go and XSound Plus 2.</strong><br>
  <a href="docs/setup.md">Connect a speaker</a> ·
  <a href="docs/controls.md">Controls</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/protocol.md">Protocol notes</a> ·
  <a href="LICENSE">Personal use only</a>
</p>

Adjust nine EQ bands, mute individual beeps, or set a sleep timer from a native window or your terminal. Music keeps playing through your usual audio output. The controller runs locally, with no account or phone required.

![The native desktop in simulation mode with nine EQ sliders, prompt switches and power settings](docs/assets/desktop.png)

## Try it without a speaker

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or newer, run either command from the repository root.

```sh
uv run --locked --package xsound-desktop xsound-desk
uv run --locked --package xsound-cli xsound demo
```

The window opens with a simulated speaker. Try **Flatten**, then **Read status** to discard that draft. To keep the change in the simulation, click **Apply EQ** instead.

| Speaker | Control link | First connection |
| --- | --- | --- |
| XSound Go | Bluetooth Classic on Linux | [Use a paired address](docs/setup.md#bluetooth-classic) |
| XSound Plus 2 | BLE on Windows, macOS or Linux, or Classic on Linux | [Find the BLE control device](docs/setup.md#bluetooth-low-energy) |

> [!IMPORTANT]
> Both profiles are experimental. Offline tests exercise packet handling, simulated transactions and the UI. Neither profile has been verified on physical hardware with this build. Follow the [first-use check](docs/setup.md#first-use-check) before changing a setting.

## Explore the project

| To … | Start here |
| --- | --- |
| Choose a preset or script a change | [Control reference](docs/controls.md) |
| Trace an EQ change from the slider to the radio | [Service boundaries](docs/architecture.md) |
| Reproduce the Android comparison | [Evidence and audit](docs/protocol.md#offline-audit) |
| Run tests or add a profile | [Development](docs/development.md) |
| Check reuse rights | [Personal, non-commercial license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) |

Independent project. Tribit has not sponsored or endorsed it.
