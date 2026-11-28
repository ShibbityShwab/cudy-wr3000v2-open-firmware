# FIRE-RECIPE — the class/route decision fire: catch the unicast admission, then repair it in the same boot

**Lane:** `wifi-class-route`. Host-only decode is in [REPORT.md](REPORT.md). **The Lead fires.**
This is an UNSAFE-class probe fire only in the sense that Phase 6 writes device registers; Phases
0–5 are read-only. Every write has a computed save + restore. Attended boot, recovery door armed
(`tools/fire-preflight.sh` + `tools/recovery-card.sh`), bench link verified
(`tools/bench-link.sh`, MAC `00:e0:4c:68:02:14`). No UART TX. One boot.

---

## 0. THE DECISION THIS FIRE MAKES

**M1** = the PKTRAM MAC admission table is not reachable/valid for the AP MAC at auth time →
host-writable fix (Phase 6) and PASS is expected **in this boot**.
**M2** = the table reads perfect and the auth still produces no completion → the SMAC hard
comparator; no CPU-writable lever remains, the fix is the driver message ordering (next build).

The discriminator is a **read of the table as a hash table** (pool entry + bucket link + bitmap)
plus the SMAC mask/status word, all taken **between the AP-up and the auth burst**, then the
counter read immediately after the auth.

---

## 1. BUILD / LINE

No new module is required for the read pack if the current association line already exposes the
`fwread`/`bar0read` probe helper used by the last fires (the `0x403FA0EC`/`0x4082D2B4` reads
came from that helper). If the helper is not in the current artifact, use the existing
`cfg80211_status` read path or the `tools/rsh.sh`-driven `devmem` equivalent used by the earlier
PD packs; **do not build a new module for this fire**.

Required runtime config (unchanged from the proven auth line):
`mgmt_tx=1 mgmt_rx=1 rx_parse=2` (the g1 id13 + `rx_parse` lines are the PASS evidence),
`set_mac` double-post route with the D1 gate (`[mctx+0x190]!=0 && [mctx+0x4B0]!=0 &&
[mctx+0x3E9]==2`) **and one extension: also wait `[mctx+0x522] == 0` (expected; it is never
written — the decode proved the only writer is dead code, REPORT §3.2) so the value is recorded**;
the beaconing AP (`apstart-guard.sh`: wpad stopped → wlan0 recreate → C2 → ONE hostapd).
Auth stimulus = the host as client, forced: `wpa_supplicant ap_scan=0`, `bssid 02:00:68:69:35:01`,
`scan_freq 2437` (no beacon lottery dependency), or the phone if the host NIC cannot TX.

---

## 2. THE ADDRESS PACK (every address has one source: REPORT §1–§3)

### 2.1 Static (band 0 / 2.4 GHz), committed conversions

| id | what | host phys | width | expected on a working AP boot |
| --- | --- | ---: | ---: | --- |
| P0 | SMAC mask/status word (producer gate) | **0x403FA0E8** | u32 | `bit2 == 0` (band start leaves `0x3B`) |
| P1 | SMAC W1C clear word | 0x403FA0E4 | u32 | any; compare pre/post |
| P2 | chain block mode word | 0x403FA050 | u32 | read-only datum (vendor -1 transient reads `0xF3FF03FF`) |
| P3 | chain block word | 0x403FA054 | u32 | read-only datum |
| P4 | chain pair A (TX/beacon identity) | 0x403FA0EC (u32), 0x403FA0F0 (u32) | u32×2 | `0x00000200`, `0x68693501` |
| P5 | chain pair B (TX/beacon identity) | 0x403FA0F4 (u32), 0x403FA0F8 (u32) | u32×2 | `0x00000200`, `0x68693501` |
| P6 | band-0 ctrl word0 (the 0xF4EF4 bit) | **0x40438800** | u32 | bit0 = 0 (band select; NOT an RX enable) |
| P7 | RX-mode field entry 0 | 0x403FC054 | u32 | bit26 set (`0x??000000`) |
| P8 | producer entry counter `+0xCC0` | **0x4082D8B0** | u8 | +N after the probe traffic |
| P9 | descriptor-stage counter `+0xCC1` | 0x4082D8B1 | u8 | runs with P8 |
| P10 | record size / staged flag | 0x4082D2B4 | u32 | `0x00010010` (size 0x10, staged 1) |
| **P11** | **admission pool (16 × 12 B)** | **0x4023F260** | 192 B | the AP MAC’s entry: `+4..5` = `0x0009` (VALID, band0), `+6..11` = encoded MAC |
| **P12** | **hash bucket for hash 0x109** | **0x4023EE84** (`0x4023EA60 + 0x109*4`) | u32 | **== the P11 entry address** (`0x4023F260 + 12*slot`) |
| P13 | slot bitmap | 0x40865A40 | u16 | bit(s) set for the used slots |
| P14 | role table entry for role 0 | 0x4023C260 | 0x50 B | read-only datum (role 0 is stock; entry may be empty) |
| P15 | VAP band binding | 0x4082CBF1 (`SMACobj+1`) | u8 | 0 on a band-0 AP boot; 1 = the SP-15 suppressor state |
| P16 | mctx: `+0x4B0` band obj ptr | 0x407D1C08 | u32 | non-zero |
| P17 | mctx: `+0x4B8` | 0x407D1C10 | u32 | non-zero |
| P18 | mctx: `+0x3E9` | 0x407D1B41 | u8 | 2 |
| P19 | mctx: `+0x522` role | 0x407D1C7A | u16 | expected 0 (dead-code writer; the datum that closes the role question) |
| P20 | mctx: `+0x190` MAC buffer ptr | 0x407D18E8 | u32 | non-zero → 6 B `02 00 68 69 35 01` |

