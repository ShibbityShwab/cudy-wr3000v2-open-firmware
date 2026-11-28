# wifi-smac-hunt — the "is there a SMAC image in the blob?" lane

**Question (user's challenge):** does `FIRMWARE.bin` contain a **secondary executable image or
microcode** for the "SMAC" / hard-MAC beyond the main ARM image the project has reversed?

**Answer: (b) YES — a secondary executable image exists, and it is the SMAC core's firmware.**

`FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`) is a container of:

* the **CPU0 image** — the main ARMv7 protocol/HCC/PHY-control firmware at
  CA `0x40000..0x117BC3` (CA = file + `0x40000`), 1,763 Ghidra functions; and
* a **second, standalone base-0 ARMv7 image** at the tail:
  * **ITCM code half** 43,368 B at CA `0x117BC4` (file `0xD7BC4..0xE252B`),
    loaded by CPU0 to TCM `0x400000` (cap `0xC000`), executed by the second core from local
    `0x0`: its own ARM vector table, Thumb-2 body, ARM fast handlers, interworking veneers,
    own `0x4018xxxx` event controller, own 0x60-entry handler table — 268 functions recovered;
  * **DTCM data half** 1,900 B at CA `0x12252C` (file `0xE252C..0xE2C97`),
    loaded to TCM `0x410000` (cap `0x8000`): nine MAC register descriptors, index/event tables,
    a CP15 c6 table, a retry/backoff series, and the blob's **only `smac_*` symbol table**
    (45 names: 32 `smac_*_isr` + 13 `smac_msg_proc_*`) — which is why the second core is the
    vendor's *SMAC* side (plat.ko names its TCM window `excp_smac_dtcm`; its exceptions
    include `EXCP_HEARTBT_TIMEOUT(SMAC)`).

The CPU0 image does **not** execute or reference it: entry A (CA `0x46970`) copies both halves
into TCM from **host-supplied bounds** (platform-custom block CA `0x1B2800`, i.e. the device
INI keys), then the BSS clear `0x117C00..0x1ADDE0` wipes the source bytes. The CPU0 image's
literal census contains **zero** references to the tail source CAs.

**Nothing else is in the file:** no third image, no microcode/DSP payload, no container or
compressed/encrypted segment (container magics absent, max 4 KiB entropy 7.32, only the ITCM
vector/veneer tables exist outside CPU0 code, all 928,920 B accounted for).

**Why it matters:** the repo's TBTT/macair lanes concluded that the per-link SMAC control block
(CA `0x416480`) is consumed by "hard-MAC silicon only — documentation-only ceiling". That is
**not established**: the second image addresses its DTCM locally (`0x10000` base), so the
table appears as the constant `0x16480` (built by `movw/movt`), and the SMAC firmware
**clears and wires that exact block** (`ITCM+0x99B8`, 0x2DC-B clear + the nine message-channel
slots + both 0x118-B link entries). The 5G/TBTT unknown is now a bounded static decode on
this 43,368-B image, not a hardware dead end.

**Files**

| file | what |
| --- | --- |
| [`REPORT.md`](REPORT.md) | the full blob map, the second image decode, the boot/loader hand-off, the falsification scans, the INI cross-check, the corrections to prior lanes, and the decode plan |
| [`tools/smac_hunt.py`](tools/smac_hunt.py) | reproduction tool (`map`, `itcm`, `dtcm`, `scan`, `ini`, `selftest` 36/36) — reads the pinned blob in place |
| [`evidence/`](evidence/) | generated evidence: `map.txt`, `itcm.txt`, `dtcm.txt`, `scan.txt`, `ini.txt`, `selftest.txt` |

Local scratch (not committed, not required): `/home/shibbityshwab/smachunt/` holds the two
blade slices, the Ghidra project/decompiled C pilot and the entry lists.

*Host-only lane: no router contact, no image built, no flash, no UART, no git; derived
annotation only — no vendor bytes in any tracked file.*
