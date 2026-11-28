# PROBES - the one-boot pack: read the AP's receive-address entry, complete it, re-test the auth

Read-only except **P10** (pair B) and **P11** (`bit3`, diagnostic). Use the Lead's proven
identity-window path (`bar0readN` / `bar0writeN`; `phys = 0x40000000 + BAR0 offset`) exactly as
the earlier fires did. One coherent boot; page `golden:1 / mask 0` before and after every write;
no retries on a failed width; no stacked writes after a FAIL.

Device gate:

```
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status            # expect page 0x86807FEF / 1 / 0 (golden, mask 0)
```

Derivations (TABLES T7): firmware-RAM object `phys = 0x406B8000 + CA`; PKTRAM
`phys = 0x401D8000 + (CA − 0x01000000)`; Wi-Fi internal register
`phys = 0x403B8000 + (addr − 0x40000000)`.

---

## P0 - the boot state (gate)

```
cat $D/boot $D/status            # golden:1 / mask 0; the AP must have started (hostapd + beacon)
iw dev wlan0 info                # AP-ENABLED, channel 6 (or the fire's channel)
```

## P1 - the AP VAP object and the mode byte (the branch selector)

VAP context CA `0x01010F18` → PKTRAM phys **`0x401E8F18`** (read it from the driver's dmesg
`vap=0x…` line if the line prints a different VAP).

```
V=0x401E8F18
bar0read1 $((V+0x3E9))   # mode byte: 2 = our D1 record line; 0 = chain branch on the next set_mac
bar0read1 $((V+0x004))   # VAP type: 2 = AP (the chain branch's pair-B test), 1 = STA
bar0read2 $((V+0x522))   # the role source u16[vap+0x522]; stock/bench expect 0
bar0read1 $((V+0x52E))   # STA peer-programmed flag
bar0read4 $((V+0x190))   # VAP identity buffer pointer (the MAC source)
bar0read4 $((V+0x4AC))   # helper H (the SMAC chain record)
bar0read4 $((V+0x4B0))   # per-link object -> expect CA 0x174BF0 (band0)
```

## P2 - the chain base the encoders actually use

```
bar0read4 0x4082CE90     # CA 0x174BF0 + 0x2A0 = u32[band0 ctx + 0x2A0]  -> expect 0x40042000
bar0read4 0x4082DCB8     # CA 0x175A18 + 0x2A0 = u32[band1 ctx + 0x2A0]  -> expect 0x40062000
```

If either reads 0, stop: the base is built at runtime — record it and use the read value.

## P3 - the band publish (the 2.4 band is bound)

```
bar0read4 0x40816408     # CA 0x0015CA08 + 0x1A00 -> expect 0x00174BF0
```

## P4 - the core read: all 16 chain slots, both pairs, both bands

The earlier fires only ever read idx0. Read the whole array:

```
# band0 base phys = 0x403FA000 ; band1 = 0x4041A000 (from P2, translated by T7)
for k in $(seq 0 15); do
  O=$((0x403FA000 + 0x80*k))
  printf 'band0 k=%2d A=%08x/%08x B=%08x/%08x\n' $k \
    "$(bar0read4 $((O+0xEC)))" "$(bar0read4 $((O+0xF0)))" \
    "$(bar0read4 $((O+0xF4)))" "$(bar0read4 $((O+0xF8)))"
done
# repeat with base 0x4041A000 for band1
```

PASS expectations either way:

* **both pairs on one slot** = `0x00000200` / `0x68693501` — the receive address is complete for
  that slot; record `(band,k)` and skip to P8;
* **pair A only, pair B = 0** — the half-programmed entry the bench saw at idx0 (the set_mac
  record branch skipped the chain encoders) → P5 then P10;
* **no slot with the AP MAC** — the chain branch never ran or landed elsewhere → P5 identifies
  `(band,idx)`; if the helper says band1, cause 2 (the create/band binding) is live.

## P5 - the helper bytes (the slot the chain branch writes)

Translate `H` (P1) with T7 (firmware-RAM or PKTRAM form), then:

```
bar0read4 $hp            # helper[0]=chip, helper[1]=band, helper[2]=idx, helper[3]!=5
```

If `helper[1] != 0` the set_mac chain branch writes **band1** while the AP serves band0 — the
pair must be written at the AP's own slot (P4) or the create/band binding fixed.

## P6 - the 12-byte record (context only, not the gate)

```
for n in $(seq 0 15); do printf 'row %d: ' $n; \
  bar0read4 $((0x4023F260+12*n)) $((0x4023F260+12*n+4)) $((0x4023F260+12*n+8)); done
bar0read4 0x4023EE84     # bucket head for hash 0x109 (the AP MAC)
bar0read2 0x40865A40     # the slot allocator bitmap
```

