# REPORT - the vendor's stock AP bring-up order vs ours: what sets the per-link role/index byte, and why the vendor has both the admission row and the beacon

**Lane:** `wifi-vendor-order`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - the **2026-11-29 18:00** entry). **HOST-ONLY**:
static decode of the pinned vendor firmware, the vendor host module
(`hi5622v100_wifi.ko`) and the stock OpenWrt rootfs; no device contact, no
builds, no flashes. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md). All claims carry grades:
**[V]** re-derived here by [tools/kat_vendor_order.py](tools/kat_vendor_order.py)
(54/54 PASS, [evidence/kat.txt](evidence/kat.txt)); **[V\*]** a committed
bench/ledger datum; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The vendor stock's AP state - the unicast-admission identity present **and** the
beacon on air - is not produced by a clever boot ordering of the per-link
"role" byte. The stock **never writes that byte**: it belongs to the firmware's
static boot bank record (bank0 CA `0x174BF0`, bank1 CA `0x175A18` = bank base +
`0x10`; the two bytes `+0/+1` are the per-VAP/per-user index pair read by the
beacon build, the data path and the VAP teardown), the boot zero-fills it (CA
`0xD1B68`), nobody in the image stores `+0/+1` afterwards (two independent
writer censuses: 0 hits), and the vendor host has no message or body field that
reaches it. In a fresh stock boot the 2.4-GHz bank byte is therefore **0**, the
beacon build indexes the per-VAP table entry **0** (the one the emission path
uses) and the data path uses base index 0. The stock's create body carries the
firmware mode byte `u8[mctx+0x3E9]` at **0** (the hipriv VAP-add WAL body's
byte 6 is explicitly stored 0, and the driver has no writer of the cfg mode byte
in the add path), so the stock's one key-`0x0000` set_mac per VAP lands in the
**SMAC chain-A branch only** - it writes the VAP identity the beacon copies and
the chain-A MAC words; it *never* builds the 12-byte admission row from the
per-link byte. Our bench's circularity is the product of two host deltas with no
vendor counterpart: (1) the forced record branch (`vap_add_body6=2` + a mode
poke + a second set_mac), which makes the worker read `u8[per-link+1]` into the
record's role bits, and (2) the H14 raw firmware-RAM write
`u8[0x4082CBF1] = 1`, which sets the same byte the beacon build indexes to 1,
so the 2.4 beacon stamps per-VAP table entry 1 instead of entry 0. With the byte
at the vendor value 0 the row (role bits `0x0009`) and the beacon coexist - the
H1 fire proved it live [V\*] and the same boot delivered an auth frame that our
own parser refused (`bad-channel`, ledger 17:00) [V\*]. **The answer to the
mission's question is (b) with value 0, not 1:** the vendor's record/index is 0;
the "role 1" requirement is a bench artifact, and the role-1 write is exactly
the beacon suppressor.

---

## 1. The stock's AP bring-up order (userspace -> host messages -> firmware)

### 1.1 Userspace (the stock rootfs) [V]

`/etc/config/wireless` defines the APs as **four** AP VAPs - `vap0` and `vap3`
on `radio0` (2.4) and `vap8`, `vap11` on `radio1` (5G) - plus disabled STA
VAPs (`vap1`, `vap9`, ...). The rc.d order is
`S09hsan_prepare -> S10boot/system -> S15hsan_start -> S16hsan_appm ->
S18hyfibrd -> S18softapd -> S19wpad -> S20network`. `wpad` is one hostapd
(`hostapd -s -g /var/run/hostapd/global`, procd-respawned) and is only a
consumer of the cfg80211 AP-start path; the **VAP netdevs are not created by
cfg80211** - the vendor module's `wal_cfg80211_add_virtual_intf` is a stub
(`CA 0x103878`, `mvn r0, #10` = `-EOPNOTSUPP`) [V]. The VAPs come from the
vendor userspace's hipriv command parser (`wal_hipriv_add_vap`, CA
`0x147554`), which builds a WAL cfg message **cmd `0x0064`, length 24** and
sends it with `wal_send_cfg_event` [V]; on failure it sends WAL cmd `0x0066`
(VAP delete). The body's byte 0 is **2** (AP) and its byte 6 - the field the
firmware create continuation writes to `u8[mctx+0x3E9]` in the g0 create
format - is explicitly stored **0** (`msg[0xa]` = `[sp+0x10] = 0` at
`0x147998`; the `0x64` create body layout is described in
[TABLES](TABLES.md) T5) [V for the store; I for the layout mapping].

