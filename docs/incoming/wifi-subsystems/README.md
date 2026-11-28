# wifi-subsystems - the firmware side of two undecoded feature rungs (BA/aggregation + rate control)

**Lane:** `wifi-subsystems` (host-only RE; no device, UART, flash or network contact).
**Written:** 2026-11-28. **Scope:** `opensource/docs/incoming/wifi-subsystems/` and
`/home/shibbityshwab/subsystems/` only.

**What this lane is for.** The bench already has *host-side* fire artifacts for four
undecoded features (`firepack/`: `ba-tx`, `ba-skeleton`, `rc2`, `twt`, `dfs160b`), but for
BA/aggregation and rate control the **firmware half was never decoded** - the fire rungs
could stage a message but could not say what the firmware does with it, what state it keeps,
or how to read the result back. This lane decodes that firmware half for the **two highest
value** subsystems and turns each into a firable rung:

| pick | subsystem | why it is the highest value |
| --- | --- | --- |
| **(a)** | **BA / A-MPDU aggregation** | the fire rungs B1/B2 pass but B3+ (a real BA session) has no firmware model; the fw owns the per-TID BA contexts that gate aggregation. No RX-gate dependency on the TX direction. |
| **(b)** | **rate control / the `alg_` layer** | the R6 SET/GET fire passed, but the firmware's per-station rate state and rate table were undecoded, so no rate selection was observable beyond the mode echo. `rc2` already exposes a GET-carrier sysfs (`rc_ration_get`) that reaches the decoded fw handler - the readback rung is one echo away. |

TWT and DFS/radar were **not** picked: DFS/radar already has a firmware-worker decode
(`wifi-fw-dfs-worker`, `wifi-5g-dfs-*`, `dfs160b`) and a live knob chain, and TWT's host half
is decoded (`wifi-ax-twt-impl`, key `0x035D`) with its agreement half blocked on the RX gate;
neither has the same "one decode unlocks an artefact" leverage.

## Files

| file | content |
| --- | --- |
| [BA-AGGREGATION.md](BA-AGGREGATION.md) | the decoded BA host contract + **new firmware decode** (handlers, per-TID slot context, bind programmer, config keys) + state + readback + firable rungs |
| [RATE-CONTROL.md](RATE-CONTROL.md) | the decoded rate-control host contract + **new firmware decode** (alg engine dispatch, ar context, per-knob map, rate table, per-station rate state, `get_current_ration`) + readback + firable rungs |
| [TABLES.md](TABLES.md) | consolidated address/field tables: host messages, firmware handlers, state layouts, readback map |
| [PROBE-PACK.md](PROBE-PACK.md) | the as-fired probe pack for both rungs (preconditions, exact commands, expected readback, PASS/STOP) |
| [tools/fw_tables.py](tools/fw_tables.py) | the decode tool: enumerates every host dispatch table, the RC cfg-id map, the ar-descriptor map, and the readback address map; `--selftest` pins 42 anchors |
| [tools/readback_pack.py](tools/readback_pack.py) | emits the `bar0read3` readback lines for a boot (BA + RC state) from the pinned firmware |
| [tools/onbox-probe.sh](tools/onbox-probe.sh) | the same readback as a runnable on-box fragment (`ba` / `rc` / `rc-user`) |
| [tools/DumpAt.java](tools/DumpAt.java) | Ghidra postScript that creates Thumb functions at an explicit address list and decompiles them (the raw-dump workflow that produces the evidence) |
| [tools/fw-addrs.txt](tools/fw-addrs.txt) | the address list the script was run with (all g0 handlers + helpers) |
| [evidence/](evidence/) | tool outputs: the full dispatch tables, the RC handler/ar-knob map, the readback map |

Firmware-derived decompiled C is **not** in the repo: it lives in the durable lane store
`/home/shibbityshwab/subsystems/wifi-subsystems/ghidra/` (bytes/derived code out of tracked
text, per `PUBLISH.md`). Everything in this directory is derived addresses, offsets, keys,
field maps and decoded semantics - no vendor byte, firmware byte, calibration value or
secret.

## Pins (local RE artifacts, never committed)

| artifact | pin |
| --- | --- |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20...3ef311b`; CA = file offset + `0x40000`, Thumb-2; **firmware RAM phys = CA + `0x406B8000`**, BAR0 offset = phys - `0x40000000` |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, 3,564,728 B, unstripped (addresses are `.text`/`.data` file offsets) |
| Ghidra | 12.2 + JDK 25, `/opt/ghidra_12.2_PUBLIC`; the TSV-style decompiler evidence was produced with `tools/DumpAt.java` (project `/home/shibbityshwab/subsystems/ghproj/proj3`) |
| host fire artifacts | `/home/shibbityshwab/firepack/` (`ba-tx`, `ba-skeleton`, `rc2`) - reused unchanged |

## Reproduce

```sh
# 1. the dispatch tables + the RATE-CONTROL anchors (42 checks; needs the local firmware only)
python3 opensource/docs/incoming/wifi-subsystems/tools/fw_tables.py --selftest
python3 opensource/docs/incoming/wifi-subsystems/tools/fw_tables.py --all

# 2. the readback map (CA -> phys -> BAR0)
python3 opensource/docs/incoming/wifi-subsystems/tools/fw_tables.py --readback

# 3. the decompiler evidence (writes outside the repo; ~90 s)
ghidra-headless /home/shibbityshwab/subsystems/ghproj proj3 \
  -import /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
  -scriptPath "$PWD/opensource/docs/incoming/wifi-subsystems/tools" \
  -postScript DumpAt.java /home/shibbityshwab/subsystems/wifi-subsystems/ghidra/handlers.c \
  "$PWD/opensource/docs/incoming/wifi-subsystems/tools/fw-addrs.txt"
```

## Evidence grading

`[V]` verified from the pinned artifact (file offset / CA / decompiled control flow read in
this lane); `[I]` inference from the decode with the reasoning named; `[U]` unknown / parked.
Every `[V]` address in the docs is asserted by `tools/fw_tables.py --selftest` (or named as
inherited from the lane that pinned it).

## Interface, in one line each

* **BA:** the host negotiates the 802.11 ADDBA/DELBA frames and mirrors the per-TID session;
  it tells the firmware `g0 0x0A` (44 B relay) / `g0 0x0B` (20 B A-MPDU start/end) /
  `g0 0x1C` (32 B TX BA notify). The firmware keeps an **8-slot per-TID context array at
  `obj+0xEC+slot*0x20`** and gates aggregation on slot state `2`; `0x1C` is only a MAC-core
  kick (its payload is ignored).
* **Rate control:** the host sends the `alg_cfg` blob (`g0 id2`, key `0x0101`, 10-byte header
  `{u16 cfg_id, u8 type, u8 pkt, u32 dev_ret, u8 need_w4, u8 resv} + value`) and reads answers
  on `g1 id3` sync `0x0101`. The firmware resolves `cfg 401..422` to per-id handlers, keeps
  the rate mode + 26 `ar_dev_param` knobs in a **2 x 0xE4 per-band `ar` context**, and
  answers `cfg 421` (GET by MAC) with the **per-station TX/RX rate report**.
