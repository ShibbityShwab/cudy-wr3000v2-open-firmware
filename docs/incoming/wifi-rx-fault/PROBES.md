# PROBES - the one-pass read-only pack that names the faulting instruction

**Lane:** wifi-rx-fault. **READ-ONLY** document: every item is a load, no write, no retry, no
address outside the host-readable windows. The Lead fires; this lane touches no device.
All addresses are asserted by `tools/wifi_rx_fault_re.py --selftest` (177/177) and printed
by `--probes`.

Conversions (TABLES T1): firmware RAM **phys = 0x40000000 + 0x6B8000 + CA**; chip IO
**phys = 0x40000000 + 0x3B8000 + (CA & 0xFFFFF)**; PKTRAM **phys = 0x40000000 + 0x1D8000 +
(CA − 0x01000000)**. Use the resident `bar0read` helper (physical addresses, O_RDONLY).
Never write CA 0x400392F0; never read the RC misc window 0x10160000..0x1016FFFF.

**Why this pack:** the exception record is the firmware's own post-mortem. One read of the
mask + 17 words names the faulting instruction for the boot (TABLES T1/T4). The remaining
items attribute the fault to the stimulus (phase-resolved counters + the driver's exception
count) and pre-read the state the candidate table (TABLES T6) needs.

## P-F0 - phase frame (read the mask at three points; do not skip)

| # | item | read | why |
| ---: | --- | --- | --- |
| 0a | boot mask | `bar0read4 0x406F8008` | must be 0 (or the record is a pre-stimulus fault) |
| 0b | boot page + state | CA 0x1BF000 (phys 0x40877000) u32 ×4, CA 0x118B60 (phys 0x407D0B60) u32 | the golden gate: expect 0x86807FEF / 7 / 2 / 0xABCD and state 1 |
| 0c | AP-phase mask | `bar0read4 0x406F8008` **after** the AP plan, **before** the client burst | attributes the marker/fault to the AP phase vs the RX stimulus |
| 0d | post-stimulus mask | `bar0read4 0x406F8008` after the burst | the fault window |

Rule: if 0c already has 0x04000010, the fault is AP-phase (PD8/PD8B shape) and the frame
record is from the AP start - re-run with the probe before the AP plan to split it. If 0d
is the first non-zero, the fault is the RX stimulus.

## P-F1 - the exception record (the decisive read)

| # | item | read | format |
| ---: | --- | --- | --- |
| P-F1a | mask + marker | `bar0read4 0x406F8008` | u32: low16 = exception bits (TABLES T2), high16 = marker (TABLES T3) |
| P-F1b | staged frame | `bar0read4 0x406F800C` ×17 | w0..w16 = r0..r12, SVC SP, SVC LR, **PC**, SPSR (TABLES T1) |

Decode with the lane tool (host-side, no device):

```
.provision-venv/bin/python tools/wifi_rx_fault_re.py --decode-frame <mask> <w0> .. <w16>
```

It prints: the vector, the faulting CA + file offset, the instruction (disassembled from the
pinned image), the base register + **computed fault address**, the nearest function
prologue `[I]`, the trap-table match, the SPSR mode, the caller (w14) and the SVC-stack
read address. Interpretation:

| mask low16 | record | action |
| --- | --- | --- |
| 0x10 | data abort, w15 = exact PC | match w15 against TABLES T6-A (trap PCs) first; a trap PC + the trap register 0 in the frame = a deliberate invariant strike. Otherwise use the computed fault address for T6-B. |
| 0x12 | data abort + undef (cascade) | a store-to-0 trap whose `udf` **did** execute (a mapped address 0 variant) or two faults; the frame is the last one - re-read after a fresh boot |
| 0x02 | undef only | bare udf: w15 is exact for ARM/32-bit Thumb (+2 for 16-bit Thumb) |
| 0x04 / 0x08 | prefetch abort / SVC | not the RX fault family - report |
| 0x04000000 only | marker, no exception | the 0x404FE state-machine marker ran without a fault - record the phase |

**Framing:** if the record's w15 is inside a deliberate-trap instruction (TABLES T6-A), the
fault is an invariant strike, not a wild pointer; if it is a load/store in the frame path,
the fault address pins the unchecked deref (TABLES T6-B). `w16 & 0x1F` = 0x13 means w14 is
the faulting function's caller (a backtrace level); 0x12 means w14 is the SVC-bank LR, not
the caller.

## P-F2 - the crash dump (last exception only)