If any address from P11–P15 reads unexpectedly, derive the objects instead of trusting the
static table: `bandobj = u32[0x407D1C08]` (CA); `smacobj = u32[bandobj+0x1A00]` (CA, band-0
canonical `0x174BF0`); then `SMAC base = u32[smacobj+0x2A0]` (device CA, canonical
`0x40042000`) → host phys `= base + 0x3B8000`. P11/P12 are **PKTRAM** and do not move with the
band object (canonical values above are banked from the earlier fires).

### 2.2 Derived reads (band 1, only if the 2.4 line is being compared)

SMAC base band1 `0x40062000` → phys `0x4041A000`; mask `+0xE8` → `0x4041A0E8`; ctrl
`0x400B0800` → `0x40468800`; RX-mode `0x4041C054`. Same layout.

---

## 3. THE BOOT — phases

### Phase 0 — preflight (host)
1. `tools/fire-preflight.sh`, `tools/recovery-card.sh` (READY), `tools/bench-link.sh` PASS.
2. Record `git rev-parse --short HEAD` + the module sha + the firmware sha (`7fc87e20…`). The
   last fires used the PD4 firmware; **this fire wants the PD4 (unpatched) firmware** — PD10 is
   not needed for RX and changes the beacon lottery.

### Phase 1 — boot + AP up (no writes)
3. Boot; wait for SSH; `apstart-guard.sh`; confirm `iw dev wlan0 info` (AP up, channel 6) and a
   host scan sees the BSSID. **If no beacon: stop — the auth stimulus needs the client’s own
   scan result on this host NIC; do not spend the fire.**
4. (Probe-response proof) confirm the client can send probes: `rx_parse` line subtype `0x04`
   appears at least once with `class=1 route=0x0040`.

### Phase 2 — the read pack (READ-ONLY, before the auth)
5. Read **P0–P20** into one dmesg/log block. This is the snapshot the decision uses.
6. Read P8/P9 again (delta must be 0 while idle).

### Phase 3 — stimulus
7. Fire the auth (host as client, 3 tries; or the phone). Wait 2 s.

### Phase 4 — the read pack AFTER the auth
8. Re-read **P0, P1, P8, P9, P11–P15, P18–P20** and keep the dmesg (`rx_parse`, g1 id13,
   subtype 0x0b if any, any `0xA6A/0x984/0x8A5/0x822/0x49F/0x4B3` firmware-log ids if exposed).
9. Decision table (one look):

| observation | verdict | action |
| --- | --- | --- |
| P8/P9 moved **and** a `0x0b` delivered | **the drop was not the MAC** (a different boot state) | stop; this fire has no work |
| P8/P9 **unchanged** and **P0 bit2 == 1** | the producer was masked | Phase 6-W2 (clear bit2 only), re-stimulate, re-read |
| P8/P9 unchanged, P12 != the AP entry / P11 `+4` VALID=0 / P11 band != 0 | **M1 — admission table not reachable/valid** | **Phase 6-W1**, re-stimulate, re-read |
| P8/P9 unchanged, P12 == AP entry, P11 VALID=1 band=0, P15=0, P0 bit2=0 | **M2 — SMAC comparator** | no write; capture and close the axis (REPORT §4) |
| P15 == 1 (band binding flipped) | SP-15 suppressor state; the beacon came from band0 anyway | do **not** write P15 before the AP; if M1 persists, the driver ordering fix (post-set_mac band pin) is the next build |