Expected on the D1 line: a row with `+6..11 = 00 02 01 35 69 68` and **`+4..5 = 0x0009`
(band0) / `0x000B` (band1)**. A `0x0001` row is a peer/user-kind entry (T4) — record it and run
P11 only as the diagnostic.

## P7 - the per-VAP SMAC record and the per-user table (cause 3)

```
bar0read4 0x4082D2A0     # CA 0x174BF0 + 0x6B0 -> the SMAC entry pointer E
bar0read1 $((V+0x494))   # the first 1..4 bytes of the per-VAP MAC copy (CA 0xBD114)
bar0read4 0x4082D8B0     # per-link+0xCC0 the RX entry counter (byte0 producer, byte1 descriptor)
for u in $(seq 0 15); do bar0read4 $((0x401D6480+4*u)); done   # per-user device pointers
bar0read1 0x401D6594     # +0x114 state
bar0read1 0x401D6595     # +0x115 valid
bar0read1 0x401D6596     # +0x116 beacon interval stamp
```

Non-zero per-user pointers at the AP's slot = the user-start path ran; the `vap+0x494` MAC copy
must equal the AP MAC (if it is stale/zero, the `0x0065`/`0x0073` start ran **before** the
set_mac; ordering fix in FIRE-RECIPE).

## P8 - the counters (the acceptance detector)

```
C0=$(bar0read4 0x4082D8B0)     # before the stimulus
# ... run the auth stimulus (client/hostapd) ...
C1=$(bar0read4 0x4082D8B0)     # after
```

The auth is MAC-accepted **iff** the producer byte moves (and then `g1 id13` / `rx_parse`
delivers subtype `0x0b`).

## P9 - the SMAC mode/event words (the whole-band gates)

```
bar0read4 0x403FA050     # SMAC +0x50 mode word   (bench: 0xF3BD027B; writable bits are masked)
bar0read4 0x403FA054     # SMAC +0x54 mode word   (bench: 0x00000002)
bar0read4 0x403FA0E8     # SMAC +0xE8 event mask  (bit2 must be 0 = RX-complete unmasked)
```

Do not write these (the accept-all host write was already tested and did not help).

## P10 - THE WRITE: complete pair B at the AP's slot (FIX B)

Only after P4 located the slot (a slot whose pair A already holds the AP MAC; else the slot from
P5's `helper[1]`/`helper[2]`). Two u32, the exact values the vendor's AP set_mac writes via
CA `0xBC830`:

```
O=$((0x403FA000 + 0x80*k))       # band0; 0x4041A000 for band1; k from P4/P5
bar0write4 $((O+0xF4)) 0x00000200     # pair B word 0
bar0write4 $((O+0xF8)) 0x68693501     # pair B word 1
bar0read4  $((O+0xF4)) $((O+0xF8))    # VERIFY the readback
cat $D/boot $D/status                 # page golden:1 / mask 0
```

Decision: readback correct + auth accepted → pair B was the gate (make permanent with FIX A);
readback 0 → the register is write-guarded (record and go to FIX A/C, no more pokes); readback
sticks but no acceptance → pair B necessary but not sufficient → P7/P5 report, stop.

## P11 - the `bit3` record write (diagnostic only, FIX D)

Only if P6 shows `row+4..5 = 0x0001` with the AP MAC in `+6..11`:

```
P=0x4023F260+12*slot
bar0write2 $((P+4)) 0x0009       # band0; 0x000B for band1 (VALID|bit3|band, role 0)
bar0read2  $((P+4))              # VERIFY
cat $D/boot $D/status
```

Expect a no-op (the writer already writes `0x0009`; the table is a firmware DB). If the auth
suddenly completes, the PKTRAM table is the hardware filter after all — report it; otherwise the
record is closed.

## P12 - the delivery witnesses (after any write)

* the client's host dmesg: `send auth try 1/3 … 3/3` **and** the success line
  (`authenticated`/connected) — a negative is only valid if the TX is confirmed;
* the driver: `g1 id13` / `rx_parse` line with `subtype=0x0b`;
* P8's producer counter moved;
* optionally an on-air capture (monitor interface) showing the auth + the ACK.

---

## Decision matrix (one boot)

| P4/P5 | P10 result | verdict → next |
| --- | --- | --- |
| pair A at idx0, pair B 0, helper band0/idx0 | auth accepted | pair B is the gate → **FIX A** (vendor parity) makes it permanent |
| pair A at idx0, pair B 0, helper band1 or idx≠0 | write at the helper slot; accepted | `(band,idx)` mismatch → fix the create/band binding (two-cycle) + FIX A |
| pair A at another slot | write there; accepted | idx0 is a decoy; the helper slot is the AP's → same |
| pair B already non-zero at the AP slot | - | pair B is not the gate → P7 (cause 3), then stop (the report's primary fix is falsified) |
| any write does not read back | - | the register is guarded → FIX A (message route) or FIX C, no more pokes |
| producer moves but no delivery | - | the wall moves to the delivery/parser lane (out of this pack's scope) |
