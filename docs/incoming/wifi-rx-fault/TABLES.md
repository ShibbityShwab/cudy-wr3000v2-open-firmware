# TABLES - the RX-fault exception record, the mask decode, and the candidate sites

**Lane:** wifi-rx-fault. All CAs are asserted by
[tools/wifi_rx_fault_re.py](tools/wifi_rx_fault_re.py) `--selftest` (**177/177 PASS**).
Conversions: **CA = file offset + 0x40000**; firmware RAM **host phys = 0x40000000 +
0x6B8000 + CA**; chip IO **host phys = 0x40000000 + 0x3B8000 + (CA & 0xFFFFF)**; PKTRAM
**host phys = 0x40000000 + 0x1D8000 + (CA − 0x01000000)**. Bench facts are cited, not
re-fired here.

## T1 - the record: where the firmware saves the fault state

The image's own exception entry (stubs CA 0x103090/0x1030BC/0x1030E8/0x103114, ARM state)
builds a 17-word frame and the common routine CA 0xC6E14 stages it:

| item | CA | host BAR0 | host phys | width | content |
| --- | ---: | ---: | ---: | ---: | --- |
| exception-seen mask | 0x40008 | 0x6F8008 | **0x406F8008** | u16 | OR of `1<<id` (id 1..4) |
| software marker | 0x4000A | 0x6F800A | 0x406F800A | u16 | `0x0400` = marker bit26 of the u32 |
| frame w0..w12 | 0x4000C..0x4003C | 0x6F800C..0x6F803C | **0x406F800C..** | 13 × u32 | r0..r12 of the faulted context |
| frame w13 | 0x40040 | 0x6F8040 | 0x406F8040 | u32 | SVC-banked SP |
| frame w14 | 0x40044 | 0x6F8044 | 0x406F8044 | u32 | SVC-banked LR (caller of the faulting function) |
| frame w15 | 0x40048 | 0x6F8048 | **0x406F8048** | u32 | LR at entry minus the thunk fixup = **faulting PC** |
| frame w16 | 0x4004C | 0x6F804C | 0x406F804C | u32 | SPSR (low 5 bits = mode: 0x13 SVC, 0x12 IRQ, 0x17 ABT) |

Read the mask as one u32 at **0x406F8008**: low halfword = exception bits, high halfword =
marker. The mask is OR-accumulated and never cleared by the image; the frame and the crash
dump are **overwritten by each new exception**.

## T2 - the mask bitmap (correction: bit4 = data abort, not undef)

The thunk that applies the LR fixup is objective disassembly; the vector identity follows
from it (only a data abort uses the `-8` ARM LR fixup):

| bit | id | stub (image header slot) | thunk | LR fixup | vector |
| ---: | ---: | --- | ---: | ---: | --- |
| 0x02 | 1 | 0x103090 (slot 0x40060) | 0xC6FEA | -4 | undefined instruction |
| 0x04 | 2 | 0x1030BC (slot 0x4005C) | 0xC6FE0 | -4 | prefetch abort |
| 0x08 | 3 | 0x1030E8 (slot 0x40058) | 0xC6FD6 | -4 | SVC |
| **0x10** | **4** | **0x103114 (slot 0x40054)** | **0xC6FC8** | **-8** | **DATA ABORT** |
| 0x4000000 | - | upper halfword 0x4000A | - | - | software marker (0x0400) |

