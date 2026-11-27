# REPORT - the SMAC per-link (per-VAP) control block at CA 0x00416480: field map, the beacon-descriptor fetch, and why the last gate is not a host register

**Lane:** `wifi-5g-tbtt`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins). **HOST-ONLY**: static decode of the pinned local
firmware + a device-free KAT. No device contact, no write, no fire. The Lead
fires with [FIRE-RECIPE.md](FIRE-RECIPE.md). Companions:
[README.md](README.md), [TABLES.md](TABLES.md),
[PROBE-PACK.json](PROBE-PACK.json),
[tools/wifi_5g_tbtt_re.py](tools/wifi_5g_tbtt_re.py), [evidence/](evidence/).

Grades: **[V]** re-derived here from the pinned firmware by the committed tool
(`--selftest` 107/107 PASS, [evidence/selftest.txt](evidence/selftest.txt));
**[V\*]** a bench datum from a committed lane / the ledger (quoted, not
re-assumed); **[I]** inference; **[U]** needs a device read. Firmware address
convention: **CA = file offset + 0x40000** of the pinned `FIRMWARE.bin`
(928,920 B, sha256 `7fc87e20…311b`).

---

## 0. THE ANSWER (one paragraph)

The "per-VAP table" at CA `0x00416480` is a **per-link (band) SMAC control
block** living in the SMAC DTCM: two 0x118-byte entries, **index = the band
index `u8[per-link+1]`** (band0 -> entry 0, band1 -> entry 1; the boot SMAC
init writes that byte at CA `0xD1D66` from the per-band loop counter, and the
beacon build CA `0xA3B8C`/`0xA3BA4` re-reads it to pick the entry). Its fields
are all **hand-off slots to the SMAC**: `+0x00..0x3F` sixteen per-user
device-space pointers, `+0x40`/`+0x44` TX-descriptor device pointers,
**`+0x48` the beacon-descriptor device pointer** (`translate(beacon record +
0x20)`, written by the 0x0065 VAP start at CA `0x46714`), `+0x4C..+0x100` the
payload buffers of the nine SMAC message channels (the band object's hardware
descriptors at `bandobj+0x410+0x28*idx` point at them and carry the ack/ring
device addresses), `+0x114`/`+0x115` a boot-written state/valid pair
(`u16 0x0100`, identical for both entries), and **`+0x116` the beacon/TBTT
interval stamp** (`u16[bandstate+0x34] >> 10` = 100 TU = `0x64`, written by
the beacon build CA `0xA3BA8` on every interval). Every writer is CPU0
firmware; **no CPU0 code reads the beacon fields back, and no literal or
device register anywhere names the table or its SMAC-side device address
`0x01416480`** - so the descriptor fetch is performed by the SMAC hard-MAC
against fixed DTCM addresses, not through any host-visible base/len/valid
register. The last host-visible things that can gate the whole chain are
therefore the **band-index byte** `u8[per-link+1]` (if band1's per-link reads
anything but 1, band1's beacon build stamps band0's SMAC block - the same
mechanism the record-apply lane found for the 2.4 GHz role write) and the
`+0x48` beacon-descriptor pointer (zero = nothing staged for that link). The
probe pack reads both plus the interval stamp in the correct DTCM window
(phys `0x401D6480` / `0x401D6598`, **not** `0x40ACE480`, which is outside every
enabled BAR0 viewport): if band1's byte reads 1, the record flag reads 1,
`+0x48 != 0` and `+0x116 = 0x64`, and the band is still silent, the 5G emission
is confirmed as the SMAC/TBTT hardware boundary - the documentation-only
ceiling - and the next evidence is the per-band MAC block double-sample, not a
host register.

---

## 1. The decode in one table

`idx = u8[per-link+1]` (the band index). Entry `idx` = CA `0x00416480 + 0x118*idx`.
All sites below are pinned by the KAT.

