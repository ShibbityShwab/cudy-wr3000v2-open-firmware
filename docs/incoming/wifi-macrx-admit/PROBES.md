# PROBES - the pair-B pack: locate the AP's chain slot, read it, complete it, re-test the auth

Read-only except **P10** (the two documented u32 stores). Every `bar0read*` /
`bar0write*` here is the classic identity-window path the earlier fires used
(`phys = 0x40000000 + BAR0 offset`; the page state must be `golden:1 / mask 0`
before and after each step). One coherent boot; no retries on a failed width.

Derivations used (all `[V]` from the pinned image; see [TABLES.md](TABLES.md)):

* FW-RAM object: `phys = 0x406B8000 + CA`;
* PKTRAM object: `phys = 0x401D8000 + (CA - 0x01000000)`;
* device IO: `phys = 0x403B8000 + (CA - 0x40000000)`.

## P1 - the boot state (gate)

```
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status            # expect page 0x86807FEF / 1 / 0 (golden, mask 0)
```

## P2 - the chain base the encoders actually use (the one structural unknown)

```
bar0read4 0x4082CE90     # CA 0x00174BF0 + 0x2A0 = u32[band0 ctx + 0x2A0]
bar0read4 0x4082DCB8     # CA 0x00175A18 + 0x2A0 = u32[band1 ctx + 0x2A0]
```

Expect `0x40042000` / `0x40062000` (the `[V*]`-corroborated values, TABLES T7).
If either is `0`, stop and record it: the base is built at runtime and the recipe
must use the read value instead of the constant until the bench confirms.

## P3 - the band object's publish (sanity that the 2.4 band is bound)

```
bar0read4 0x40816408     # CA 0x0015CA08 + 0x1A00  -> expect 0x00174BF0
```

## P4 - the 16 chain slots, both pairs, both bands (the core read)

This is the read the earlier fires never made: the bench has only ever read
`idx0` (`0x403FA0EC`/`0xF4`). Read all 16 slots:

```
# band0: base phys 0x403FA000 ; band1: base phys 0x4041A000  (from P2)
for k in $(seq 0 15); do
  o=$(printf '0x%X' $((0x403FA000 + 0x80*k)))   # band1: 0x4041A000
  printf 'band0 k=%2d A0 %s A1 %s B0 %s B1 %s\n' $k \
    "$(bar0read4 $(printf '0x%X' $((0x${o#0x} + 0xEC))))" \
    "$(bar0read4 $(printf '0x%X' $((0x${o#0x} + 0xF0))))" \
    "$(bar0read4 $(printf '0x%X' $((0x${o#0x} + 0xF4))))" \
    "$(bar0read4 $(printf '0x%X' $((0x${o#0x} + 0xF8))))"
done
# repeat with base 0x4041A000 for band1
```

PASS datum for the diagnosis: **a slot with `A0=0x00000200`, `A1=0x68693501`,
`B0=0`, `B1=0`** = pair A present, pair B missing (the half-programmed entry the
bench already saw at idx0). Record every non-zero slot: if a *different* slot
holds pair A, that slot is the AP's real `(band, idx)` and P10 writes there.

## P5 - the helper and the VAP fields the chain branch reads (why pair B is 0)

The VAP context is `CA 0x01010F18` -> PKTRAM phys **`0x401E8F18`** (note: the
`0x402E8F18` figure in an older lane is an arithmetic slip; the PKTRAM form is
proven by the bench-proven table phys `0x4023F260` = `0x401D8000 + 0x67260`).

```
V=0x401E8F18
bar0read1 $((V+0x3E9))   # the mode byte (0 = chain branch on a later set_mac, 2 = record branch)
bar0read1 $((V+0x004))   # the VAP type the chain branch tests against 2 (AP) / 1 (STA)
bar0read2 $((V+0x522))   # the record's 12-bit field source
bar0read1 $((V+0x52E))   # the STA "peer programmed" flag
bar0read4 $((V+0x190))   # the VAP identity buffer pointer (the MAC source)
bar0read4 $((V+0x4AC))   # helper (the SMAC chain record) -> call it H
bar0read4 $((V+0x4B0))   # the per-link object -> expect 0x00174BF0
```

Translate `H` with the two formulas above, then read the helper bytes:

```
# H in FW-RAM:  hp = 0x406B8000 + H ; H in PKTRAM: hp = 0x401D8000 + (H - 0x1000000)
bar0read4 $hp            # helper[0..3]: helper[0] must be 0, helper[1] = band, helper[2] = idx, helper[3] != 5
```