`0x04000010` therefore = **one data abort + the software marker**. Evidence chain:
(1) the `-8` fixup exists only in the id4 thunk; (2) the rom-dump lane's ROM-slot
cross-check maps image slot 0x40054 = 0x103114 to the data-abort vector; (3) two sibling
lanes recorded the bench-proven mapping `1<<4 = data abort, mask 0x10`
(`wifi-irq-unmask` E6, `wifi-h2d-send` REPORT-G0ID1-HANDLER). The shorthand
"bit4 = undef" in `wifi-rx-post-class` / `wifi-f1-rx-dispatch` (and in this task's brief)
is inverted; see T7.

**PC recovery:** for a data abort **w15 is the exact faulting instruction address** (no
adjustment). For an undef (id1) w15 = LR-4: exact for ARM state and 32-bit Thumb, +2 for a
16-bit Thumb udf.

## T3 - the marker (`0x04000000`)

Two image writers exist and are asserted by the tool:

| CA | code | effect |
| ---: | --- | --- |
| 0x404FE | `ldr r2,=0x40008; ldrh r3,[r2,#2]; orr r3,#0x400; strh r3,[r2,#2]; bx lr` | OR 0x400 into [0x4000A], **returns normally** |
| 0xC19E2 | `ldr r2,=0x40008; ldrh r3,[r0]; ldrh r1,[r2,#2]; orrs; strh; movs r3,#0; str r3,[r3]; udf #0xff` | OR **u16[*r0]** into [0x4000A], then dies on store-to-0 |

Consequences for the decode:

* The panic stub's own store-to-0 would data-abort at **CA 0xC19EE** and leave *no* `0x02`
  bit (the handler never resumes the faulting instruction, see T4), so it can produce the
  observed 0x04000010 by itself when `u16[*r0] == 0x0400`; if the record's w15 is 0xC19EE
  that is the answer. Any other w15 means the marker was set by 0x404FE on the path that
  ran before the fault (its caller is [U] - only this one data word references it).
* The BUG-stub family (0xC19D0/0xC19D6/0xC19DC) has **no** marker write: mask `0x10`
  without bit26. A bare BUG strike therefore cannot be the 0x04000010 fault by itself.

## T4 - the handler contract (why one read-only pass is decisive)

1. the stub saves the 17-word frame on the vector's stack, adjusts w15 (thunk), and the
   common routine ORs `1<<id` into [0x40008];
2. it copies the 17 words to CA 0x4000C..0x4004F (T1);
3. it announces `out[1] = 4` on CA 0x40039014 and dumps 3 blocks to PKTRAM (T5);
4. it **parks** on CA 0x4000010C == 0xCECE until the host writes the release word, then
   tail-calls 0xFDF72 (a supervisor service) and **never returns to the faulting
   instruction** - the faulting context is abandoned, the record stays.

Therefore: the staged frame names the *last* exception of the boot; the mask accumulates;
the crash dump holds the *last* exception's blocks. Read both after `mask != 0`, before a
power-cycle.

## T5 - the crash dump (correction: block0 is the boot-log arena, not a call chain)

The descriptor table CA 0x10F294 (3 × {src, len, dst}; dst is filled at runtime) and the
literal pool of 0xC6E14 give:

| rec | src CA | len | dst CA (computed) | host phys | content |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0x001BD000 | 0x2000 | 0x010DB800 | **0x402B3800** | the boot-log arena copy (the 0x2000-byte arena *below* the handshake page) |
| 1 | 0x4003A000 | 0xC28 | 0x010DD800 | 0x402B5800 | the host-interface / ETE register block at fault time |
| 2 | 0x40039000 | 0xD5C | 0x010DE428 | 0x402B6428 | the mailbox register block at fault time |
| - | - | - | end bound 0x010DFFFF | - | - |

`wifi-f1-rxdispatch` P26 called rec0 "the faulting call chain": that is wrong - CA 0x1BD000
is the ROM/arena window described in `wifi-rom-s01` (§6/§7), not a stack. The faulting call
chain must come from **w14 (SVC LR)** and optionally a live read of the SVC stack at
**phys 0x406B8000 + (w13 & ~3)** (best effort; may have been reused after the fault).

## T6 - candidate fault sites in the observed RX frame path

The frame path (per descriptor, from the g2/id3 consumer CA 0xBA1C8) is:
`0xBA240 +0xCC1++` → dequeue → `0xBA3D4 bl 0x8D2B8` → `0xBA3E0 bl 0xB2C5C` (list unlink;
failure → `+0xCCC`) → `0xBA408 alloc` (`+0xCCD` on failure) → `0xBA444 bl 0x409EA` → build the
info → **`0xBA48A bl 0xB9780`** (the builder: class gate 0xB9864, split 0xB9D1E, delivery
0xB9EAA → `0xFE578` → `0x914CC`).

A) **deliberate store-to-0 traps** (the family that produces mask 0x10 with no 0x02):