### Phase 5 — if the auth arrives
10. Confirm in dmesg: `rx_parse … subtype=0x0b`, `g1 id13`, `cfg80211_rx_mgmt`/hostapd
    “authenticated” line, and P8/P9 moved. Save the whole log block.

### Phase 6 — conditional repair (only if Phase 4 says M1 or masked)

**W1 — admission entry repair (M1).** Save before, restore on failure. All addresses PKTRAM,
same window class as the proven `0x403FA0EC` host write.
```
# 1) find the AP entry: scan 0x4023F260 + 12*i, i=0..15 for +6..11 == {00 02 01 35 69 68}
#    (the SMAC group-reverse encoding of 02:00:68:69:35:01); slot = i
SAVE[0..191] = read 0x4023F260 .. 0x4023F31F        (pool)
SAVE_BUCKET  = read 0x4023EE84                      (bucket[0x109])
SAVE_BITMAP  = read 0x40865A40                      (u16)
# 2) make the entry valid for band 0 with the packed MAC (entry layout: +0 next,
#    +4..5 flags u16, +6..7 mac[0..1] u16, +8..11 mac[2..5] u32)
write u32 (0x4023F260 + 12*slot)          = 0           # next = chain end
write u16 (0x4023F260 + 12*slot + 4)      = 0x0009      # VALID | bit3 | band0 (role bits 0)
write u16 (0x4023F260 + 12*slot + 6)      = 0x0200      # mac[0..1] encoded (00 02)
write u32 (0x4023F260 + 12*slot + 8)      = 0x68693501  # mac[2..5] encoded (01 35 69 68)
# 3) link the bucket and mark the slot
write u32 0x4023EE84 = 0x4023F260 + 12*slot
write u16 0x40865A40 = SAVE_BITMAP | (1 << slot)
# 4) re-stimulate, re-read P8/P9/P11/P12. If PASS -> done. If not -> restore SAVE* and continue.
```

**W2 — unmask the RX-complete producer (only if P0 bit2 set).** Minimal RMW, never the
full `0x3B` write unless bit2 is the only difference:
```
SAVE = read 0x403FA0E8
write 0x403FA0E8 = SAVE & ~0x4        # clear only bit2 (mask bit = 1)
re-stimulate; if no change -> write back SAVE
```
Rationale: the band start itself leaves `0x3B` (bits 0,1,3,4,5 masked, bit2 clear), so clearing
bit2 alone reproduces the working mask without touching the other event bits.

**W3 — never in this fire:** the chain pairs (P4/P5) are TX/beacon identity, already correct; the
ctrl bit (P6) is band select; `SMACobj+1` (P15) is the beacon suppressor — no writes there.

### Phase 7 — restore / close
11. If PASS with a repair: keep the repair for the rest of the boot, dump the full pre/post
    packs + dmesg, then `tools/bench-teardown.sh --apply`; the permanent fix goes into the driver
    AP line (the message/ordering rung named by the Phase-4 verdict).
12. If M2: no restore needed (no writes); capture P0–P20 + dmesg and close the 2.4 RX axis at the
    SMAC boundary (documented), opening the driver-ordering rung instead.

---

## 4. PASS / FAIL

* **PASS** = (a) the client’s auth becomes an arrival: P8/P9 move across the auth **or** a
  `rx_parse … subtype=0x0b` / `g1 id13` line appears; **and** (b) hostapd logs the client
  authenticated (`AUTH`/`authenticated` line); **and** (c) page golden / mask 0 (no fault).
* **FAIL-M1** = the auth still has no arrival after W1 with P11/P12 re-read nominal → the SMAC
  table is not the RX matcher after all; escalate to the driver ordering rung (create→band
  start→set_mac ordering, per the vendor boot) — report the P-pack.
* **FAIL-M2** = everything nominal before any write and no arrival → hard comparator; no more
  host pokes on this axis.

## 5. SAFETY

* All Phase-6 writes are single-word RMW on PKTRAM/device-IO registers already touched by the
  proven PD16/PD18 host writes; save/restore recorded before each write.
* Never write `CA 0x400392F0`, never read `0x10161000`, never `rmmod` the vendor modules, never
  replace `/etc/rc.d/luofu`.
* If the page/mask degrades after a write: power-cycle, restore the MD5-verified snapshot,
  re-run the PD4 line; do not retry the write blind.

---

