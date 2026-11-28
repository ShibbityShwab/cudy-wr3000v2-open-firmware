# wifi-macrx-admit - WHAT admits the client's UNICAST auth at the MAC (the case-C wall)

**Lane:** `wifi-macrx-admit`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - **2026-11-29 19:30**, the PD5C gate fire).
**HOST-ONLY**: static decode of the pinned local firmware only. No device was
contacted, no register was written, nothing was flashed; the only build is one
local 2-byte image for the optional firmware fallback. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Write scope: this directory +
`/home/shibbityshwab/macrxadmit/`. No vendor binary bytes are tracked: the lane
carries addresses, mnemonics, ids and derived values only.

## The one paragraph (THE ANSWER)

The unicast auth dies at the **hard MAC's per-chain address entry**, not in the
firmware RX parser and not in the 12-byte "admission record". The per-band MAC
register block keeps, per chain/user slot, **two** 6-byte addresses: **pair A**
at `+0xEC/+0xF0` (encoder CA `0xBD038`, which the *create* and *join* paths also
call) and **pair B** at `+0xF4/+0xF8` (encoder CA `0xBC830`, whose *only*
reachable callers are the `g0 id1 key 0x0000` set_mac worker's chain-A branch and
the two runtime set-MAC paths). The bench's own readout already shows the entry
**half-programmed**: `smac band0 idx0=0x00000200/0x00000000` - pair A holds the
AP MAC, pair B is `0` - and the decode explains both why pair B has a single
writer family and why our flow never reaches it at the right `(band, idx)`:
the set_mac worker's mode byte splits it into a **record branch** (mode 2, our
D1 line) that builds the 12-byte table and **returns at CA `0x84168`**, and a
**chain-A branch** (mode != 2) that alone writes pair B - and when that branch
does run, its `helper = u32[mctx+0x4AC]` selects `band = u8[helper+1]` and
`idx = u8[helper+2]`, which on the bench landed away from the driver's fixed
`idx0` read (the "chain-A went to band 1" and "VAP-list entry 4" datums). With
pair B absent at the AP's slot the hard MAC has no address to match the client's
auth RA/BSSID against: no ACK (the client retries 3x -> "authentication
timed out"), no `+0xCC0` producer count, no `g1 id13`. Broadcast probes need no
per-address match, so they flood through and are delivered - exactly the bench
asymmetry. The "12-byte admission record" at PKTRAM phys `0x4023F260` is a
**firmware** MAC hash DB (add CA `0xF4744`, lookup/remove CA `0xB2B1A`, 128
slots); the RX path never reads it, which is why building it (D1/PD14/H1) never
opened the unicast path, and the PD5C class stamp sits downstream of the same
wall. **Fix (in order):** (1) **host write pair B** at the slot that already
holds pair A (2 u32, located by the P4 scan), the minimal bench-precedented
write; (2) **vendor parity** - `vap_add_body6=0` + one `set_mac` (mode byte 0)
programs both pairs itself (the stock's state); (3) firmware fallback - the
**2-byte** patch CA `0x84168` `f5 e7` -> `ff e7` (`b #0x8416A`) so the record
branch continues into the chain-A branch (PD16's window 3 alone).

## Answers in one line per question

| question | answer | grade |
| --- | --- | --- |
| 1. what makes the MAC accept the unicast auth? | a non-zero **pair B** (`+0xF4/+0xF8`) in the per-chain address entry of the target band's MAC block; the hard MAC matches the frame's RA/BSSID against it (and pair A `+0xEC/+0xF0` holds the TX/link-partner copy the create path writes) | [V] decode + [I] hw step |
| 2. what does the stock set that we do not? | the stock's set_mac runs the **chain-A branch** (mode byte 0) and so writes **both** pairs for every AP VAP (CA `0x8416E` + `0x8417C`); our D1 flow takes the record branch and returns at `0x84168` | [V] |
| 3. the fix | host write of pair B (preferred, no flash), or `body6=0` + one set_mac (vendor parity), or the 2-byte fall-through CA `0x84168` (`ff e7`) as the firmware form | [V]/[I] |

## The four facts that carry the answer

1. **Two address pairs per chain entry, two different writers.** `0xBD038`
   stores `+0xEC = rev16(mac[0..1])`, `+0xF0 = rev16(mac[2..3])<<16|mac[4]<<8|mac[5]`
   (`0x00000200` / `0x68693501` for `02:00:68:69:35:01`); `0xBC830` stores the
   same two words at `+0xF4` / `+0xF8`. Base = `u32[ctx+0x2A0]`, slot =
   `+idx*0x80`, `idx = u8[helper+2]`, `helper = u32[mctx+0x4AC]`.
2. **Pair B has no create-path writer; only the set_mac chain branch (and two
   runtime MAC-set paths) reach it.** Call census: `0xBD038` <- 6 sites (`0x44988`, `0x4516A`
   create-path, `0x5E1C6`, `0x5E244`, `0x6483C`, `0x8416E` set_mac);
   `0xBC830` <- 5 sites (`0x5E2CA`, `0x62F5A` runtime MAC set, `0x8417C` +
   `0x84192` set_mac, `0x93A6E` release). **No `0xBC830` call exists in the
   create worker** -> pair B cannot come from the create path.
3. **The set_mac worker's branch structure is the exact hole.** `0x840E4
   bne 0x8416A` sends mode != 2 to the chain-A branch; mode == 2 (our D1 poke)
   builds the 22-byte record, calls `0xF4744`, then `0x84168 b 0x84156`
   **returns** - the chain-A branch (`0x8416A` .. `0x84196`: `0xBD038`, and for
   type 2 `0xBC830`) is skipped.
4. **The 12-byte "admission record" is not the RX filter.** The table
   (`CA 0x01067260` = phys `0x4023F260`, 12-byte entries, `+0` next pointer,
   `+4..5` role/marker/u12, `+6..11` MAC) has exactly two literal loads: the
   add `0xF4744` and a **hash lookup/remove** `0xB2B1A` (`ldrh [e+6]` vs the key
   head, `ldr [e+8]` vs the byte-reversed key tail, bucket list via `[e]`).
   No RX-chain site (`0xB9780`-`0xBA4A4`, `0xBBC9C`, `0x102744`) touches it.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the full analysis: the RX chain, the two address pairs, the set_mac branch hole, the vendor diff, the demoted candidates (the 12-byte record, the per-user table), the host-phys mapping caveat, the fix options, the limits |
| [TABLES.md](TABLES.md) | T1 pins, T2 the address entry, T3 the set_mac worker, T4 the call census, T5 the 12-byte hash DB, T6 the SMAC per-user table, T7 host-phys derivations + the mapping caveat, T8 the bench evidence map |
| [PROBES.md](PROBES.md) | **the probe pack** P1-P9 (read-only, one boot) + the P10 write step + the decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: the pair-B host write (default), the `body6=0` parity control, the 2-byte firmware fallback, PASS/FAIL, rollback, abort rules |
| [PD18-PAIRB.recipe.json](PD18-PAIRB.recipe.json) | the optional firmware form: PD4 + **one 2-byte window** CA `0x84168` `f5 e7` -> `ff e7` (`b #0x8416A`) = PD16 window 3 alone; built + verified locally (928,920 B, sha256 `80561b6f...`), not fired |
| [tools/kat_macrx_admit.py](tools/kat_macrx_admit.py) | the device-free KAT (`--selftest` **88/88 PASS**, `--decode` = the evidence dump) |
| [evidence/](evidence/) | `selftest.txt` (88/88), `decode.txt` (the decode dump) |

## Regenerate (host-only; `.provision-venv/bin/python`, capstone 5.0.7)

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-macrx-admit
$PY $L/tools/kat_macrx_admit.py --selftest    # 88/88 PASS
$PY $L/tools/kat_macrx_admit.py --decode      # = evidence/decode.txt
```

The KAT opens the pinned image in place, asserts every claim and prints
addresses/mnemonics/values only.

## Provenance / policy

* Pinned artifact: `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`
  928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`
  (**CA = file offset + 0x40000**).
* Base decodes cited, not re-derived: `../wifi-beacon-chain` (the chain-A
  encoders + the set_mac worker), `../wifi-vendor-order` (the stock's single
  set_mac with mode byte 0, the per-link byte), `../wifi-vapmac-fire` and
  `../wifi-5g-smac-keys` (the chain-A host phys), `../wifi-mgmt-carrier` (the
  12-byte table), `../rxdisp2` (the RX builder gates), `../wifi-5g-tbtt` (the
  SMAC per-link block), `../wifi-fw-admit` (the record add path).
* Bench facts are the Lead's, cited from `mem-entries.md` (2026-11-29 07:20 /
  12:05 / 15:40 / 17:00 / 19:30) and
  `build/evidence-bench-gates/2026-11-29-pd5c-gate-fire.txt`; they are not
  re-fired here.
* Safety: read-only loads in the pack; the only write is the documented pair-B
  u32 store (and the Lead-owned alternatives). Never write CA `0x400392F0`;
  never read the RC misc window `0x10160000..0x1016FFFF`.

> **NAME COLLISION WARNING (2026-11-28 audit):** TWO different images were built as
> "PD18". This lane's PD18 is **PD18-PAIRB (the 2-byte chain-A)** - deploy it as `FIRMWARE.PD18-PAIRB.bin`, never as a
> bare `FIRMWARE.PD18.bin` (the other PD18 is the sibling lane's `PD18-STAGE (the armed G2 cave)`).