| # | read | content |
| ---: | --- | --- |
| P-F2a | `bar0read4 0x402B3800` ×0x800 | rec0: boot-log arena copy (0x2000 B) - NOT the call chain |
| P-F2b | `bar0read4 0x402B5800` ×0x30A | rec1: CA 0x4003A000 host-interface/ETE block at fault time |
| P-F2c | `bar0read4 0x402B6428` ×0x357 | rec2: CA 0x40039000 mailbox block at fault time |

The mailbox block's `out[1]` (CA 0x40039014 = phys 0x403F1014, region 3) is the handler's
staging announce; compare it with the same read pre-fault. rec0 is a boot-log snapshot; if
it changed across a fault it can still be diffed (the arena is written by the ROM boot only
on a normal boot - treat a diff as data, not proof).

## P-F3 - the SVC call chain (best effort)

`bar0read4 0x406B8000 + (w13 & ~3)` ×32 - the live SVC stack at the frame's SP. Best effort:
the faulting context was abandoned and the stack may have been reused. The authoritative
caller is **w14** (P-F1b).

## P-F4 - the path-state ladder (same boot, pre/post)

| read | meaning |
| --- | --- |
| `bar0read4 0x4082D8B0` | band0+0xCC0 dword: +CC0 producer entries, +CC1 descriptor starts, +CC2/C3 SMAC event u16 |
| `bar0read1 0x4082D8B5` | +CC5 G8 length-cap drops |
| `bar0read1 0x4082D8BC` | +CCC forward-prep failures (the 0xB2C5C failure contract) |
| `bar0read1 0x4082D8BD` | +CCD report-alloc failures |
| `bar0read1 0x4082D8BE` | +CCE producer alloc failures |

Note: +0xCC1 (0xBA240) increments **before** the per-frame gates, so 48/48 does not mean 48
builder runs. +0xCCC > 0 would prove the list-unlink 0xB2C5C path ran and returned its
failure - the direct evidence for the T6-A 0xB2CE2 candidate.

## P-F5 - the frame-path state words

