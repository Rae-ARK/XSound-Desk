[XSound Desk](../README.md) / Protocol

# From gain to packet

Each host frame starts with six fixed bytes. Offset 6 holds the command. Offsets 7 and 8 hold the full little-endian length. The payload begins at 9 and the final byte is the sum of the preceding bytes modulo 256. Replies begin with `09 FF 00 00 01 01`. All bytes below are hexadecimal.

```text
08 EE 00 00 00 01  82  14 00  FE  0B 08 08 08 08 08 08 08 08  D6
```

The example boosts 80 Hz by 3 dB. The mode is FE. Adding 8 to each gain maps +3 to 0B and zero to 08. The length is 20 bytes, written as 14 00. The first 19 bytes sum to 726, whose low byte is D6. A preset instead carries an ID and nine padding zeros. Those zeros have no gain meaning.

## Command map

| Field | Read | Write | Payload |
| --- | --- | --- | --- |
| Battery | 02 | — | One percentage byte |
| EQ | 05 | 82 | Mode and nine band bytes |
| Firmware | 06 | — | Three build bytes followed by major, minor and patch |
| Volume | 09 | — | One step byte on Plus 2 |
| Countdown | 11 | 0B | Hours and minutes, FF FF disables |
| Idle policy | 11 | 8C | Third byte of the shared read, one boolean on write |
| Prompts | 91 | 90 | Five boolean bytes |

The [model definitions](../packages/core/src/xsound/models.py) are the source of truth for preset IDs and RFCOMM channels. The [BLE adapter](../packages/core/src/xsound/links.py) holds the GATT UUIDs and subscribes to 8888 before writing to 7777. The Plus 2 BLE route comes from the web controller. The Classic route comes from an independent capture. Neither route implies that every firmware exposes both.

## Offline audit

The optional check applies to one exact Android build. It uses only the base APK. Run from the [activated environment](setup.md) with your own files.

```sh
xsound audit /path/to/base.apk
xsound audit /path/to/base.apk --go /path/to/tribit.py
```

The first invocation compares APK literals with embedded reference values. The second parses assignments and expressions from [the original Go source](https://raw.githubusercontent.com/ritiek/tribit-xsound-go-control/df3b0a9a7a7705f385660b0c4bedd91d129fe070/tribit.py) using Python’s syntax tree. Preserve LF endings. Neither input is executed. The [auditor](../apps/cli/src/xsound_cli/audit.py) pins both SHA-256 digests and rejects other builds because bytecode offsets and source expressions can move.

For `com.thousandshores.tribit` 5.1.0, the Plus 2 branch of `EqListNewFragment.sendCustomEq` in classes3.dex selects the model at Dalvik offset 0x1A6. It calls `xf3.l` at 0x1BC to prepare the bands, then `r29.x` at 0x1C0. In classes.dex, `r29.x` calls `r29.m` to build the frame and `r29.p` supplies the checksum. Method names are obfuscated.

The seven numeric checks cover the EQ command, custom mode, band count, gain offset, first two header bytes and fixed overhead. They do not verify the transport or prove live device behavior.

## Evidence

- [Go CLI and 4.6.5 background](https://github.com/ritiek/tribit-xsound-go-control/tree/df3b0a9a7a7705f385660b0c4bedd91d129fe070) documents the Go command set and channel.
- [Tribit Connect protocol notes](https://github.com/KanuTomer/tribit-connect/blob/01d2cdf392d26e922fd4a2abf0cf8ca24249dc12/PROTOCOL.md) and [battery exchange](https://github.com/KanuTomer/tribit-connect/blob/01d2cdf392d26e922fd4a2abf0cf8ca24249dc12/tests/protocol_tests.cpp) provide Plus 2 Classic evidence and the preset 3 distinction.
- [Tribit Web Control profile](https://github.com/dvdavd/tribitwebctl/blob/c39a7abf0a472c854e86de053eb595294a3cf1ce/js/speakers/xsound-plus-2.js) supplies Plus 2 BLE characteristics, volume decoding and timer behavior.

The repositories above report third-party observations. The [test suite](../tests/) replays a captured battery exchange and uses generated data for the simulation. No manufacturer APK, firmware or disassembled source is distributed.
