[XSound Desk](../README.md) / Architecture

# One service layer, two clients

Three installable packages share a uv workspace. Each client calls the same asynchronous functions in its own process. There is no daemon, HTTP listener, database or IPC protocol. The only persistent settings are those the speaker chooses to retain.

```mermaid
flowchart TD
    A["Desktop · Qt"] --> C["Status and change services"]
    B["Command line"] --> C
    C --> D["Model and setting rules"]
    C --> E["Frame encoder and decoder"]
    C --> F["Open link"]
    F --> G["BLE notifications"]
    F --> H["RFCOMM stream"]
    F --> I["Simulated speaker"]
```

| Boundary | Owns |
| --- | --- |
| [Desktop](../apps/desktop/src/xsound_desktop/main.py) | Drafts, selection, widget updates and one background event loop |
| [CLI](../apps/cli/src/xsound_cli/main.py) | Arguments, offline preview, live target selection and exit codes |
| [Services](../packages/core/src/xsound/services.py) | Query deadlines, partial reads, change validation and confirmation |
| [Models](../packages/core/src/xsound/models.py) and [settings](../packages/core/src/xsound/settings.py) | Capabilities, named presets, payload construction and readback rules |
| [Codec](../packages/core/src/xsound/protocol.py) | Deterministic bytes, lengths, checksum and reassembly |
| [Links](../packages/core/src/xsound/links.py) and [simulator](../packages/core/src/xsound/demo.py) | Connection lifetime and bidirectional byte chunks |

## Follow one change

1. The client resolves a model and constructs an immutable `Change`. For example, `custom()` checks nine integer gains and encodes them into a ten-byte payload.
2. The client opens a link for one operation. The desktop keeps Qt on the main thread and schedules asynchronous work on one background loop. Classic socket calls run through `asyncio.to_thread`. BLE notifications enter a bounded queue.
3. The service validates the proposed change against the model and reads the corresponding field. A matching state skips the write. An unreadable state aborts it.
4. After one write the service waits for settling and queries the field again. A matching readback confirms the requested value. An empty acknowledgment alone cannot do that. Idle policy and sleep share a reply, so each comparison checks its own part.

Only one request may be outstanding per link. Responses carry opcodes without transaction IDs. An unsolicited update with the same opcode can look like a reply. Avoid simultaneous controllers. Separate CLI invocations do not share a process lock.

## Design tradeoffs

Each live action opens a fresh session and the BLE adapter scans again. This adds latency but releases the radio between actions. The UI disables input during a transaction and keeps unfinished edits local. If continuous slider updates become necessary, measure setup delays before adding a persistent connection or write coalescing.

The optional [APK comparison](protocol.md#offline-audit) belongs entirely to the CLI. It is outside the runtime control path.