| CA | owner | precondition |
| ---: | --- | --- |
| **0xB2CE2** | list unlink **0xB2C5C**, called per frame at 0xBA3E0 | the unlink count at [list+0x5A8] is 0 → list underflow / double unlink → `str r3,[r3]` with r3=0 |
| 0xC19D2 / 0xC19D8 / 0xC19DE | the three BUG stubs | an error-dispatch pointer from the 0x47DDC pool was called (ready-pair / boot path) - no marker |
| 0xC19EE | panic-with-mask 0xC19E2 | the panic path ran with a mask code at *r0 - the marker is written by the stub itself |
| 0xC7002 | event-enable bounds helper 0xC6FF4 | an event id outside 0x10..0x5F is registered |
| 0xBF5CC / 0xBFA8A / 0xBFAF6 | heap/list/queue services in the 0xBFxxx cluster | reachable only through a corrupted list/ring the frame path passes on |

B) **unchecked helper-return derefs** (fault address computed from the frame's registers):

| CA | instruction | helper | bad-handle fault address |
| ---: | --- | ---: | --- |
| 0xB9820 | `ldrb r7, [r0, #-0x1f]` | 0x40CCE | 0xFFFFFFE1 |
| 0xB982A | `ldrb r4, [r0, #-0x1d]` | 0x40CCE | 0xFFFFFFE3 |
| 0xB98FE | `ldrh r3, [r0, #-0xc]` | 0x40CCE | 0xFFFFFFF4 |
| 0xB9C74 | `ldrb r1, [r0]` | 0x409EA | 0x0 |
| 0xB9EEC | `ldrb r3, [r0]` | 0x40CCE | 0x0 |
| 0xBA3D8 | `ldr r1, [r0, #-0x4]` | 0x8D2B8 | 0xFFFFFFFC |
| 0xBA44A | `ldrb r1, [r0]` | 0x409EA | 0x0 |
| 0xBD6C6 | `ldrb r2, [r0, #9]` | 0x40CBA | 0x9 |
| 0xBD6E0 | `ldrb r2, [r3]` | 0x8CFF8 | 0x0 (out pointer stayed 0) |
| 0xBD704 | `ldrb r3, [r0, #6]` | 0x409EA | 0x6 |

Ranking (updated by the turn-4 record, T8): the recorded site is **none of these** - it is
the panic stub **0xC19D8** dispatched through the channel-expiry one-shot slot. The two
families stay as the map for a *different* record: A/0xB2CE2 would show w15 = 0xB2CE2,
B sites would show w15 at their load/store and a non-zero fault address. **w15 names the
site** (T1); T6 is the pre-registration of what the answer may be.

## T7 - corrections to sibling lanes (Lead to propagate)

| prior claim | correction | evidence |
| --- | --- | --- |
| "mask bit4 = undef" (`wifi-rx-post-class` README/TABLES, `wifi-f1-rx-dispatch` REPORT §2.1, the task brief) | **bit4 = data abort** (id4 = the unique -8 fixup); bit1 = undefined instruction | T2 + ROM-slot cross-check + PD2/G0ID1 bench mapping |
| crash-dump rec0 = "the SVC/IRQ stack / the faulting call chain" (`wifi-f1-rxdispatch` P26) | rec0 = the 0x2000-byte **boot-log arena** copy at CA 0x1BD000 | `wifi-rom-s01` §6/§7 |
| the `0x04000000` marker is a "PD4 marker" (ledger 2026-11-28 16:40) | both marker writers are **stock image code** (0x404FE/0xC19E2); the PD4 patch contains neither | T3 |
| "the live-auth undef fires before the producer counter" (`wifi-f1-rxdispatch` B2) | on the A1 bench line the producer/descriptor counters reach 48/48; the fault is in the **frame path after +0xCC1**, not the event dispatch | ledger 2026-11-29 00:30 + T6 path |


## T8 - the turn-4 record: the deliberate BUG() chain (mask 0x04000010)

The Lead's turn-4 frame: `w15=0xC19D8 w14=0xC2F4D w8=w7=0x22 w5=0x46939 w4=0x17D398
w2=0x40101250 w0=w1=w3=0 w13=0x1BCC90 w16=0x60000133` (SVC, Thumb). Decoded end-to-end
(asserted by the tool; transcript [evidence/turn4-record-decode.txt](evidence/turn4-record-decode.txt)):

| step | CA | evidence |
| --- | ---: | --- |
| event id 0x22 (CPU0; 0x23 on CPU1) is pending in the dispatcher status word | 0x4016010C | record w7/w8 = 0x22; dispatcher literal CA 0xC3010 |
| per-CPU dispatcher takes handler = [0x17D398+0x98+id*4] | 0xC2EFC | record w4 = 0x17D398, w5 = 0x46939; `blx r5` at CA 0xC2F4A |
| the handler is the **channel-expiry ISR** | 0x46938 | registered by CA 0xBEDD8 (via 0xC6DA2) and enabled by 0xC6FF4; the ISR calls 0xC6DB8(id), clears bit5 of 0x40101250, then `ldr r3,[0x117C00+0xEEC]; cbz; pop; bx r3` |
| the tail call preserves LR = the dispatcher return | 0xC2F4D | record w14 = 0xC2F4D = 0xC2F4C+1 (Thumb) |
| the slot **CA 0x118AEC** holds the BUG stub 0xC19D7 | 0x118AEC | the only writer is the boot prelude `str.w r3,[r4,#0xeec]` at CA 0x47D02 |
| the stub's `movs r3,#0; str r3,[r3]` faults at | **0xC19D8** | record w15 = 0xC19D8; mask 0x10 = data abort; the `udf #0xff` never runs |

The boot prelude block CA 0x47CE4-0x47D08 stamps the three one-shot slots with BUG stubs
(`0x17D42C <- 0xC19D1`, `0x1808DC <- 0xC19E3`, `[0x117C00+0xEEC] <- 0xC19D7`) and programs
CA 0x4000010C = 0xDEAF; the gate is the `0xBC1DC(0,5)` dispatch at CA 0x47CF0. The image
**never installs a real service** into the wheel slot (the only writer is that store), so
the slot's `0` value is the ISR's only clean state (`cbz r3` at CA 0x4695A).

Not part of the signature: `w6/w9/w10/w11` (`0x2D0F/0x12/0x17E3FE/0x12`) were clobbered by
the ISR's non-preserving callees; only `w15/w14/w8/w7/w5/w4/w2` + `w0..w3` match the chain.

## T9 - the fixes (ranked; PD12-A is HELD)

| id | form | change | why it is provable-safe |
| --- | --- | --- | --- |
| **W-PD12C** | host-window write, no flash | write u32 `0` to **phys 0x407D0AEC** (BAR0 0x7D0AEC, CA 0x118AEC) **after** the golden gate, **before** the AP plan | 0 is the ISR's own `cbz r3` no-service path, taken after the ISR already called 0xC6DB8(id) and cleared the source bit; the image's only writer of the slot is the boot prelude, which has already run |
| **PD12-C** | firmware literal patch, 4 B | file **0x7DE8** (CA 0x47DE8) `000c19d7 -> 00000000` (3 bytes differ; the high byte was already 0) | same effect, durable and timing-free: the prelude stamps the slot with 0; the pool word is loaded at exactly one site (CA 0x47CFE) and the value 0x000C19D7 occurs only there; the other two one-shot slots keep their stubs |
| PD12-B | cave guard for a T6-B deref | conditional on a different record | only if w15 names a T6-B site |
| ~~PD12-A~~ | list-trap conversion at CA 0xB2CE2 | **HELD** - not the turn-4 faulting site | keep the recipe for the case a future record shows w15 = 0xB2CE2 |

Artifacts (host-built, out of the repo): `FIRMWARE.PD12C.bin` sha256
`2b7d814ee1b1253625b7bd5d57e8fe30dae9a6a165c217fe061b70b72f99739b` (stock base) and
`FIRMWARE.PD12C_PD4.bin` sha256
`50fb7ab78b2d0f9bf48b1b08f9700cdfd5ec5e52b12b36902f75efdd82a2db46` (PD4 base); build
transcript [evidence/pd12c-build.txt](evidence/pd12c-build.txt).
