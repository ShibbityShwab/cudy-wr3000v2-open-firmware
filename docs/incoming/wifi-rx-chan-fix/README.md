# wifi-rx-chan-fix - fix the g1 id13 RX parse's channel gate (HOST-ONLY)

**Lane:** `wifi-rx-chan-fix`. **HOST-ONLY** - this lane never contacted the
router; the Lead fires. Static re-derivation + local build only; no vendor
binary byte is tracked. Write scope: this directory + `/home/shibbityshwab/rxchanfix/`.

**The one paragraph.** The 2026-11-29 17:00 delivery-gate fire proved the
arrived g1 id13 frame was dying in **our own parser**: the refusal was
`reason=bad-channel` because the RX-info channel byte (+0x07) is `0x00` on a
frame received on ch 6. Re-deriving the block from the live line shows the
layout is the same as the F1-closed instance (`total = 0x00b0 = 176 =
frame_len + 60`, `frame_len = info+0x11 = 0x0074 = 116` - live-confirmed
because the refusal came from a later gate), that **no ch-6 value is in the
block at all** (no `0x06`, no `u16 2437`/`0x2437`), and that +0x07 is the
firmware's unset per-chip channel cache under a host-driven AP bring-up - so
an unconditional strict gate could only reject the frame. The fix makes the
channel optional metadata (0 = unknown, freq 0, vendor parity), keeps a strict
mode that refuses only a **nonzero** out-of-band byte, and exposes the mode as
the new **`rx_chan_check`** module param (0=off, 1=strict, default 1) - the
explicit fire bypass. Built on a clean copy of the h2role tree (base
`d27174c7…` re-derived byte-exactly), the lane artifact is **427,868 B, sha256
`641518c5…faa3707`, 82 params**, 0 warnings, host KAT **89/89**. The fire is
the H1 line + **`rx_chan_check=0` `rx_parse=2`**; PASS = the mgmt-delivered
line for the arrived auth.

## Deliverables

| file | content |
| --- | --- |
| [LAYOUT.md](LAYOUT.md) | the corrected 48-byte RX-info layout from the live block, the header field decode (the `0x0d`/`0xb0` corrections), the exhaustive ch-6 scan, the +7 byte's real meaning |
| [REPORT.md](REPORT.md) | the answer, the fix, the build + gates, the honest limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the exact next bench fire: pins, the H1 line + `rx_chan_check=0`, the ladder, the expected dmesg, PASS/FAIL, rollback |
| [patches/0001-rx-chan-check.patch](patches/0001-rx-chan-check.patch) | the 4-file delta vs the h2role tree (the 4 g1-id13 parse files only) |
| [src/](src/) | the corrected parse sources (the patch is generated from these) |
| [tools/decode_live.py](tools/decode_live.py) | the live-block decoder + assertions (the Python twin of the C KAT) |
| [tools/rx_chan_fix_selftest.c](tools/rx_chan_fix_selftest.c) + [tools/build-rx-chan-fix-host.sh](tools/build-rx-chan-fix-host.sh) | device-free KAT of the portable decoder, **89/89** |
| [tools/build-rxchanfix.sh](tools/build-rxchanfix.sh) | the reproducible build: base byte-exact reproduction + the lane patch + strip + pins + gates + KAT |
| [tools/check-pins.sh](tools/check-pins.sh) | the artifact-pin / doc-consistency check |
| [evidence/](evidence/) | regenerable outputs: pins, build run, make logs, symbol/param delta, KAT, live decode |

## Pins (local, never committed)

| item | value |
| --- | --- |
| base tree | `/home/shibbityshwab/h2role/build/tree-h2role` (the H2 + doublemac/D1 tree) |
| base re-derivation | **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**, 81 params - byte-exact |
| **lane artifact** | `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko`, **427,868 B**, sha256 **`641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`**, **82 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| unstripped | sha256 `d6877574f9958063715c6709cf1d057ee49a3cec399eb73e04181b8b0906f4c1` |
| patch | sha256 `cba01c722400d2e7acea46e34ac9b3be887b73381f8c43debc76f2a85fd9200a` |
| firmware (unchanged) | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |

## Reproduce (host-only, offline)

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-chan-fix/tools/decode_live.py
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rx-chan-fix-host.sh
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rxchanfix.sh
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/check-pins.sh
```

Build products live under `/home/shibbityshwab/rxchanfix/` (never `/tmp`);
nothing outside this lane's directory and that build root is written.

## Safety / scope

Host-only: no device access, no network, no flash. No firmware byte is read by
this lane (the layout is re-derived from live telemetry + the sibling lanes'
committed decodes). The module delta is read-only with respect to the device
and fail-closed at `rx_parse=0`; `rx_chan_check` only matters when
`rx_parse >= 1`. Inherited fire rules: recovery armed, physical recovery, never
write CA `0x400392F0`, never read `0x10161000`, UART read-only, one coherent
boot per tuple.