### 1.2 The host messages (the vendor driver) [V]

The module's AP sequence is the one the `wifi-vendor-cmds` lane enumerated,
re-verified here on the module text:

| # | message | emitter / call site | firmware worker |
| ---: | --- | --- | --- |
| 1 | create `g0 id1 key 0x0064` (dyn mac_vap body) | `hmac_config_add_vap_sync_all` CA `0x15be44`, send CA `0x15becc` | create CA `0x449E4` |
| 2 | **`g0 id1 key 0x0000` set_mac_addr** (8 B = MAC + 2 pad) | the *same function*, immediately after: `hmac_config_add_vap_mac_addr` CA `0x15b710` (call `0x15bf30`) -> `hmac_config_set_mac_addr` CA `0x735ac` (key 0 at `0x735e0`, send `0x735e4`); body source = `get_random_bytes(6)` or a configured MAC (`0x15b788`/`0x15b7f4`) | set_mac CA `0x840B4` |
| 3 | (no H2D) `hmac_vap_sync_add` | CA `0x15bf38` | - |
| 4 | `g0 id1 key 0x0069` set_mode | `hmac_set_mode_event` | CA `0x839B4` |
| 5 | `g0 id1 key 0x0073` vap_state_syn | `hmac_config_vap_state_syn` <- `hmac_fsm_change_state` | CA `0x84920` |
| 6 | **hostapd start_ap**: WAL `0x0124` channel | `wal_cfg80211_start_ap` CA `0x10342c` | CA `0x841B8` |
| 7 | WAL `0x0005` SSID | `wal_send_set_ssid_event` | CA `0x82878` |
| 8 | WAL `0x006D` auth | `wal_cfg80211_set_auth_mode` | WAL only |
| 9 | WAL `0x0127` AP config (beacon interval + template) | `wal_cfg80211_start_ap_write_msg` | CA `0x84DA4` |
| 10 | WAL `0x0065` **VAP start** (once) | `wal_start_vap` CA `0x114e10` | CA `0x46394` (per-link beacon state + template build) |
| 11 | `g0 id1 key 0x07E8` chan_tx_cali (per channel) | `hmac_chan_tx_cali_sync` | CA `0x429B0` |
| 12 | steady-state keys | - | - |

Three consequences the bench should internalise:

1. **The set_mac is posted immediately after the create**, before any link-up
   message, before `0x0069`/`0x0073`, and long before the beacon-template build
   at `0x0127`/`0x0065` [V]. There is no vendor "restore the role after the
   record, before the beacon" window - because the vendor never writes the
   byte.
2. **The stock sends key `0x0000` once per VAP** (the 104-s capture's n=2 is
   two VAP adds, not two posts for one VAP) [V\* T3 of `wifi-vendor-cmds`].
   Our `set_mac_twice` is a bench construct.
3. The stock's beacons need the interval to arrive through the AP cfg
   (`0x0127`, VAP+`0x10`) and the TX calibration `0x07E8`; our `0x0006`
   bcn_interval message is an extra key the stock does not send.

### 1.3 The firmware worker order [V]

1. create CA `0x449E4`: resolves the module/VAP context, zeroes the 0x6B0
   context, for type 2 (AP) takes the band object (CA `0xA4FC8`), reads the
   **published per-link** at band+`0x1A00` (`0x44B76/0x44B7A`), stores it into
   `mctx+0x4B0` (`0x44BBC`), copies the band's default MAC bytes
   (`band+0x1E..0x23` = the `06 05 04 03 02 01` pattern seen live) into the VAP
   identity, and finally writes `u8[mctx+0x3E9] = body[6]` (`0x44C68/0x44C6C`).