| read | meaning |
| --- | --- |
| `bar0read4 0x40814A08` | chip0 word0 (CA 0x15CA08, the builder's chip object) |
| `bar0read4 0x40816408` | [chip0+0x1A00] = band0 object pointer (P21; expect 0x174BF0) |
| `bar0read1 0x40814A1A` | chip0+0x12 = user/vap list count (the 0xB9EFA loop) |
| `bar0read1 0x40814A08` ×16 | chip0+0x00.. list ids (the 0xB9F0E loop index) |
| `bar0read4 0x4082CBF0` | band0 word0 (P12; byte0 must be 0) |
| `bar0read4 0x40828E28` | G = user-manager object (ctx table at G+0x630) |
| `bar0read4 0x40829458` ×19 | G+0x630+id*4: user/vap context pointers |
| `bar0read4 0x407D1758` | context body base 0x119758 + k*0xB40 (k=0..18) |
| `bar0read4 0x407D18E8` | ctx0+0x190: 0 => the create never landed (the PD4 field-B rule) |

Interpretation: the delivery route resolves the frame's user/vap id with `0xFE578` and then
walks the chip0 list at 0xB9EFA; a zero context pointer is *safe* (logged), a non-zero
half-initialised context whose +0x190 is 0 is the known data-abort shape. A VAP list count
of 0 with frames arriving would move the fault into the list-unlink family.

## P-F6 - VAP identity (the ledger's known mismatch)

| read | meaning |
| --- | --- |
| `bar0read4 0x403DA0EC` / `0x403DA0F4` | SMAC band0 chain-A MAC words: expect 0xFFFFFFFF/0xFFFFFFFF = the unset sentinel |
| `bar0read4 0x403FA0EC` / `0x403FA0F4` | SMAC band1 chain-A MAC words: expect the 06:05:04:03/0201xxxx test pattern |

Driver-side (read-only): the VAP-MAC readback attribute (`06:05:04:03:02:01` on the current
image). If the SMAC words are still the sentinel/test pattern, the fault is on the vendor
identity path and the fix is the host-side `set_mac_addr` landing (other lane), not a
firmware patch.

## P-F7 - the firmware log ring

| read | meaning |
| --- | --- |
| `bar0read2 0x407D081E` | u16 write offset; valid iff <= 0x650 |
| `bar0read1 0x407D0820` | u8 record count |
| `bar0read4 0x407D01CE` ×404 | records: u16 magic 0x17E at +0, u16 **log id at +0x0E**, arg at +0x14 |

Log-id vocabulary of the frame path is TABLES T6/T3 of the sibling `wifi-rx-post-class`
lane; the ids this lane asserts are printed by `--tables` T3. The ring names the last gate
the firmware logged - read it in the same boot as P-F1.

## P-F8 - driver-side read-only truth

```
dmesg | grep -c 'vector_capture data=0x00000010'   # number of exceptions since boot
dmesg | grep -E 'vector_capture|cece_write'        # fault tick vs the burst
cat /sys/.../hcc_events ; cat /sys/.../rd_catalog  # g1 id13, g1 id0x14/0x15 counts
```

The exception **count** is the missing datum: one vector_capture = a single fault (tail or
AP-phase); many = the fault is per-frame, i.e. the RX context is restarted by the firmware's
supervisor after each strike (the +0xCC1=48 / g1 id13=0 pattern).

## P-G - the deliberate-BUG path (the turn-4 record: mask 0x04000010, w15 = 0xC19D8)

The turn-4 P-F1 read named the chain (TABLES T8): event 0x22 -> dispatcher CA 0xC2EFC -> the
channel-expiry ISR CA 0x46938 -> `bx [0x117C00+0xEEC]` = the stamped BUG stub 0xC19D7 -> BUG
at CA 0xC19D8. P-G reads the state that chain depends on, so the next boot is decisive:

| # | read | meaning |
| --- | --- | --- |
| G-1 | `bar0read4 0x407D0AEC` (BAR0 0x7D0AEC) | **the wheel/one-shot slot CA 0x118AEC**: expect 0xC19D7 (disarmed) on the stock image; **0** after W-PD12C/PD12-C |
| G-1b | `bar0read4 0x408388DC` / `0x4083542C` | the other two one-shot slots (CA 0x1808DC <- 0xC19E3; CA 0x17D42C <- 0xC19D1) - expect their stubs |
| G-2 | `bar0read4 0x404B9250` (CA 0x40101250) | CA 0x40101250 status; **bit5** = the channel-expiry source the ISR clears |
| G-2b | `bar0read4 0x404BB000` x8 / `0x404BC000` x8 | CA 0x40103000 (CPU0) / 0x40104000 (CPU1) event blocks (+0 control, +4 index, +0xC = 0x76, +0x14 = the event id 0x22/0x23) |
| G-3 | `bar0read4 0x407CFFD8` | CA 0x117FD8 = [0x117C00+0x3D8] **wheel head** (the service the slot should have held) |
| G-3b | `bar0read4 0x407CFE70` x4 | CA 0x117C00+0x270..0x27C queue list heads |
| G-4 | `bar0read4 0x40828E08` | CA 0x170E08 -> +0x10 -> +0x24: the callback the prelude's `0xBC1DC(0,5)` gate dispatches (why the slots were stamped) |
| G-5 | P-F1 after the burst | w15=0xC19D8 and w8=0x22 reproduce the chain; **after the fix the record must stay empty (mask 0)** |

Read G-1/G-2 **before the AP plan**, **after the AP start** and **after the burst**: the
0x40101250 bit5 edge and the first `vector_capture` tick localise the expiry. PASS after the
fix: the slot reads 0, mask stays 0 (or 0x04000000-only), no `vector_capture`, and
band0+0xCC1/+0xCCC/+0xCCD keep moving through the burst.

## Decision matrix (one boot, one burst)

| mask 0d | P-F1 w15 | P-F4 +CCCC | P-F8 count | conclusion | next |
| --- | --- | --- | --- | --- | --- |
| 0 | - | 0 | 0 | no fault this boot | re-roll (beaconing boot needed) |
| 0x04000010 | **0xC19D8** (and w8=0x22, w5=0x46939, w4=0x17D398) | any | 1..n | **the channel-expiry one-shot BUG** (the turn-4 record) | **W-PD12C (BAR0 0x7D0AEC=0) or PD12-C**; re-fire; PD12-A is held |
| 0x04000010 | 0xB2CE2 | > 0 | any | the list-unlink trap | fire the held PD12-A and re-probe |
| 0x04000010 | a T6-B load/store | any | any | unchecked helper-return deref | PD12-B guard and/or host-side VAP fix |
| 0x04000010 | 0xFE578/0x914CC region | any | any | delivery-route context deref | host-side create/VAP fix first |
| other bit | - | - | - | not the RX-fault family | report; do not patch |

## Safety

Read-only loads only; no writes anywhere; no retries of a failed width; one coherent boot
per tuple; re-probe after any reboot; P-F0 before P-F1 so a pre-existing mask is not
misread as the stimulus fault. Never write the log ring, the record area, or the crash dump.
