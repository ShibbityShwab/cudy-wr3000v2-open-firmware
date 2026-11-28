# PROBES - read-only probe packs for the TX/RX/security/PM reversal

**Lane:** `wifi-datapath-rev`. Host-only document: it defines **read-only** probes for
an attended bench session; this lane ran none of them. Every address is a derived
constant from `DATAPATH-REFERENCE.md`; no vendor byte/artifact is reproduced here.

Rules that always apply (from `BENCH-FACTS.md` / hard rules):

* **Never write CA `0x400392F0`** (firmware-owned dispatch ack). Never read the RC misc
  window `0x10161000`.
* Probes are reads only. A probe that needs a write (drain/ack) is out of scope here —
  those belong to the mailbox/publish lanes, not the datapath.
* One probe pack per boot; record raw values. A probe that disagrees with the
  expected column is a **fact about the unit**, not a failure of the pack.

## R0. Address-formula preflight (do this first; everything else depends on it)

| # | object | CA | BAR0 | phys | expected | tells you |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| R0.1 | firmware region-5 anchor (image header) | CPU 0x00040000 | `0x6F8000` | `0x406F8000` | `0x00046971` | region-5 window formula `BAR0 = 0x6B8000 + R` is right |
| R0.2 | firmware RAM anchor (ready routine) | CPU 0x000C6E14 | `0x77EE14` | `0x4077EE14` | `0x43F8E92D` | the same window reads live code, not stale alias |
| R0.3 | PKTRAM formula anchor (ready-id2 word) | CA 0x01060850 | `0x238850` | `0x40238850` | `0x01060850` | region-2 formula `BAR0 = 0x1D8000 + (CA-0x1000000)` is right |
| R0.4 | IO formula anchor (D2H bitmap register) | CA 0x40039014 | `0x3F1014` | `0x403F1014` | see R2.1 | region-3 formula `BAR0 = 0x3B8000 + (CA-0x40000000)` is right |

If R0.1/R0.2 fail: the firmware was reloaded/relocated — do **not** trust any runtime-RAM
CA below; use the current map's formula. If R0.3 fails: the PKTRAM window changed —
flag and skip R3.3/R1.5. If R0.4 fails: skip the IO probes.

## R1. TX datapath pack (read-only)

The MAC host-interface block is **slot 5**, base CA `0x40040000` (band 0) /
`0x40060000` (band 1); host BAR0 = `0x3B8000 + (CA - 0x40000000)`.

| # | object | CA | BAR0 | phys | width | expected | meaning |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| R1.1 | band0 `tx_ba_info` depth | 0x40040000 | `0x3F8000` | `0x403F8000` | u32 | `0x00000100` (bits15:0 = 256) once the vendor init chain ran | completion-BA buffer depth; 0 uninitialised |
| R1.2 | band0 `tx_ba_info` buffer devVA | 0x40040004 | `0x3F8004` | `0x403F8004` | u32 | nonzero devVA (live example `0x83FD7000`, unit-specific) | where the 8-byte completion records live (device-side) |
| R1.3 | band0 MSDU-info ring pointer table base | 0x40040010 | `0x3F8010` | `0x403F8010` | u32 | `0x02060850` on a vendor-brought-up unit (ACP alias of PKTRAM CA 0x01060850) | the MAC's ring pointer table; 0 = RX/TX rings not wired |
| R1.4 | band0 RX/TX buffer-length word | 0x4004001C | `0x3F801C` | `0x403F801C` | u32 | `0x00B0063C` (`rx_small=0xB0`, `rx_norm=0x63C`) | RX buffer geometry the MAC was given |
| R1.5 | band1 copies of R1.1-R1.4 | 0x40060000/04/10/1C | `0x418000/04/10/1C` | `0x40418xxx` | u32 | same shapes | the vendor programs both bands; a zero on band 1 means that band's init never ran |
| R1.6 | host-MAC interrupt mask | 0x40040048 | `0x3F8048` | `0x403F8048` | u32 | vendor live `0xFFFFFCC1`; our stack uses its own handled mask (diff = our handled bits) | which host-MAC events are unmasked |
| R1.7 | TXQ table devVA, per chip | (firmware object) CA `0x00167954 + chip*0x252C + 0x2524` | `0x6B8000 + CA` | `0x40000000 + BAR0` | u32 | nonzero devVA after H2D `g0 id1` key 0x0320; equals the devVA the host sent in that message | proves the firmware consumed the TXQ-table sync |
| R1.8 | RX data `cmp` ring wptr/rptr | 0x4004004C / 0x40040040 | `0x3F804C` / `0x3F8040` | `0x403F804C` / `0x403F8040` | u32 | packed `idx[14:0] | phase<<15`; **wptr advances with RX traffic** | liveness of the RX ring flow, independent of HCC |
| R1.9 | RX free-ring producers | 0x40040038 / 0x4004003C | `0x3F8038` / `0x3F803C` | `0x403F8038` / `0x403F803C` | u32 | packed index, advanced by the host | host posted free buffers |
| R1.10 | PKTRAM MSDU-info pointer table head | CA 0x01060850 | `0x238850` | `0x40238850` | 4×u32 | first words = ring devVAs (nonzero) on a wired unit | the MAC-visible ring table; cross-check shape with R1.3 |