2. set_mac CA `0x840B4`: always copies the 6-byte body into the VAP identity
   `[mctx+0x190]` (the beacon BSSID source at CA `0xA3A9C`); then
   `u8[mctx+0x3E9]==2 ?` record branch (builds the 22-byte record; role =
   `u8[per-link+1]` at `0x8415C`; apply CA `0xF4744`) `:` SMAC chain-A branch
   (`0xBD038`/`0xBC830`, writes the per-chain MAC words `+0xEC/+0xF0`).
3. `0x0127` stages the interval/template fields on the VAP; `0x0065` creates
   the per-link beacon state (buffer + descriptor + the per-link `+0x6C6`
   latch) and builds the template; the sub-3 event handler CA `0x4C082` then
   builds each beacon at CA `0xA3A00`. The per-VAP stamp is the only place the
   per-link byte enters the beacon path: CA `0xA3B8C` reads
   `u8[per-link+1]`, checks `<=1`, and stamps
   `0x00416480 + 0x118*byte + 0x116` with `u16[bandstate+0x34] >> 10`.

---

## 2. Our order and the exact deltas

| # | ours | vendor | delta |
| ---: | --- | --- | --- |
| 1 | host boot prelude (W1/W2 heads) + W-PD12C slot zero + C2 ctx_create (`ctx_create_band=1`) | driver init + the stock prelude | the seed values differ (`ctx_create_band` was needed because the C2 is a key-`0x0064` frame sent for a *different* purpose and it pre-populated the 2.4 VAP list) |
| 2 | plan `vap_add(0x0064)` (20 B, type 2) | `create(0x0064)` (dyn mac_vap) | payload/type differ; the vendor adds the VAP from userspace over the WAL carrier, ours via the g0 carrier |
| 3 | `set_mac` (once via `vap_set_mac=1`) | `set_mac` **immediately after the create** | ours runs later in the plan; harmless for the byte but part of the ordering difference |
| 4 | **D1: `vap_add_body6=2` + mode poke + second `set_mac`** | **mode byte 0, one post, chain-A only** | **bench-only; forces the record branch** |
| 5 | **H14/H2: host write `u8[0x4082CBF1] = 1`** (or H2's temp 1 + restore) | **never writes it** | **bench-only; the beacon suppressor** |
| 6 | extra `0x0006` bcn_interval, `0x0242` band_start, `0x01F7` dfs_mode | `0x0127` carries the interval; the stock has no `0x0242`/`0x01F7` | ours needed these to arm/emit on the bench image |
| 7 | `0x0065` historically posted twice | `0x0065` once | the double post tears the first build down (decoded in `../wifi-beacon-state-0065`) |
| 8 | `0x0069`/`0x0073` were missing from the original plan, added later (`set_mode_event=1 vap_state_syn=1`) | sent per VAP/FSM state | parity now |
| 9 | `0x07E8` chan_tx_cali was missing (added as the A1 rung; **the beacon emitter**) | sent per channel | parity now |

The only deltas that touch the per-link byte and the record are **#4 and #5**;
they are the whole circularity.

---

## 3. The per-link byte: what it is, who reads it, who writes it

### 3.1 What it is [V]

`u8[per-link+0]` and `u8[per-link+1]` are the **per-VAP and per-user index
pair**, not an "AP role" enum:

| consumer | pin | use |
| --- | --- | --- |
| beacon build | CA `0xA3B8C`-`0xA3BA8` | `0x00416480 + 0x118*u8[+1]`, stamp `+0x116` (the per-VAP TBTT byte); `>1` only skips the stamp (a log id `0x1E5`, not a hard gate) |
| admission-record role | CA `0x8415C` | `record[9] = u8[+1]` -> row `+4` bits 1-2 (`role<<1 | bit3 | u16[mctx+0x522]<<4`) |
| data path event callbacks | CA `0x74600`-`0x74612` | `offset = 0xFC0*u8[+0] + 0x7E0*u8[+1]` off CA `0x173800` |
| VAP teardown | CA `0x5E958` | clears `0x00416480 + 0x118*u8[+1] + 4*mctx[0]` |
| boot publisher | CA `0x48A70`/`0x48A7E` | `band+0xD70 = min(u8[+1], 2)` (the DFS/attach enum consumed by the `0x01F7` worker) |

So the same byte is a **table/index selector**, and the record's bits 1-2 are
that index. A record built with index 0 is the record of the band's first
VAP/user - which is what a single-VAP bench AP is.

### 3.2 The object and its boot state [V]

* The per-link objects are the firmware's static **bank records + `0x10`**:
  bank0 CA `0x174BE0+0x10 = 0x174BF0`, bank1 CA `0x175A08+0x10 = 0x175A18`
  (getter CA `0xB1EE4`: bank base literal `0xB1F4C`, stride `0xE28`, `+0x10`,
  gates `u8[bank+9]==1` and `u8[bank+0xE28*idx+0x1D2]==1`). Host phys of the
  bench-visible bank0 byte: `0x4082CBF1`.
* The boot **zero-fills** CA `0x174BE0` for 0x1C68 B (CA `0xD1B68`).
* The boot per-record body **publishes** the per-link into
  `band+0x1A00` (CA `0x48A6C`) and derives `band+0xD70` from `u8[+1]`
  (CA `0x48A70`-`0x48A7E`).
* The create worker **binds** the published per-link into `mctx+0x4B0`
  (CA `0x44BBC`).
* Nothing else initialises `+0/+1`.

### 3.3 Who writes it [V/I]

Two independent censuses over the whole image (KAT F2/F4):

| census | sites | byte stores to `u8[+0]/u8[+1]` |
| --- | ---: | ---: |
| `ldr.w rX,[rY,#0x4b0]` (the per-link through the module context) | 278 | **0** (straight-line, stops at control flow / register clobber) |
| `bl 0xB1EE4` (the per-bank getter) | 41 | **0** (`r0` before any clobber) |
| literal-seeded entries into CA `0x174BF0`/`0x174BE0` (sibling `bootgate.py writers`) | 2 literal homes | only the **release** path (`0xD477A` `+0x1C2`, `0xD47A0` `+0x6D0`) - never `+0/+1` |

**Conclusion:** there is no firmware writer of the per-link index bytes in the
decoded paths; the only way to change them is a **host BAR0 firmware-RAM
write** - exactly what the bench's H14 (`0x4082CBF1 = 1`) and H2 (temp 1 +
restore) do. The vendor host has no such write: the module has no reference to
CA `0x174BF0`/`0x174BE0` at all, and its AP path is only config events.