| offset | width | role | writer / consumer |
| ---: | --- | --- | --- |
| `+0x00..+0x3F` | 16 x u32 | per-user device pointers | writer CA `0xB524C` (`entry[4*u8[mctx]] = translate(obj+0x20)`), clear CA `0x5E958` |
| `+0x40` | u32 | TX-descriptor device pointer | writer CA `0x9810A` (TX submit), clear CA `0xD4780`; slot ptr at `per-link+0x6C8` |
| `+0x44` | u32 | 2nd TX-descriptor device pointer | writer CA `0x98320`, clear CA `0xD47E4`; slot ptr at `per-link+0x6E0` |
| **`+0x48`** | u32 | **beacon-descriptor device pointer** | writer CA `0x46714` (0x0065 VAP start); slot ptr at `per-link+0x6BC`; clear CA `0x8702A` |
| `+0x4C..+0xAB` | 7 x 0x10 | SMAC message payload slots (channel 0..6) | boot CA `0xD3AF6..0xD3B3E` via CA `0xB0D96` |
| `+0xAC..+0xFB` | - | not wired | - |
| `+0xFC` | u32 | payload slot (channel 8) | boot CA `0xD3B42` |
| `+0x100` | u32 | payload slot (channel 9) | boot CA `0xD3B4E` |
| `+0x104..+0x113` | - | not wired | - |
| `+0x114` | u8 | state byte (boot `0x00`) | boot CA `0xD3BF2`; checked `==1` at CA `0x5307E` [I] |
| `+0x115` | u8 | valid byte (boot `0x01`) | boot CA `0xD3BF2`; set 1 by CA `0x5308A`, CA `0xD478A` [I] |
| **`+0x116`** | u8 | **beacon/TBTT interval (TU)** | beacon build CA `0xA3BA8` |
| `+0x117` | u8 | unreferenced | - |

The entry is 280 bytes because the **per-link beacon record**
(`per-link+0x6B8`, allocated 0x118 by the VAP start) is the same size class:
[V] both allocations are `mov.w #0x118` (CA `0x46518`, CA `0xD3AE2`).

## 2. Instruction-level proof of each row [V]

### 2.1 The table starts where the boot DTCM parameter block ends

Entry A (the boot hand-off) needs the table base only as a bound:

```
0x46CD6  ldr r4, [pc, #0x108]   -> literal pool CA 0x46DE0 = 0x00416400
0x46CDA  ldr r7, [pc, #0x108]   -> literal pool CA 0x46DE4 = 0x00416480
0x46CE4  subs r7, r7, r4        -> 0x80
0x46D7E  bl 0xC1E0C             -> memset(0x416400, 0x80, 0)
0x46D84  str r3, [r4]           -> *(u32*)0x416400 = custom_plat[+0]
```

So the 0x80-byte parameter block is `0x416400..0x41647F` and the table begins
immediately after it. `0x00416480` appears as a literal word **exactly four
times in the whole image**, and all four are the sites analysed here: entry A
`0x46DE4`, teardown `0x5E9B8`, beacon build `0xA3C44`, boot init `0xD3C5C`
(KAT L1-L6).

### 2.2 The boot SMAC init (CA `0xD1B68`) builds both entries

Inside the per-band loop (`r4 = band object + 0x40`, stride 0xE28):

```
0xD3AE2  mov.w r8, #0x118
0xD3AE6  ldr.w sb, [pc, #0x174]     -> CA 0xD3C5C = 0x00416480
0xD3AEC  mla r6, r8, r2, sb         -> r6 = table + 0x118*r2
  ... for r1 = 0..6,8,9: r2 = r6 + {4C,5C,6C,7C,8C,9C,AC,FC,100};
      bl 0xB0D96(bandobj, r1, r2)  -> the 9 SMAC message channels
0xD3B5A  ldrb r2, [r4, #-0x3f]      -> r2 = u8[bandobj+1] = band index
0xD3BC6  mla r2, r8, r2, sb
0xD3BCA  str.w r2, [r4, #0x670]     -> bandobj+0x6B0 = entry base
0xD3BEA  mla r2, r3, r2, sb         -> entry (again, tail block)
0xD3BEE  mov.w r3, #0x100
0xD3BF2  strh.w r3, [r2, #0x114]    -> entry+0x114 = 0x0100  (state 0, valid 1)
0xD3BF6  add.w r3, r2, #0x40
0xD3BFA  str.w r3, [r4, #0x688]     -> bandobj+0x6C8 = &entry+0x40
0xD3BFE  add.w r3, r2, #0x114
0xD3C02  addw r2, r2, #0x115
0xD3C06  str.w r3, [r4, #0x694]     -> bandobj+0x6D4 = &entry+0x114
0xD3C0A  str.w r2, [r4, #0x698]     -> bandobj+0x6D8 = &entry+0x115
0xD3C10  mov.w r3, #0x118
0xD3C14  mla r2, r3, r2, sb
0xD3C18  adds r2, #0x44
0xD3C1A  str.w r2, [r4, #0x6A0]     -> bandobj+0x6E0 = &entry+0x44
```

