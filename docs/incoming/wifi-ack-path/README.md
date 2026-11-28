# wifi-ack-path - WHY THE BOX DOES NOT ACK THE CLIENT'S UNICAST AUTH, AND THE EXACT FIX

**Lane:** `wifi-ack-path` (host-only, bounded). **Written:** 2026-11-28 (repo-ledger clock).
**HOST-ONLY:** no router contact, no network, no build, no flash. Writes only this directory and
`/home/shibbityshwab/ackpath/`. No vendor binary or vendor byte is committed: only CAs,
mnemonics, host-phys addresses, message ids and derived values.

Companion files: [REPORT.md](REPORT.md) (full decode + ranked causes), [TABLES.md](TABLES.md),
[PROBES.md](PROBES.md) (the one-boot read/write pack), [FIRE-RECIPE.md](FIRE-RECIPE.md)
(the fire + PASS/FAIL + stop rules), [PROBE-PACK.json](PROBE-PACK.json),
[tools/kat_ack_path.py](tools/kat_ack_path.py) (**89/89 PASS**), [evidence/](evidence/).

Pinned inputs (read in place; never copied into the repo):

| artifact | value |
| --- | --- |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, 3,564,728 B, sha256 `de78ec07…cfd9521`, ET_REL ARM, **Ghidra address = symbol + 0x10000** |
| disassembler | Ghidra 12.2 headless (module dump, 4,566 functions) + `rizin -m 0x40000` asm.bits=16 (firmware) + capstone 5.0.7 (KAT/evidence) |
| prior lanes | `../wifi-macrx-admit`, `../wifi-class-route`, `../wifi-vendor-assoc`, `../wifi-vendor-order`, `../wifi-vendor-cmds`, `../wifi-mac-enable-mask`, `../wifi-beacon-chain`, `../wifi-fw-record-apply` |

Grades: **[V]** re-derived here from the pinned artifacts (asserted by the KAT); **[V\*]** a
committed bench/lane datum; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (decisive)

**The ACK is the hard MAC's automatic unicast response, and it is the *same* per-address
admission decision that produces the RX descriptor. The box does not ACK the auth because the
hard MAC's per-chain receive-address entry for the AP VAP was never programmed: our create
sends `body[6] = 2`, so the firmware's `set_mac` worker takes the *database-record* branch and
**returns before the chain-address encoders that write the two 6-byte address pairs**. The
record and its flags (`VALID|bit3|role`) are a firmware hash DB with no RX-path reader; the
`bit3` write (`row+4 = 0x0009`) is **not** the ACK gate — the firmware itself writes `bit3=1`
(so a writer-produced row is already `0x0009`/`0x000B`).**

The train of evidence, in one line each:

1. **No firmware ACK step exists.** The RX-complete ISR chain (band wrapper CA `0xB54C8` →
   producer CA `0xB53A4`) only counts (`per-link+0xCC0++`), dequeues, forwards to the host, and
   W1Cs its own event bit (`SMAC+0xE4`). It has no TX/ACK action and calls none of the address
   encoders [V]. The ACK therefore happens in the hard MAC, at PPDU end, before the descriptor —
   which is exactly why a rejected frame moves **no counter** [V\* bench].
2. **The admission surface is the SMAC per-chain address entry.** Pair A `+0xEC/+0xF0`
   (encoder CA `0xBD038`) and pair B `+0xF4/+0xF8` (encoder CA `0xBC830`) live in the per-band
   SMAC block (`base = u32[band_obj+0x2A0]`, internal `0x40042000`/`0x40062000`, slot
   `idx = u8[helper+2]`, `band = u8[helper+1]`, `helper = u32[vap+0x4AC]`) [V]. Pair B is the
   "peer programmed" register: the release path CA `0x93A6E` clears it and clears
   `u8[user+0x52E]` [V].
3. **Our flow never writes pair B.** The `g0 id1 key 0x0000` set_mac worker CA `0x840B4`
   branches on `u8[vap+0x3E9]` (the VAP create `body[6]`): `== 2` builds the 22-byte DB record
   and calls CA `0xF4744`, then returns at CA `0x84168`; `!= 2` runs the chain branch —
   CA `0xBD038` (pair A) and, for AP type (`u8[vap+4]==2`), CA `0xBC830` (pair B) [V]. The
   vendor stock sends create `body[6]=0` + one set_mac, i.e. it always runs the chain branch
   [V: on the pinned 2.5.24 module the userspace VAP-add path `wal_hipriv_add_vap`
   (CA `0x147b7c`) zero-fills the 0x250-B WAL body and never stores its byte +6, so the
   g0 key-0x0064 body byte 6 — the firmware's `u8[vap+0x3E9]` — is 0; the same body is passed
   unchanged through `hmac_config_add_vap` → `hmac_config_add_vap_sync_all` (relocation-verified),
   and the firmware create worker stores `body[6]` into `u8[vap+0x3E9]`]; our D1 line sends
   `body[6]=2`
   ("make the record") and so never does [V].
4. **The record flags are not the gate.** Apply CA `0xF4744`: `+4` bit0 VALID, bits1–2 band
   (from `record[9] = u8[band_obj+1]`), **bit3 = `record[8]`** (the record-kind marker; `1` =
   VAP/self address, `0` = peer/user address that also fills the 0x50-byte role record at
   CA `0x01064260`), bits4–15 = `u16[vap+0x522] & 0xFFF` (the role) [V]. The set_mac worker sets
   `record[8] = 1` and `record[6..7] = u16[vap+0x522]`, so a set_mac row is `0x0009` (band 0) —
   a `0x0001` row can only come from the *peer/user* path (CA `0x989F4`, `record[8]=0`), not
   from the writer. A host write of `0x0009` is at most a diagnostic; on the fires where the row
   already read `0x0009` (and once with both pairs written) the auth still did not complete
   [V\*].