Decision: `helper[1]`/`helper[2]` give the AP's `(band, idx)`; if `helper[1] != 0`
the set_mac chain-A writes band 1 while the AP serves band 0 - the `[V*]`
`ctx_create_band` observation - and pair B for band 0 is simply never written.

## P6 - the 12-byte record (context only; the D1/H1 lines build it)

```
for n in $(seq 0 15); do printf 'row %d: ' $n; \
  bar0read4 $((0x4023F260+12*n)) $((0x4023F260+12*n+4)) $((0x4023F260+12*n+8)); done
bar0read4 0x40865A40     # the slot allocator bitmap
```

Expected on a D1 boot: one row with `+6..11 = 00 02 01 35 69 68`. It is **not**
the gate (see REPORT sec. 6) - recorded so the two halves of the picture are
visible in one boot.

## P7 - the per-user device-pointer table (the secondary candidate)

```
bar0read4 0x4082D2A0     # CA 0x174BF0 + 0x6B0 = the SMAC block entry pointer E
# E is an SMAC-DTCM CA 0x00416480-based address; host phys = 0x401D8000 + (E & 0xFFFFF)
for u in $(seq 0 15); do printf 'user %d: ' $u; bar0read4 $((0x401D6480+4*u)); done
bar0read1 0x401D6594     # entry+0x114 state
bar0read1 0x401D6595     # entry+0x115 valid
bar0read1 0x401D6596     # entry+0x116 the beacon interval stamp
```

Non-zero per-user pointers at the AP's slot = candidate (b) is healthy (then pair
B is the answer); all zero = the user registration also failed and both must be
fixed.

## P8 - the counters (the acceptance detector)

```
bar0read4 0x4082D8B0     # CA 0x174BF0 + 0xCC0: byte0 = producer, byte1 = descriptor
```

Read before and after the stimulus. The auth is MAC-accepted **iff** the producer
moves across it (and then `g1 id13` / the parse line follows).

## P9 - the log ring (only if a frame is accepted but not delivered)

```
bar0read4 0x407D01CE     # ring base CA 0x1181CE  (best effort; see ../wifi-rx-post-class)
```

## P10 - THE WRITE: complete pair B at the AP's slot (the fix candidate)

Only after P4 located the slot (a slot whose `A0/A1` already hold the AP MAC;
else the slot from P5's `helper[1]/[2]`). Two u32, the exact values the vendor's
AP set_mac writes via CA `0xBC830`:

```
O=$(printf '0x%X' $((0x403FA000 + 0x80*k)))   # band0; 0x4041A000 for band1; k from P4/P5
bar0write4 $(printf '0x%X' $((0x${O#0x} + 0xF4))) 0x00000200   # pair B word0
bar0write4 $(printf '0x%X' $((0x${O#0x} + 0xF8))) 0x68693501   # pair B word1
bar0read4  $(printf '0x%X' $((0x${O#0x} + 0xF4))) \
           $(printf '0x%X' $((0x${O#0x} + 0xF8)))              # VERIFY the readback
cat $D/boot $D/status               # page golden:1 / mask 0
```

Then the stimulus (a client auth to the AP), then P8 + the `g1 id13` /
`rx_parse` line.

* If the readback **is** the value and the auth is accepted -> the wall was pair B;
  make it permanent with the vendor-parity line (FIRE-RECIPE H5b) or fold the
  write into the module.
* If the readback **is 0** despite the write -> the register has a different read
  view / a write guard (the classgate lesson); record it and go to H5b/H5c.
* If the readback sticks but the auth is still not accepted -> pair B is necessary
  but not sufficient; report P4/P5/P7 and stop (do not stack more writes).

## Decision matrix (one boot)

| P4/P5 finding | P10 result | next |
| --- | --- | --- |
| pair A at idx0, pair B 0, helper band0/idx0 | auth accepted | pair B is the gate -> make permanent (H5b) |
| pair A at idx0, pair B 0, helper band1 (or idx != 0) | write at the helper slot; accepted | the `(band, idx)` mismatch is the root cause -> fix the create/band binding |
| pair A at another slot | write there; accepted | same, and record that idx0 is a decoy |
| pair B already non-zero everywhere | - | pair B is not the gate: read P7 (per-user) and P9, and go to the `0x00416480` control block (`+0x114/+0x115`) |
| any write does not read back | - | the register is guarded: use the firmware route (H5c) |