**What a good TX pack looks like:** R1.3 nonzero and equal to `0x02060850`, R1.1 = 0x100,
R1.10 nonzero, R1.7 equal to the devVA sent in the 0x320 message. Any of these zero ⇒ the
path was never wired on that boot, and the TX attempts are being dropped before the MAC.

**Not devices-readable:** the host-DRAM TXQ table / MSDU-info rings / per-frame entries —
they are in host memory; read them from our driver, not from the device.

## R2. RX datapath pack (read-only)

| # | object | CA | BAR0 | phys | width | expected | meaning |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| R2.1 | D2H pending bitmap | 0x40039014 | `0x3F1014` | `0x403F1014` | u32 | vendor pre-service `0x4`; after service bit 6 (`0x40`) or bit 3 (`0x8`) per the publish lane; **must not stay 0x4 forever** | D2H deposit pending; a stuck 0x4 blocks *all* D2H including the g1 id13 mgmt frames |
| R2.2 | H2D pending mask | 0x40039010 | `0x3F1010` | `0x403F1010` | u32 | 0 after the firmware consumed the message; nonzero = stuck H2D | control-path liveness |
| R2.3 | RX norm free-ring addr / small free-ring addr / cmp-ring addr | 0x40040020 / 0x40040024 / 0x40040028 | `0x3F8020/24/28` | `0x403F8020/24/28` | u32 | nonzero devVAs | the three RX rings are programmed |
| R2.4 | RX norm/small free-ring sizes, cmp-ring size | 0x4004002C / 0x40040030 / 0x40040034 | `0x3F802C/30/34` | `0x403F802C/30/34` | u32 | `0x100` / `0x200` / `0xFFF` | ring depths as programmed |
| R2.5 | RX norm/small free-ring rptrs (device) | 0x40040050 / 0x40040054 | `0x3F8050` / `0x3F8054` | `0x403F8050` / `0x403F8054` | u32 | must advance while frames arrive | device consumed host free buffers |
| R2.6 | RX cmp-ring rptr | 0x40040040 | `0x3F8040` | `0x403F8040` | u32 | advanced by the host consumer; used-index formula packed | host consumed completions |
| R2.7 | RX ring buffer-length word (sanity twice) | 0x4004001C | `0x3F801C` | `0x403F801C` | u32 | `0x00B0063C` | must match what the driver posted |
| R2.8 | D2H g1 id13 evidence | host driver log (`d2h.c`), not a register | — | — | — | a line per delivered mgmt frame: `total = 0x3C + frame_len`, tag 0x5A5A, dst nibble 0 | the firmware→host mgmt flow is the one whose 48-byte info is decoded in the reference §3.3 |
| R2.9 | SMAC completion ring (band0) | CA 0x00174F38 | `0x82CF38` | `0x4082CF38` | object | bit-armed ring (stride/depth/base/armed bit 0x2000000 per `wifi-rx-pool-writer` E3) | per-band hardware RX completion source; nonzero base/depth means the SMAC path is armed |