5. **There is no "auto-ACK enable" register or message to send.** The firmware implements
   305 H2D config keys (table A CA `0x10C23C`, 217; table B CA `0x103BF8`, 88 — every key →
   worker dumped in [evidence/h2d-key-tables.txt](evidence/h2d-key-tables.txt)) [V]. The only
   ack-named sender in the whole vendor module is `hmac_config_ack_policy` → key **`0x032C`**,
   a 3-bit **TX-side** ack-policy written to `module+0xDA`/`dev+0xD2` [V]; it is not part of the
   AP bring-up and cannot gate the received-frame ACK. The vendor's `hal_*`/`hdpp_*` layer
   programs rings/PCIe/PSD, not the MAC receive address; the MAC address/ACK state is reached
   only through the H2D config events, of which `0x0000` (set_mac chain branch) is the only
   per-VAP address writer [V].

**The exact fix (ranked):**

* **FIX A (primary, message-level, vendor parity):** send the VAP create with **`body[6] = 0`**
  and exactly **one** `g0 id1 key 0x0000` set_mac (8 B = MAC[6] + 2 pad) **after** the create
  is consumed — **no mode poke, no second set_mac, no role write**. The same firmware then
  writes both address pairs for the AP VAP via CA `0xBD038`/`0xBC830`, which is the only
  programming the hard MAC's receive admission needs. This is what the vendor's own AP bring-up
  does. Drop the record from the stack (the vendor never builds it).
* **FIX B (no module rebuild, host write):** on the current complete-stack boot, locate the AP's
  chain slot and write pair B — `u32 [chain_base + 0x80*k + 0xF4] = 0x00000200`,
  `[+0xF8] = 0x68693501` (band0 base host phys `0x403FA000`; band1 `0x4041A000`; `k` from
  `helper[2]`, band from `helper[1]`), verify readback, then run the auth stimulus.
* **FIX C (firmware fallback, demoted):** the 2-byte fall-through at CA `0x84168`
  (`f5 e7` → `ff e7`, built as PD18-PAIRB): the mode-2 record branch then also runs the chain
  branch. It was fired once with the D1 line and the auth did not complete, but that boot has no
  confirmed client transmission — the one confirmed-TX negative (the PD5C gate fire) had pair B
  unproven, so this is not a clean falsifier. Use only after FIX A/B.
* **FIX D (diagnostic only):** if the record row's `+4` reads `0x0001` (not `0x0009`), write
  `u16 0x4023F260 + 12*slot + 4 = 0x0009` (band0; `0x000B` for band1) and re-test. This only
  matters if the PKTRAM table is the hardware filter; the decode says it is a firmware DB, so
  expect a no-op.

**PASS** = the client's auth is ACKed (host client completes authentication) **and** the
producer counter `u32[per-link+0xCC0]` moves across the auth **and** `g1 id13`/`rx_parse`
delivers subtype `0x0b` **and** hostapd reports `authenticated`. **FAIL** = no counter movement
→ stop, record P4/P5/P7, do not stack more writes.

---

## 1. Why the ACK and the RX counter move together (the decisive argument)

A separate firmware/driver "ACK step" would be *downstream of the RX descriptor*: the frame
would still be received, counted and forwarded (only the ACK would be missing). The bench shows
the opposite — **no counter movement at all** [V\*]. Therefore the frame is rejected at the
hard MAC's receive admission, i.e. **before** any firmware or host code sees it, and the ACK
(which the same MAC must issue within SIFS) is rejected by the same “is this frame addressed to
me” decision. Restoring the address match restores **both** the ACK and the descriptor; no
host message can restore the ACK alone. The broadcast probes are unaffected because they are
not subject to the per-address match — exactly the bench asymmetry [V\*].

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode: RX→ACK chain, the two address pairs, the set_mac branch, the record flags, the vendor driver, the ranked causes, the limits |
| [TABLES.md](TABLES.md) | T1 RX/ACK chain, T2 the two encoders, T3 the set_mac branch, T4 the record bit layout, T5 vendor symbols, T6 the 305-key census, T7 host-phys map |
| [PROBES.md](PROBES.md) | the one-boot read/write pack P0–P12 + decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: FIX A/B/C/D, PASS/FAIL watchers, rollback, stop rules |
| [PROBE-PACK.json](PROBE-PACK.json) | the pack as data |
| [tools/kat_ack_path.py](tools/kat_ack_path.py) | re-derivation KAT, **89/89 PASS** (`--selftest`) |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `vendor-wal-body.txt` (mnemonics only), `h2d-key-tables.txt` |

## Regenerate (host-only; `.provision-venv/bin/python`, capstone 5.0.7 + pyelftools)

```
cd <repo-root>
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-ack-path
$PY $L/tools/kat_ack_path.py --selftest    # 89 PASS / 0 FAIL
$PY $L/tools/kat_ack_path.py --decode      # same checks, verbose
```

## Provenance / policy

* The firmware and the module are opened **in place**; nothing is copied into the repo.
* No vendor binary, no instruction word, no calibration data is committed. `evidence/decode.txt`
  is mnemonics/operands only; `evidence/h2d-key-tables.txt` is derived key→worker ids.
* Safety: the probe pack is read-only except the documented pair-B/`bit3` writes; the fire
  recipe follows the bench rules (no blind flash, golden page check, recovery door armed by the
  Lead). Never write CA `0x400392F0`; never read the RC misc window `0x10160000..0x1016FFFF`.
