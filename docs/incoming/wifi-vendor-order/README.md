# wifi-vendor-order - WHY the vendor stock has BOTH the admission identity and the beacon: it never writes the per-link byte, and its 2.4 AP index is 0

**Lane:** `wifi-vendor-order`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - the **2026-11-29 18:00 definitive-final-state**
entry). **HOST-ONLY**: static decode of the pinned vendor firmware, the vendor
host module and the stock rootfs; no device was contacted, no register was
written, nothing was built or flashed. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Write scope: this directory +
`/home/shibbityshwab/vendororder/`. No vendor binary bytes are tracked: the
lane carries addresses, mnemonics, ids and derived counts only.

## The one paragraph

The stock AP's coexistence of "the unicast admission row" and "the beacon on
air" is **not an ordering trick**: the vendor host never writes the per-link
byte `u8[per-link+1]` at all, and the vendor create carries the mode byte at
**0**, so the stock's single key-`0x0000` set_mac per VAP does not enter the
admission-record branch (and even if it did, the record's role would be the
same boot byte 0). That byte is the firmware boot bank record's
VAP/user index pair (`u8[per-link+0]`, `u8[per-link+1]` at CA `0x174BF0`,
zero-filled by the firmware boot CA `0xD1B68`, published into band+`0x1A00` by
CA `0x48A6C`, bound into the module context by the create worker CA `0x44BBC`);
for the 2.4-GHz band of a fresh boot it is **0**, which is simultaneously the
beacon build's per-VAP table index (CA `0xA3B8C` -> `0x00416480 +
0x118*byte`, stamp `+0x116`), the data path's per-VAP/per-user base
(CA `0x74600`-`0x74612`, `0xFC0*[+0] + 0x7E0*[+1]`) and the source of the
admission record's bits 1-2. Our flow's circularity is **manufactured by two
bench-only deltas that have no vendor counterpart**: the forced record branch
(`vap_add_body6=2` + a mode-byte poke + a second key-`0x0000` post) and the raw
firmware-RAM write `u8[0x4082CBF1] = 1` (the H14 host "role" write). With the
byte at its vendor value **0**, the record (role bits `0x0009`) and the beacon
coexist - the H1 fire proved it live [V\*] - and the only remaining failure in
that boot was **our own rx_parse channel check** (ledger 17:00: an arrived
auth frame refused `bad-channel`), not a MAC admission drop. The vendor's
"both" is therefore the bench's `body6=0`/role-0 configuration: identity +
SMAC chain-A + (if a record is wanted) role-0 row + per-VAP index 0 + beacon.
The record role our fires chased (1) is not a vendor fact and is the exact
write that suppresses the 2.4 beacon.

## Answers in one line per question

| question | answer |
| --- | --- |
| 1. what does the vendor do about `u8[per-link+1]`? | **nothing** - no host message/body field maps to it, no firmware code writes it (two writer censuses: 0 hits), the stock's create body mode byte is 0 so the set_mac never even reads it for a record |
| 2. which option? | **(b)**, with value **0**: the vendor's record/index is 0, not 1. Not (a) an ordering race (the byte is boot state, and the vendor never changes it), not (c) firmware-internal |
| 3. host-side fire? | **yes** - drop the role write; use the doublemac/H2 line with `role_temp_write=0 set_mac_twice=1` + the fixed `rx_parse` (or the legacy `mgmt_rx=1`): record `0x0009` + beacon + the auth. [FIRE-RECIPE.md](FIRE-RECIPE.md) |

## Key facts (full pins in [TABLES.md](TABLES.md))

| fact | value | grade |
| --- | --- | --- |
| the beacon build reads | CA `0xA3B8C ldrb r2,[r2,#1]`; `cmp #1`; table CA `0x00416480 + 0x118*byte`; stamp `+0x116` | [V] |
| the admission record's role | CA `0x8415C ldrb r3,[r0,#1]` with `r0 = u32[mctx+0x4B0]` = the same per-link byte, into record `[9]` -> row bits 1-2 | [V] |
| the per-link object | bank0 CA `0x174BF0` / bank1 CA `0x175A18` = bank record +`0x10` (getter CA `0xB1EE4`), host phys `0x4082CBF0` / `0x4082DA18` | [V] |
| its boot state | bank records zero-filled by CA `0xD1B68` (0x1C68 B); published at band+`0x1A00` by CA `0x48A6C`; `band+0xD70 = min(u8[perlink+1],2)` by CA `0x48A70`-`0x48A7E` | [V] |
| who writes it in firmware | **nobody found**: 278 per-link-load sites and 41 CA `0xB1EE4` call sites -> 0 straight-line byte stores to `+0/+1`; the only literal-seeded per-link stores are the release path's `+0x1C2`/`+0x6D0` | [V/I] |
| the vendor create mode byte | the hipriv VAP-add WAL body's byte 6 (the field the firmware's create continuation writes to `u8[mctx+0x3E9]` in the g0 format) is explicitly stored **0** (`0x147998`, from `[sp+0x10]=0`); the driver has no writer of the cfg mode byte in the add path | [V]/[I] |
| the vendor set_mac | emitted once per VAP from `hmac_config_add_vap_sync_all` **immediately after** the create, 8-byte body, key `0x0000` | [V] |
| the vendor VAP add carrier | `wal_cfg80211_add_virtual_intf` is a stub (`-EOPNOTSUPP`); the stock VAPs come from the userspace hipriv "vap add" -> WAL cfg cmd `0x0064`, len 24, type 2 | [V] |
| the stock AP configuration | `/etc/config/wireless`: four AP VAPs (`vap0`,`vap3` 2.4 / `vap8`,`vap11` 5G); one hostapd (`-s -g /var/run/hostapd/global`); rc.d order `S09 hsan_prepare -> S15 hsan_start -> S16 hsan_appm -> S18 hyfibrd -> S18 softapd -> S19 wpad -> S20 network` | [V] |