**Expected RX signature:** R2.1 not stuck, R2.5 advances with traffic, R2.2 drains. If
R2.5 advances but no g1 id13 lines appear, the drop is in the firmware gates
(G4/G6/G7/G8, reference §3.5) — which is exactly what the info-block probe R2.10 is for.

| # | object | CA | BAR0 | phys | width | expected | meaning |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| R2.10 | last normalized info block for a delivered frame | (firmware node, runtime) — not a fixed CA | — | — | — | 0x30 bytes seen via the g1 id13 wire capture | for a live capture: verify `info+0x11 == total-60`, `info+0x15` = FC word, `info+0x13` = user index, `info+0x07` = channel, `info+0x27` = RSSI |

## R3. Security pack (read-only)

| # | object | CA | BAR0 | phys | width | expected | meaning |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| R3.1 | SEC status register | 0x40101920 | `0x4B9920` | `0x404B9920` | u32 | idle/ready value; sampled before and after a key install | part of the key-engine handshake (`FUN_000B286C` reads it) |
| R3.2 | SEC command register | 0x40101924 | `0x4B9924` | `0x404B9924` | u32 | 0 when idle; **nonzero (or transitioning) during an install**; the firmware clears it after the ack | writing is firmware-only; read-only probe |
| R3.3 | SEC ack/status | 0x40101928 | `0x4B9928` | `0x404B9928` | u32 | **bit 2 = accepted/complete** when the install succeeded (the helper polls exactly this bit) | the one visible success bit of the key path |
| R3.4 | band0 SMAC chain-A key-access word | 0x4004200C | `0x3FA00C` | `0x403FA00C` | u32 | bits 0-1 = 3 during/after an install (the installer ORs 3) | chain-A key-access enable |
| R3.5 | band1 copy of R3.3/R3.4 | 0x4006200C (band1 chain) / 0x40101928 (shared SEC) | `0x41A00C` / `0x4B9928` | `0x4041A00C` / `0x404B9928` | u32 | same shape on 5 GHz | two bands, same SEC engine handshake |
| R3.6 | group-key table (band0, idx 0..15) | CA 0x01067860 + idx*0x1C (band1 = +0x1C0) | `0x23F860 + idx*0x1C` | `0x4023F860 + idx*0x1C` | bytes | entry `+0xA` low nibble = cipher class; entry `+0x9` bit7 and `+0x1` bit7 are write flags set by the installer (`|=0x80`); zero before any install | proves the firmware wrote a hardware group-key table |
| R3.7 | STA-key table (per user) | CA 0x01064260 + user*0x50 | `0x23C260 + user*0x50` | `0x4023C260 + user*0x50` | bytes | entry `+0xA` **high** nibble = cipher class after a pairwise install; zero before | per-station hardware key slot |
| R3.8 | per-key cipher context | CA 0x0107A7E0 + slot*0x20 | `0x2527E0 + slot*0x20` | `0x402527E0 + slot*0x20` | 0x20 B | nonzero after install (key/IV material is hardware-side; report presence only, never dump key bytes) | cipher context written by the installer |

**Probe hygiene:** R3.6-R3.8 are **key storage**. Read only the presence/flags bytes
listed (not key material), and never copy them into tracked text or a log that leaves the
bench. A "before install = zero, after install = cipher class/flag" pair is the whole
proof needed.

**Expected security signature:** R3.3 bit 2 sets after a successful 0x0078; R3.4 gets
bits 0-1; R3.6/R3.7 show a class nibble in `+0xA`. If R3.3 never sets, the cfg event did
not reach the worker (0x0078 gate: key_index ≤ 5, cipher ≤ 0x0D, key_len/seq_len bounds).

## R4. Power-management pack (read-only)