Two consequences: (a) the boot init writes **both** entries identically
(`+0x114 = 0x0100`, the nine channel payload pointers, the slot pointers), so
the table itself is band-symmetric; (b) the **index is `u8[bandobj+1]`**, which
the same loop writes at CA `0xD1D66` as the band number:

```
0xD1D66  strb r3, [r4, #-0x3f]   -> bandobj+1 = r3
0xD1D6A  adds r3, #0
0xD1D6C  it ne
0xD1D6E  movne r3, #1            -> r3 = min(band, 1)
```

So `u8[per-link+1]` is the **band/link index**, not a per-VAP role. On the
band-0 object (`CA 0x174BF0`) it is 0, on band-1 (`CA 0x175A18`) it is 1. The
beacon build uses the same byte to choose the SMAC block
(`0xA3B8C ldrb r2,[r2,#1]`, `0xA3BA4 mla r2,r0,r2,r1`).

### 2.3 The beacon build stamps the interval (CA `0xA3A00`)

```
0xA3ABE  ldrh r3, [r6, #0xc]     -> u16[bandstate+0x34]
0xA3AC0  lsrs r3, r3, #0xa       -> interval in TU (100 TU = 102400 us >> 10 = 0x64)
0xA3B8C  ldrb r2, [r2, #1]       -> u8[per-link+1] = band index
0xA3B9E  mov.w r0, #0x118
0xA3BA2  ldr r1, [pc, #0xa0]     -> CA 0xA3C44 = 0x00416480
0xA3BA4  mla r2, r0, r2, r1
0xA3BA8  strb.w r3, [r2, #0x116] -> entry+0x116 = interval  (every interval)
```

This is the "beacon build writes its +0x116 with the per-band TBTT value"
fact, re-derived. Note the **only** per-band selector in this path is the
band-index byte; the code is otherwise identical for both bands [V].

### 2.4 What the SMAC fetches: the beacon descriptor pointer `+0x48`

The 0x0065 VAP start (CA `0x46394`) stages the per-link beacon state and then
publishes the device address of the staged descriptor into the table:

```
0x46588  strh.w r3, [r6, #0x6c4]   -> per-link+0x6C4 = 16
0x46590  str.w r7, [r6, #0x6c0]    -> per-link+0x6C0 = 92-byte TX descriptor
0x46596  str.w sb, [r6, #0x6b8]    -> per-link+0x6B8 = 280-byte beacon record
0x4659A  strb.w r3, [r6, #0x6c6]   -> per-link+0x6C6 = 1  (beacon state exists)
0x46708  add.w r0, sb, #0x20       -> the descriptor part of the record
0x4670C  bl 0xEE394                -> CPU address -> DEVICE address
0x46710  ldr.w r5, [r6, #0x6bc]    -> r5 = entry+0x48 (the slot the boot published)
0x46714  str r0, [r5]              -> entry+0x48 = device address of record+0x20
```

The record itself (CA `0xB5290` template builder) carries the frame address
and length the MAC actually reads:

```
0xB52CA  ldr r3, [r6, #0xc]; str r3, [r4, #8]     -> record+8 = a device A
0xB52CE  ldr r0, [r6, #8];  bl 0xEE394            -> translate -> device B
0xB52D4  str.w r0, [r4, #0xb4]                    -> record+0xB4 = frame device address
0xB52D8  ldrh r3, [r6, #0x1c]; strh.w r3, [r4, #0xb8] -> record+0xB8 = length
```

So the fetch chain is: **table entry +0x48 -> beacon record +0x20 (device
address) -> record +0xB4 = beacon frame device address + record +0xB8 =
length**. Every address in that chain is produced by the firmware's own
address translator CA `0xEE394` (see 2.6) and consumed by the SMAC; **no CPU0
code reads `+0x48` or `+0x116` back** (the only readers in the image are the
table-pointer slot stores and the teardown clears below).

### 2.5 The nine SMAC message channels point *into* the table

The boot init calls CA `0xB0D96` nine times, once per channel, with the
payload pointer = `entry+{4C,5C,6C,7C,8C,9C,AC,FC,100}`:

```
0xB0D9C  mla r0, r4(=0x28), r1(index), r0(bandobj)
0xB0DAA  add.w r0, r0, #0x410          -> descriptor base = bandobj+0x410+0x28*idx
0xB0DB8  strh.w r2(=4),  [r3, #0x416]  -> +0x06 payload stride = 4
0xB0DC0  strb.w r2(=1),  [r3, #0x410]  -> +0x00 valid = 1
0xB0DC4  str.w  r7,      [r3, #0x41c]  -> +0x0C payload pointer (the table slot)
0xB0DD6  str.w  r1,      [r3, #0x420]  -> +0x10 ack device address
0xB0DE4  str.w  r2,      [r3, #0x424]  -> +0x14 ring device address
```

and the flush routine CA `0xB2106` is the only code that writes those device
addresses (`0xB213E ldr.w r0,[r3,#0x420]; 0xB214A str r1,[r0]` and
`0xB214C/0xB2154` for the ring). These descriptors are the firmware's
**message-channel** interface, not the beacon fetch; they are listed in
[TABLES.md](TABLES.md) T4 so the probe pack can distinguish channel state from
beacon state.

### 2.6 Why the SMAC sees the table but no register names it

CA `0xEE394` is the firmware's CPU->device address translator: PKTRAM and the
TCM windows get `+0x1000000`, the firmware-RAM class gets `+0x1200000`
(`0xEE394/0xEE398/0xEE39C/0xEE3AC/0xEE3BC/0xEE3C0/0xEE3C6`; KAT T1-T6).
Applying it:

| CPU CA | device address | note |
| ---: | ---: | --- |
| `0x174BF0` (band0 per-link) | `0x01374BF0` | FW-RAM class: `+0x1200000` |
| `0x416480` (table entry 0) | `0x01416480` | SMAC DTCM class: `+0x1000000` |
| `0x01067260` (admission row) | `0x02067260` | PKTRAM class: `+0x1000000` |

**No literal word in the image equals `0x01416480` or `0x01416598`, and the
secondary-core ITCM/DTCM blobs never name `0x00416480`** (KAT L7-L10). The
per-band MAC block init is a 23-entry `{u16 offset,u16 value}` table
(`0x105714`/`0x105770`) plus the reset pulse and the enable words
(`0x40108214`/`0x4010C220`, `0x4011080C`/`0x4011480C`, `0x40101220`); there is
no descriptor base/length/valid register for the beacon anywhere in the
image's literals. The SMAC therefore reads the per-link block **by fixed DTCM
address**, and the TBTT/descriptor fetch has no host-visible register to name.
The firmware-internal TBTT window `0x40101584..AC` is not it either: its only
writer is CA `0xF3B22`, called only from the per-link join state machine, and
it reads all-zero on the working band-0 AP path
(`../wifi-beacon-driver-id/REPORT.md` §3.5) [V + V\*].

### 2.7 Teardown/stop: the only readers of the slots

```
0x5E984  ldrb r3, [r3, #1]        -> per-link index (band)
0x5E986  ldrb r1, [r4]            -> u8[mctx] per-user slot (<= 0xF)
0x5E990  mov.w r4, #0x118
0x5E996  mla r3, r4, r3, r0
0x5E99A  str.w r2(=0), [r3, r1, lsl #2]   -> entry[slot] = 0
```

and the VAP stop CA `0x87024`: `*[per-link+0x6BC] = 0` (clears `entry+0x48`),
frees `+0x6B8`/`+0x6C0`, `+0x6C4 = 0`, `+0x6C6 = 0`; plus CA `0xD4702`:
`*[entry+0x40] = 0`, `*[entry+0x44] = 0`, `u8[entry+0x115] = 1`. These are the
**only** CPU0 reads/writes of the table fields - all teardown, never
re-validating the beacon.

## 3. The ONE field, stated honestly

There is **no single host-visible register** whose value makes the MAC
transmit the staged beacon. The decode instead names three host-visible
fields in the order they can gate the chain:

1. **`u8[per-link+1]` - the band index** (phys band0 `0x4082CBF1`, band1
   `0x4082DA19`). It selects which SMAC table entry the beacon build stamps and
   which per-user/per-band indices the data path uses. If band1's per-link
   reads anything but 1 (or band0's reads 1), the beacon state goes to the
   wrong SMAC block. This is the same byte the record-apply lane identified as
   the 2.4 GHz suppressor - here decoded as the band index rather than a role,
   which explains the mechanism (host write 1 on band0 redirects the beacon
   build to entry 1).
2. **`+0x48` - the beacon-descriptor device pointer** (phys entry0
   `0x401D64C8`, entry1 `0x401D65E0`). Non-zero = the VAP start staged a
   beacon descriptor for that link. This is the "primed" datum of the fetch;
   the table has no separate valid bit for it.
3. **`+0x116` - the TBTT interval stamp** (phys entry0 `0x401D6596`, entry1
   `0x401D66AE`). `0x64` = the beacon build ran on that band's entry; `0x00` =
   it never did.

The boot-written `+0x114/+0x115` pair (`u16 0x0100`) is **identical for both
entries**, so it cannot discriminate; it is the only candidate for a
"valid/primed" bit in the block and it is already set at boot.

## 4. The decision matrix the probe pack drives

All probes are read-only; sample before the 5G AP start, after AP-ENABLED, and
one beacon interval later ([PROBE-PACK.json](PROBE-PACK.json)).

| band1 per-link+1 (P4) | per-link+0x6C6 (P12) | entry1+0x48 (T5) | entry1+0x116 (T6c) | verdict -> next |
| --- | --- | --- | --- | --- |
| != 1 | any | any | any | the 5G context is not on band1's per-link (or the index byte was corrupted): re-check the 0x0065 VAP-start band binding (`../wifi-fw-beacon-tx` C1), not the MAC |
| 1 | low half != 1 | any | any | the beacon state was never staged on band1: the missing step is the VAP start, not the emission |
| 1 | 1 | 0 | any | the VAP start did not publish `entry+0x48` for band1: a firmware path issue at CA `0x46714` / the per-link object |
| 1 | 1 | != 0 | != 0x64 | the interval stamp never ran on band1: the per-band beacon build/cadence gate (`../wifi-beacon-driver-id` D1/D2), not the MAC |
| 1 | 1 | != 0 | 0x64 | **all host-visible state is healthy and symmetric** -> the silence is the SMAC/TBTT hardware boundary: document the ceiling; next evidence is the per-band MAC block double-sample (probe H1/H2 and the `0x40110xxx`/`0x40114xxx` blocks), not a host register |

## 5. Negative results (asserted)

* No CPU0 code reads `entry+0x48` or `entry+0x116` back; the only CPU0 reads of
  the block are the `+0x114 == 1` state check at CA `0x5307E` [I] and the
  teardown clears (§2.7) [V].
* No literal names the table or its SMAC device address `0x01416480`
  (KAT L7-L8); the secondary-core image never names `0x00416480` (L9-L10) [V].
* The table's fields are written by CPU0 and consumed by the SMAC; there is no
  host-written MAC descriptor base/len/valid register in the image [V].
* The `0x40101584..AC` TBTT window is the per-link join-path block, not the AP
  beacon arm; all-zero on the working band [V + V\*].
* The `+0x114/+0x115` pair is boot-written to `0x0100` on **both** entries:
  not a per-band discriminator [V].
* `translate(0x416480) = 0x01416480` is a **device-space** address; the host
  reaches the same memory as phys `0x401D6480` through BAR0 viewport 1. The
  FW-RAM formula's `0x40ACE480` is outside every enabled viewport [V
  arithmetic + V\* iATU table].

## 6. Honest limits

* The `+0x114`/`+0x115` **semantics** (state/valid) are [I]: the boot write
  `0x0100`, the `==1` check at CA `0x5307E` and the set-1 sites at CA
  `0x5308A`/`0xD478A` are [V], their meaning is not functionally proven.
* The `+0x48` "beacon descriptor" role is [I] (it is the descriptor part of
  the 280-byte record the 0x0065 VAP start fills; the frame address/length
  fields at record `+0xB4/+0xB8` are [V]). The exact consumer is on the SMAC
  side and stays [U].
* The band-index reading of `u8[per-link+1]` is [V] from the boot writer and
  the beacon-build index, and [I] as a semantic label; the bench read P3/P4
  settles the live values.
* The hardware-internal conclusion requires the probe pack's healthy row; the
  decode alone cannot prove the SMAC side.
* No device was contacted in this lane; no image was built.

## 7. Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-5g-tbtt
$PY $L/tools/wifi_5g_tbtt_re.py --selftest   # 107/107 PASS, exit 0
$PY $L/tools/wifi_5g_tbtt_re.py --decode     # = evidence/decode.txt
$PY $L/tools/wifi_5g_tbtt_re.py --tables     # = evidence/tables.txt
$PY $L/tools/wifi_5g_tbtt_re.py --probes     # = evidence/probes.txt
```

The pinned firmware is local and uncommitted (`--fw` / `HI5622_FW` override).
The tool never writes an image and never emits vendor firmware bytes.
