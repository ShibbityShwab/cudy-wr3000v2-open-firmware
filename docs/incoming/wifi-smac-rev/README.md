# wifi-smac-rev — the SMAC core's own firmware: 2.4 admission and 5 GHz beacon emission

**Question.** The `wifi-smac-hunt` lane proved that `FIRMWARE.bin` contains a second,
standalone base-0 ARMv7 image — the **SMAC core's firmware** (ITCM code at file
`0x0D7BC4`, 43,368 B; DTCM data at file `0x0E252C`, 1,900 B; SMAC-local ITCM `0x0`, DTCM
`0x10000`, so the CPU0 per-link table CA `0x416480` is local `0x16480`). Two campaign
questions were open on it:

1. **the 2.4 GHz unicast admission** — where does the SMAC decide to accept/ACK a received
   unicast frame (address match against the chain pairs / per-link / per-user tables), and
   what state does it need;
2. **the 5 GHz beacon emission** — what does the SMAC do with the staged descriptor
   (`entry+0x48`) and the interval stamp (`entry+0x116`), i.e. why would it not transmit.

**Answers (short).**
1. **There is no admission comparator in the SMAC firmware.** The image has zero
   byte-swap instructions, zero references to the MAC chain/address-filter block
   `0x40042000..`, and its RX-complete ISRs never look at a frame address. Admission is the
   hardware filter (CPU0-programmed chain pairs + mode words). What *does* exist is the
   SMAC's **response/ACK builder** (`FUN_00004DA0`): it needs `u8[entry+0x115] == 0` and
   `u32[entry+0x40] != 0` in the CPU0-written per-link entry — and the boot leaves
   `+0x115 = 1`, so the SMAC's ACK path times out after 5000 polls. That is the newly-found
   SMAC-side reason a unicast AUTH gets no ACK.
2. The `+0x48` descriptor is fetched and converted by `FUN_000043EC` in **three** frame
   builders (one gated by `bandctx+0xEE == 1`, two by `ctx[0x29] == 1`); the `+0x116`
   interval is consumed **only** by `FUN_00002234`, which writes `(u16)(interval << 10)`
   into the per-band MAC word `+0x8C4` (device `0x4004C8C4` / `0x4006C8C4`). The pre-TX
   beacon branch is **unreachable in the shipped image** (its `+0xEE == 1` gate has no
   writer of 1), and a zero `+0x116` loads the MAC timing word with 0 — two exact,
   host-writable SMAC-DTCM gates.

**Files**

| file | what |
| --- | --- |
| [`REPORT.md`](REPORT.md) | the full decode: architecture (reset/init/main loop, IRQ/event map of all 49 slots with the vendor's own names, mailbox/H2D command interface, TX class layer), Q1/Q2 with instruction-level evidence, the legal host-side interface, fixes, probe pack, fire recipes, limits |
| [`tools/smacrev.py`](tools/smacrev.py) | reproduction tool (`map`, `isrs`, `rx`, `beacon`, `census`, `selftest` **31/31 PASS**) — reads the pinned blob in place, emits derived annotation only |
| [`evidence/`](evidence/) | generated evidence: `map.txt`, `isrs.txt`, `rx.txt`, `beacon.txt`, `census.txt`, `selftest.txt` |
| [`FIRE-RECIPE.md`](FIRE-RECIPE.md) | the two one-at-a-time fires (F2 beacon state, F1 ACK handshake) with preconditions, abort/restore and expected evidence |
| [`PROBE-PACK.json`](PROBE-PACK.json) | the read-only probe pack (SMAC DTCM phys + device-register checks) |

Local scratch (not committed, not required): `/home/shibbityshwab/smacrev/` holds the two
blade slices, the Ghidra project and the decompiled C (`smac_dump.c`, `smac_index.txt`).

*Host-only lane: no router contact, no image built, no flash, no UART, no git; derived
annotation only — no vendor bytes in any tracked file.*
