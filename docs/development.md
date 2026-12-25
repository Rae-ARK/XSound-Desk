[XSound Desk](../README.md) / Development

# Working in the monorepo

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Use the workspace root for all commands. One lockfile covers the three packages. The CLI and desktop depend only on the core package and their own external libraries. The workspace root has no runtime package.

```sh
uv sync --locked --all-packages
uv run --locked --all-packages ruff check .
uv run --locked --all-packages ruff format --check .
uv run --locked --all-packages pytest -q
```

Tests run without Bluetooth hardware, APKs, credentials or a display. The Qt tests select an offscreen platform. The [CI workflow](../.github/workflows/checks.yml) runs the same checks. It does not publish packages.

## Where a change belongs

1. If a model differs only in preset names, capabilities or channel, add its profile and keep the wire codec shared. Check the model-specific discovery filter before enabling BLE.
2. For a new command, document independent evidence and an example packet, define the opcode, validate the payload and implement its readback rule. Never infer that an unknown preset ID is safe to write.
3. Teach the simulated link how that field changes. Test malformed replies, redundant writes and failure after sending. Wire clients to the shared functions once the behavior is covered.
4. Keep physical verification separate from simulated coverage. Record the model, firmware, OS, transport, requested state and readback. Omit addresses and unrelated traffic.

See [architecture](architecture.md) for service ownership and [protocol notes](protocol.md) for the evidence chain.

## Maintenance

Run `uv lock` after intentional dependency changes and review the diff. Keep the version constraints on the two local core dependencies aligned with the core version. The packages are intended for local workspace installation. Review the [license](../LICENSE) and [notices](../THIRD_PARTY_NOTICES.md) before sharing any part of the project.