### 3.4 So why did the D1/H1 fires behave as they did? [V\* + I]

* The **record row is needed**: with no record at all the unicast pre-association
  auth never arrives (R1b/PD9/PD11 and the H9 verdict: probes deliver, auth
  dropped before the RX counters) [V\*]. The record's MAC + the VAP identity are
  what the MAC's admission lookup uses (CA `0x82BC8` walks the row chain and
  compares `+6..11`).
* The **role bits 1-2 do not gate that comparison** - the lookup at CA `0x82BC8`
  matches the MAC only [V from the `wifi-fw-record-apply` reader census; I on
  the MAC hardware's use]. The H1 fire is the live proof: record `0x0009`
  (role 0) + beacon on air, and an arrived auth frame (ledger 17:00) [V\*].
* The H2 "role 1" need came from the D1 boot where the auth timed out - but that
  boot had no beacon and its delivery path was still the pre-fix parser; the
  static decode gives the role bits no admission role. The **role-1 write is
  the beacon suppressor** (the same byte indexes the per-VAP table).

---

## 4. The decision: (a), (b) or (c)?

* **(a) a different per-link state at the beacon's build time** - true in the
  trivial sense that the vendor's byte is 0 and ours was 1, but **not** because
  of a vendor ordering of firmware actions: the vendor never changes the byte,
  it is boot state, and the stock's value is the zero-filled boot value.
* **(b) a different record role assignment** - **this is the answer**: the
  vendor's index is **0**, and with the stock's mode byte 0 the record branch is
  not even taken. Our "role 1" is a host invention.
* **(c) a firmware-internal state we cannot reach** - no: the byte is in
  host-readable/ writable FW-RAM, and the vendor-parity value is reachable from
  the host (it is the default).

The stock's coexistence is therefore the bench's `body6=0`/role-0 state: the
set_mac's chain-A write (the vendor path), an admission row with index 0 if the
record is wanted, per-VAP index 0, and the beacon. There is no third state the
vendor boot reaches that our boot cannot. Note that this answer is robust to the
one [I] datum: **if** the stock's cfg mode byte were 2 after all (so the record
branch *is* taken), the record's role would still be `u8[per-link+1]` = the
boot byte 0 - i.e. the same role-0 row - so no role-1 write appears on any
vendor path either way.

