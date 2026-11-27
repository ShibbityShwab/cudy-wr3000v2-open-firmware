# ORDERING-ANALYSIS - why PD13 faulted, what the "+0x4B0" word really is, and the next fire

**Lane:** wifi-fw-admit, 2026-11-29 (repo-ledger clock). Host-only static
analysis + the revert build; no device contact. This file supersedes the F3
conclusion in [REPORT.md](REPORT.md)/[TABLES.md](TABLES.md) section T6/T7.

## 1. Status

* **PD13 is REJECTED.** Fire attempt 1 faulted during the AP start: page
  `0xC42302E9/0x0/0x1B9000/0x1B9F38`, mask **`0x04000018`** (SVC + data abort;
  low halfword `0x0018` + the `0x0400` software marker), golden:0, and the
  admission table was never reached (no AP start). PD13 was the only change
  from the working baseline.
* **The revert artifact exists and is pinned:**
  `/home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin` = the ORIGINAL gate+store
  restored, **byte-identical to the PD4 baseline** (928,920 B sha256
  **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`**;
  recipe [PD13R-REVERT.recipe.json](PD13R-REVERT.recipe.json), manifest
  `manifest-PD13R.json`; evidence
  [evidence/revert-verify.txt](evidence/revert-verify.txt)). The PD13 artifact
  and its manifest entry remain pinned for the record (rejected, do not fire).
* **The next fire is a PD4-image fire** (the same bytes as PD13R) with the
  missing read-only probes below; no firmware fix is justified until those
  probes decide the root cause.

## 2. Why PD13 faulted (the F3 mechanism was structurally wrong)

`[mctx+0x4B0]` is not a role/band word and it is not "unused unless nonzero":
it is the **module-context per-link pointer** (the driver's own define:
`HI5622_BEACON5G_MCTX_LINK_OFF 0x4b0`, `MCTX_BAND_OBJ_OFF 0x4b8`,
`MCTX_VAP_OFF 0x190`). The firmware's per-link data/event path consumes it as
a pointer base:

* the event callbacks **CA `0x745E0` / `0x7469C`** do `r4 = [ctx+0x4B0]`, then
  derive a per-user/per-VAP offset pair from `[r4]` and `[r4+1]` with strides
  `0xFC0` / `0x7E0`, write descriptor fields at `r4+0xDF8..0xDFD` and
  `r4+0xDE0..0xDE4`, and call the TX/RX workers (sibling `wifi-hcc-link`
  REPORT sec 5.3);
* the `0x0124` channel worker gates on `module+0x4B0 != 0` before storing its
  body (the driver's own comment in `hi5622_scan.c`);
* the `0x0065` VAP-start worker needs `module+0x4B0` as the per-link record;
* the data-path helper CA `0xA52C0` guards on `[obj+0x4B0]` and calls
  CA `0xDA6DC` / `0x88AFC`.

PD13 stored the **band object** (`0x0015CA08`) into that pointer. The AP start
then ran the per-link event/data path with a band object as the per-link
context: the byte pairs `[bandobj]`/`[bandobj+1]` were used as user/VAP
indices and the writes landed at `bandobj+0xDF8..` / `bandobj+0xDE0..` - i.e.
inside the band object and its neighbours, corrupting the band state. The
observed exception (SVC + data abort, new page magic, golden lost) is exactly
what a corrupted per-link/band pointer chain produces. **F3 (band object into
`+0x4B0`) is dead: the store value must stay the published per-link pointer.**
The "role byte `[[mctx+0x4B0]+1]`" hypothesis was reading the per-link
context's byte 1 (a real per-link role/index byte), which is the correct
semantics before the substitution - but `bandobj+1` is not a substitute.

## 3. Critical object correction: the `+0x4B0` field is on the module ctx, not the VAP

The lane docs (and the Case-C probe) called the object `[vap+0x4B0]`. The
driver's own readback proves the firmware object is the **module context
(mctx)**:

* `HI5622_BEACON5G_MCTX_*` defines: `0x190` = VAP object pointer, `0x4B0` =
  per-link, `0x4B8` = band object (`hi5622_beacon5g.h` lines 103-106);
* the fire's dmesg `vap_add post: ... ctx=0x00119758 perlink=0x00174bf0
  vap=0x01010f18 bandobject=0x0015ca08 ... published=0x00174bf0` is the
  driver reading `mctx`, `mctx+0x4B0`, `mctx+0x190`, `mctx+0x4B8`,
  `mctx+0x4B8+0x1A00` - i.e. the live **`[mctx+0x4B0] = 0x00174BF0`, NONZERO**;
* the adapter's inbound-region table (the driver contract) maps the PKTRAM
  region (CA `0x01000000`) at BAR0 `0x1D8000`, so the VAP object
  (`CA 0x01010F18` -> host phys `0x402E8F18`) and the admission table
  (`CA 0x01067260` -> host phys `0x4023F260`) are **both host-readable**
  (`hi5622_reg_read_ca()` is the driver's region-checked reader, used by the
  `vap_set_mac` probe to read the VAP MAC).

Consequences for the original Case-C story:

1. **The `0x25E` skip inference is unsupported.** The set_mac worker
   (`CA 0x840B4`) reads `[mctx+0x4B0]` at `0x84116` and branches at `0x8414A`;
   the live value is `0x174BF0` (nonzero), so the gate passes. The `0x25E`
   line has never actually been captured.
2. **The "VAP 0x0101xxxx is out-of-window" claim is wrong.** The C-2 probe's
   `[vap+0x4B0] = 0` at `0x402E93C8` was a real read of a *different field*
   on a different object (the VAP object has no per-link bind at +0x4B0; the
   mctx does). The admission table read at `0x4023F260` is likewise a valid
   region-2 read - the empty table is a real datum, not a window artifact.
3. **PD13's target was wrong:** it forced the wrong object's field. This also
   explains why the F1 fire's admission table stayed empty while
   `[mctx+0x4B0]` was nonzero: the record skip was never the `+0x4B0` gate.

## 4. What the set_mac worker actually needs (the admission chain, re-decoded)

```
g0 id1 key 0x0000 set_mac worker CA 0x840B4
  r5 = mctx, r4 = the 6-byte MAC from the host body
  0x840C2..0x840DC  write MAC -> VAP object at *[mctx+0x190] (the identity)
  0x840DE ldrb [mctx+0x3E9]; 0x840E2 cmp #2; 0x840E4 bne 0x8416A   <-- BRANCH GATE
  0x840E6..        (the 0x3E9==2 branch) re-copy identity, build the
                   0x16-byte record {MAC[6], u16[mctx+0x522], 1@sp8, role@sp9}
  0x84116 ldr.w r0,[mctx+0x4B0]        <-- the nonzero gate (passes live)
  0x8414A cbnz r0, 0x8415C
  0x8414C.. log id 0x25E; return (no record)
  0x8415C role = u8[r0+1] -> record+9; 0x84164 bl CA 0xF4744   <-- THE APPLY
CA 0xF4744 (single code writer of the table; the literal 0x01067260 is loaded)
  0xF475A ldr r0, [pc,#0x14c]  = bitmap CA 0x001ADA40   (16 B = 128 slots)
  0xF475C bl  CA 0xB073A       (allocator: scan bitmap, set bit, return slot)
  0xF4760 cmp r0,#0; bne 0xF4846   -> allocation failure (0x8B2D) = NO RECORD
  0xF4772 table base = CA 0x01067260 (literal 0xF48AC); r3 = table + 12*slot
  0xF478C strh [r3+6] = MAC[0..1] BE; 0xF4790 str [r3+8] = MAC[2..5] rev16-pair
  0xF4792..0xF47B2  record +4..5 = {role<<1 | bit3=1 | u16[mctx+0x522]<<4}
```

So after the `[mctx+0x4B0]` gate the record can fail only at:

* **the `[mctx+0x3E9]==2` branch** (`0x840E4`): `[mctx+0x3E9]` is written by the
  create worker's success continuation at `0x44C6C` from the create body byte
  `[r7+6]` (and is read by the driver's `gate3e9` probe - live value reported
  2 in the lane record, but the per-fire value must be captured verbatim);
* **the allocator CA `0xB073A`**: it scans the 16-byte bitmap at FW-RAM
  CA `0x001ADA40` (= host phys `0x40865A40`) and returns `0x8B2D` if no free
  bit is found (a stale all-ones bitmap from an uninitialised FW-RAM area
  would do exactly that and silently skip the record);
* the table write itself (12-byte row at `0x4023F260+12*slot`).

There is exactly **one** code reference to the table base (`0xF4772` +
the literal `0x01067260` at `0xF48AC`); the second literal occurrence
(CA `0x112BD0`) sits in a data table, not code. **No firmware clear/reset path
for the table exists** - so an empty table at probe time means the record was
never applied (branch/allocator) or the PKTRAM row was rewritten by something
outside the image (MAC/packet traffic - PKTRAM is packet memory).

## 5. The create-vs-set_mac ordering analysis

**The host post path is serialized.** `hi5622_frame_post()` (driver) keeps one
frame in flight: it waits (bounded) for the previous announce to be consumed
(`out[0]`), then posts the next frame. The plan order is exactly
`vap_add -> [readback] -> vap_set_mac -> set_mode -> ...`
(`hi5622_scan.c` ~3350-3400), and the `vap_set_mac` probe comment states the
intent: *"the worker runs from the firmware's H2D dispatch, i.e. after the
announce the frame post already waited for"*.

**But the `out[0]` consumption is not a worker-completion ack.** The firmware
mailbox dispatcher (`CA 0xC18AC`, sibling `wifi-h2d-catalog` sec 3) **clears
out[0] / writes the ack at the top of its loop, then calls `fn(arg)`** - so the
host can see "consumed" before the id-3 handler has finished running the
message worker. The H2D **frame** (SR node) is then processed by the firmware
message worker in ring order, so the create frame is *dispatched* before the
set_mac frame - but the host-side wait is on the mailbox ack, not on the
create worker's completion. If the create worker and the message worker can
run on different contexts (the message worker is a firmware thread), a second
frame could in principle be picked up while the create worker is still
completing. The **completion marker the set_mac actually depends on is
`[mctx+0x3E9]==2`** (written late in the create continuation), not the
mailbox ack and not `[mctx+0x4B0]` (written at the bind store).

**What the fire data actually shows:** the driver's `vap_add post` readback,
executed immediately after the vap_add post and before the set_mac post,
already printed `perlink=0x00174bf0` - i.e. the bind store had landed. The
remaining unknown is whether the create worker had **finished** (the `0x3E9`
store at `0x44C6C` and the rest of the continuation) by the time the set_mac
worker ran, and whether the allocator/table write succeeded. Neither the
`0x25E` log nor the `0x3E9` value at set_mac time has ever been captured.

**Candidates (must be separated by the next fire, not by more decode):**

| # | candidate | decisive datum |
| ---: | --- | --- |
| A | the set_mac worker took the `0x3E9 != 2` branch (create continuation not complete / create errored) | `gate3e9` in the `vap_set_mac post` dmesg line + fw log ring (no `0x25E`, but also no admission; create log `0x1F9`/`0x2CC`) |
| B | the `0x25E` skip fired (`[mctx+0x4B0]==0` at set_mac time) | fw log id `0x25E` in the ring; the driver readback at the same moment |
| C | the apply ran but the allocator found no slot (bitmap all-ones) | bitmap at host phys `0x40865A40`; allocator failure log/id from `0xF4744` |
| D | the record was written, then the PKTRAM row was overwritten/cleared | table read **immediately** after the set_mac step vs after AP-ENABLED (needs the driver probe below) |

## 6. Proposed fixes (in preference order)

**D1 - driver-side instrumentation + wait (recommended first):**
1. add a **read-only admission-table probe** right after the set_mac post in
   `hi5622_scan_post_vap_set_mac()`: read CA `0x01067260` (12-byte rows, the
   allocator bitmap CA `0x001ADA40`) through the existing
   `hi5622_reg_read_ca()` / `hi5622_fw_ram_read()` helpers and log
   `admission: slot=n row=<...+4..11> bitmap=<first 2 words>`; re-read it after
   `AP-ENABLED` (candidate D);
2. extend the existing bounded wait (`hi5622_scan_vap_wait_valid()` pattern)
   to require, after the vap_add post and before the set_mac post:
   `[mctx+0x190] != 0` **and** `[mctx+0x4B0] != 0` **and**
   `[mctx+0x3E9] == 2` (bounded, e.g. 100 ms, 5 ms steps). This closes
   candidate A/B without touching the wire.
   This is a ~20-line change in `hi5622_scan.c` (the combined tree) and a
   module rebuild; it changes no firmware and no frame bytes.

**D2 - driver-side plan re-order (only if the probe shows a wipe):** post the
set_mac **after** the AP start (last plan step) instead of immediately after
the vap_add. Cost: the beacon builder's identity read may need the MAC earlier
- verify against `CA 0xA3A9C`; do not reorder blindly.

**F1 - firmware-side retry/trigger (only if D1 shows the record never lands):**
the only sane firmware edit is to make the set_mac worker apply the record
when it is *safe*, not to force the bind: e.g. move the `[mctx+0x3E9]=2` store
from the create continuation (`0x44C6C`) to immediately after the bind block
(duplicate it at `0x44BC6`) so the set_mac worker's branch gate is satisfied
as soon as `[mctx+0x4B0]` is - a 4-byte cave/hook, fail-closed, no value
substitution. **Do not** re-add any `[mctx+0x4B0]` value change; that is what
faulted. A retry loop inside the set_mac worker is not proposed (no bounded
wait primitive, risk of blocking the H2D thread).

**Not a fix:** "wait for the next frame gap". The frame gap is wire pacing,
not a completion ack; the mailbox ack (out[0]) is not a worker-completion ack
either (see sec 5).

## 7. The next fire

Use the **PD13R artifact** (= the PD4 image) on the F1-closed R1 line with the
slot zero + guard AP + client auth (the [FIRE-RECIPE.md](FIRE-RECIPE.md) H10
probe pack). The fire changes **no firmware behavior**; it captures the four
missing read-only data sets: the `vap_set_mac post` dmesg line verbatim
(`gate3e9`), the fw log ring, the admission table + allocator bitmap, and the
table re-read after AP-ENABLED. The result selects A/B/C/D and therefore the
next artifact (driver D1/D2 build or the F1 4-byte firmware hook).