## ROUND-87 REVISION (2026-11-30 02:10) — provenance, the copy, and which readouts not to trust

Pre-registered from the round-86/87 live checks (read-only; no fire, no writes).

1. **The admission record's provenance is resolved — `[mctx+0x3E9] = 0` at idle is the
   RESTORED value, not a skipped branch.** The stockparity driver's `set_mac_twice` path posts
   key 0x0000 twice; for the second post it pokes `u8[mctx+0x3E9] = 2` (so CA 0x840E4 takes the
   admission-record branch), then restores it to 0. The driver's own readback agrees this boot:
   `bitmap=0x00000001`, row0 `next=0 / flags=0x02000009 / mac=0x68693501`. Phase 2 must read the
   pool **after the AP is up** (the record is built at set_mac time, before the 0x0065); a
   gate-byte read alone cannot decide provenance.
2. **P14 correction: the 0x0065 worker's MAC copy lives at `mctx+0x494` (`0x407D1BEC`), not at
   the VAP object's `+0x494`.** Live: `0x407D1BEC = 0x69680002`, `0x407D1BF0 = 0x00000135`
   = `02 00 68 69 35 01`. The old P14 address `0x401E93AC` is a different (PKTRAM) object and
   reads 0; that is **not** a gap. Update the pack: P14 -> `0x407D1BEC`; keep `0x401E93AC` as a
   datum only.
4. **Do not trust the driver's chain/identity post-read dmesg lines as evidence.** On the
   round-86 boot the driver logged `fw_mac=06:05:04:03:02:01`, `smac band0 idx0=
   0x00000200/0x00000000`, `band1=0x00000605`, while direct `bar0read3` reads show the correct
   BSSID at `VAP+0` (`0x401E8F18`), `mctx+0x494`, and both chain pairs
   (`0x403FA0EC/F0 = 0x200/0x68693501`). The driver's probe window is missing the +0x3B8000
   device->host translation; `06:05:04:03:02:01` is the selftest sentinel. The fire's evidence
   MUST come from `bar0read3` (or a corrected driver probe), not from those lines.
5. **Baseline to compare against (round-86 boot, AP up, idle):** P0 `0xc6000002` (bit2 clear),
   P1 `0x80`, P2/P3 `0xf3bd027b`/`0x02`, P4/P5 `0x200`/`0x68693501` both pairs, P6 `0x40438800=0`,
   P7 `0x403FC054=0x14000809`, P8/P9 `0x19`/`0x19` idle, P10 `0x00010010`, P11 row0
   `0/0x02000009/0x68693501`, P12 `0x01067260`, P13 `0x0001`, P15 `0`, P16 `0x00174BF0`,
   P17 `0x0015CA08`, P18 `0` (restored), P19 `0`, P20 `0x01010F18`.
6. **NEW PRECONDITION — prove the client actually transmits the auth.** No lane has ever
   captured the client's unicast auth on air; every "the box dropped it" reading assumes it.
   Before the stimulus, capture with a second observer (the laptop's monitor interface or a
   phone sniffer) and require one frame with `DA=02:00:68:69:35:01`, `SA=<client>`, subtype
   `0x0b`. If absent, the fire is INVALID (the client never put it on air) — do not spend the
   boot and do not conclude anything about the box. The observer tool is
   [tools/auth-sniff.py](tools/auth-sniff.py) (run it on the laptop in monitor mode; it exits 0
   only on a captured AUTH to our BSSID and prints the client's SA).
7. The M1/M2 decision and Phase 6 W1/W2 stay as written; W1 must search the pool with the same
   group-reverse encoding the driver's admission readback prints (`02000009` / `68693501`), and
   must run after the AP is up.

---

## ROUND-89 BENCH RESULT (first live use of the air-validity precondition)

The AP's beacon is a **start-path BURST** (~9 s, 89 frames) and then stops (`state7=4` bounds
the wheel; F2 `+0x8C4 = 0x9000` and F2b's arm bit do not sustain it). A station RACING that
burst (`iw scan freq 2437` in a loop, then `iw connect`) found the BSS and transmitted the AUTH
three times - and the box received none of it. But the box also never heard that station's
SCAN PROBES, while it did deliver another device's probe in the same window: the client-side
TX is unverified, so the test is **CONFOUNDED, not an M2 result**. Use
[tools/auth-inject.py](tools/auth-inject.py) for the beacon-independent stimulus only after a
real client's probes are seen by the box, or use a known-good client (a phone) and require the
box to log its probe request (`addr2=<client>`) before the auth.