| # | object | CA | BAR0 | phys | width | expected | meaning |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| R4.1 | per-band SMAC/TX enable | 0x40101220 | `0x4B9220` | `0x404B9220` | u32 | bit1 = 1 on a working 2.4 GHz band; bit0 = 1 on 5 GHz | band TX enable gate |
| R4.2 | per-band suspend latch | 0x40101208 | `0x4B9208` | `0x404B9208` | u32 | 0 when the band runs; 5 GHz `0x1|0x4`, 2.4 GHz `0x2|0x8` when suspended | beacon/TX suspend latch |
| R4.3 | clock/power enable + settle | 0x401015CC | `0x4B95CC` | `0x404B95CC` | u32 | 0 on the working 2.4 GHz band; non-0 during analog/clock transitions | power/clock enable (not TBTT) |
| R4.4 | settle delay paired value | 0x400024B0 | `0x3BA4B0` | `0x403BA4B0` | u32 | 100 when a transition helper runs | saved/restored delay |
| R4.5 | 5 GHz TRX enable trio | 0x4010E150 / 54 / 58 | `0x4C6150/54/58` | `0x404C6150/54/58` | u32 | `0x33` / `0xFF` / `0xFF` on a started 5 GHz band | TRX enable worker output |
| R4.6 | 2.4 GHz TRX enable pair | 0x4010820C / 0x40108214 | `0x4C020C` / `0x4C0214` | `0x404C020C` / `0x404C0214` | u32 | enable-worker values on 2.4 GHz | per-band TRX |
| R4.7 | PM state object state byte | CA 0x00117C00+0x250 = 0x00117E50 | `0x7CFE50` | `0x407CFE50` | u8 | 0/1 = host sleep not allowed; **2 = the notify path will fire** | firmware PM state; the notify at `+0x270/+0x284` only runs when this is 2 |
| R4.8 | PM state object notify handle/args | CA 0x00117C00+0x270/+0x274/+0x284 = 0x00117E70/74/84 | `0x7CFE70/74/84` | `0x407CFE70/74/84` | u32 | non-zero handles when the object is initialised | who gets notified on the PM handshake |
| R4.9 | host-visible PM pointer regs | 0x40101250 / 0x40105030 | `0x4B9250` / `0x4BD030` | `0x404B9250` / `0x404BD030` | u32 | value **0x00117C00** (the PM object CA) | the firmware handed the PM object to the device side |
| R4.10 | PM/SLP trigger + status | 0x4000604C / 0x40006050 | `0x3BE04C` / `0x3BE050` | `0x403BE04C` / `0x403BE050` | u32 | trigger 0 when idle; status **bit 4** = handshake accepted | the firmware sleep-handshake register pair used by the PM service at CA 0x040524 (event 0x46) |
| R4.11 | user PS state byte | per-user struct +0x112 — **base CA [U]** | — | — | u8 | 2 after a `smac_user_ps_*` ISR fires | PS state marker; needs the user-struct base (band object path) resolved first |
| R4.12 | platform sleep-arming vote | in host RAM (`g_wlan_pm_info+0x124` in the platform module) — host-side, not a device probe | — | — | u32 | 0 = sleep timer cannot arm (the stock case) | explains why R4.7 never reaches 2 on stock |

**Expected PM signature on stock:** R4.9 = 0x00117C00 (object linked), R4.7 = 0 or 1
(never 2 because the host vote is dead), R4.1 bit1 = 1. If R4.7 = 2 unexpectedly, the
platform vote was written by something — do not start the sleep handshake without the
recovery door.

## R5. Cross-path one-glance matrix

| subsystem | the single most telling read | healthy value |
| --- | --- | --- |
| TX wiring | MAC slot-5 `+0x10` (band 0) R1.3 | `0x02060850` |
| TX ring table | PKTRAM CA 0x01060850 R1.10 | nonzero ring devVAs |
| RX ring flow | D2H bitmap R2.1 + cmp wptr R1.8 | bitmap not stuck; wptr advances |
| RX mgmt flow | driver D2H log R2.8 | g1 id13 lines with tag 0x5A5A |
| crypto installed | SEC ack R3.3 bit2 + group table R3.6 | bit2 sets; cipher nibble in entry `+0xA` |
| PM alive | PM state byte R4.7 + object link R4.9 | R4.9 = 0x00117C00; R4.7 = 1 (PM off) |
| band up | TX enable R4.1 + TRX R4.5/R4.6 | bit set / worker values present |

If a probe pack is being used to *debug* a failing data path, take R0 first, then R1.3 +
R1.10 + R2.1 in that order: those three separate "never wired", "wired but not served"
and "served but never delivered" without any write.