---

## 5. The host-side fire (the recipe, in short)

Drop the two bench-only deltas, keep the vendor's values, and take the delivery
path that is proven:

1. Firmware **PD4 / `FIRMWARE.PD13R.bin`** (no PD14/PD16/PD17 role fix).
2. The **doublemac/H2 line with `role_temp_write=0`** (= no role write at all;
   `set_mac_twice=1` gives the vendor's chain-A **and** the role-0 record from
   one worker series), `vap_add_body6=0`, `vap_wait_valid=1`; **no H14 host
   role write**.
3. The F1-closed R1 mgmt line (`mgmt_tx=1 mgmt_filter=1`, `allow_frames=64`) with
   the **fixed** `rx_parse=2` (the `wifi-rx-payload2` delta, in the
   doublemac/H2 base) or the legacy `mgmt_rx=1` delivery (proven in R1).
4. Readbacks: `gate3e9=0`, chain-A band0 `0x403FA0EC=0x00000200` /
   `0x403FA0F0=0x68693501`, record row `+4..5 = 0x0009`, MAC
   `00 02 01 35 69 68`, `u8[0x4082CBF1] = 0`, beacon on air, then the client's
   auth subtype `0x0b` and hostapd `authenticated`.

Full procedure, matrix and stop rules: [FIRE-RECIPE.md](FIRE-RECIPE.md).

---

## 6. Honest limits

* The vendor's cfg mode byte is **[I]**, not **[V]**: the local objdump text has
  no caller of `wal_config_add_vap` (it is reached through a data-section ops
  table, and the local disassembly covers `.text`, `.text.unlikely` and
  `.init.text` only), so the cfg struct's byte 6 is only known to have **no
  writer in the add path**; the explicitly-zero byte-6 store in the hipriv WAL
  body (`0x147998`) and the absence of any record-related message in the stock
  capture support 0. A device-side read after a stock boot would settle it (the
  boot bank byte and `mctx+0x3E9` if the module context were known).
* The "no firmware writer" census is bounded by the decoded pointer-acquisition
  sites (278 + 41) and the literal-seeded store taint; an indirect writer via a
  pointer stored in an unrelated structure cannot be excluded from static code
  alone. The live datum "the bench reads 0 on every beaconing boot" (the
  persistent suppression only appears after the host write) is consistent.
* The MAC hardware's use of the row's role bits is [I]: the firmware's only
  reader (`0x82BC8`) matches the MAC; the role bits are consumed by the data
  path/hardware beyond the decoded image.
* The ledger's own two data points conflict on role 0 (15:40 "auth timed out"
  vs 17:00 "an auth frame arrived and our parser refused it"); this lane reads
  the 17:00 entry as the diagnostic one because it names the refused subtype and
  the reason, and the 15:40 timeout as a boot without the fixed parser. The fire
  in [FIRE-RECIPE.md](FIRE-RECIPE.md) discriminates with one boot.
* No device was contacted; the recipe is the Lead's to fire with a human at the
  bench (bench link PASS, recovery card READY, UART read-only).

---

## 7. Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-vendor-order
$PY $L/tools/kat_vendor_order.py            # 54/54 PASS
$PY $L/tools/kat_vendor_order.py --decode   # = evidence/site-decode.txt
```

The vendor-module pins are re-derived from the local
`/home/shibbityshwab/vendorcmds/out/wifi.dr.dis` (objdump text of the vendor
`hi5622v100_wifi.ko`); the firmware sites from the pinned image in place. The
KAT prints mnemonics/offsets only - no vendor bytes.