## Status

* **Host-only; nothing fired, nothing built.** The lane's KAT re-derives all of
  the above: [tools/kat_vendor_order.py](tools/kat_vendor_order.py)
  **54/54 PASS** ([evidence/kat.txt](evidence/kat.txt)); the decode dump is
  [evidence/site-decode.txt](evidence/site-decode.txt).
* The recommended fire is the **role-0** line the bench already reached once
  (H1, ledger 2026-11-29 15:40) - now with the fixed frame parser (the
  `wifi-rx-payload2` delta) or the legacy `mgmt_rx=1` delivery.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | **the analysis**: the stock bring-up order (userspace -> host messages -> firmware workers), our order and the delta, the per-link byte decode + writer census, the record branch / mode byte, the decision, the circularity audit, limits |
| [TABLES.md](TABLES.md) | T1 the stock order, T2 our order vs vendor, T3 the per-link map, T4 the writer census, T5 the vendor module pins, T6 the fire matrix, T7 artifact pins |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the one-boot role-0 fire (the vendor-parity test), the readbacks, the PASS/FAIL matrix, rollback, abort rules |
| [tools/kat_vendor_order.py](tools/kat_vendor_order.py) | the device-free KAT (`--decode` for the derived dump) |
| [evidence/](evidence/) | `kat.txt`, `site-decode.txt`, `artifact-pins.txt` |

## Regenerate (host-only; `.provision-venv/bin/python`, capstone 5.0.7)

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-vendor-order
$PY $L/tools/kat_vendor_order.py            # 54/54 PASS
$PY $L/tools/kat_vendor_order.py --decode   # = evidence/site-decode.txt
```

The KAT reads the pinned firmware in place
(`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`) and
the local objdump text of the vendor module
(`/home/shibbityshwab/vendorcmds/out/wifi.dr.dis`); if the objdump text is
absent the G-checks SKIP (they never fail for a missing local artifact).

## Provenance / policy

* Base decodes cited (not re-derived): `../wifi-fw-record-apply` (the
  `0xF4744` write set + the per-link consumers), `../wifi-beacon-chain` (the
  set_mac worker + the mode-byte census), `../wifi-vendor-cmds` /
  `../wifi-rx-init-msg` (the vendor message emitters + the "add_virtual_intf
  stub"), `../wifi-mgmt-carrier` (the fire line), `../wifi-h2-role` /
  `../wifi-double-setmac` (the role windows). The newest dated
  `mem-entries.md` entry wins; the fire is the Lead's.
* The vendor artifacts are read in place and never copied; only derived
  addresses/ids/mnemonics enter tracked text.
