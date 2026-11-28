# BA / A-MPDU aggregation - the firmware implementation and the host interface

**Lane:** `wifi-subsystems` (host-only). **Basis:** the host decode inherited from
`wifi-ba-agg` (task-178) and `wifi-ba-tx-impl` (task-217) is re-used and cited; **everything
in §3-§6 is new in this lane** (the firmware side: handlers, the per-TID slot context, the
bind programmer, the config-key surface, and the readback).

Status in one line: **the host half is already firable (`ba-tx` B2 PASS), and this doc adds
the firmware model + readback that makes B3 (a real BA session) evaluable instead of a blind
frame send.**

---

## 1. The split (who owns what)

```
host (vendor .ko hmac / our clean-room driver)          chip firmware
----------------------------------------------         ---------------------------------------
802.11 ADDBA req/rsp + DELBA OTA frames        -->     (rx mgmt path)
per-TID TX session mirror (hmac, 0x88 stride)  --g0 0x0A--> per-TID BA context (slot ctx)
per-TID RX reorder (software scoreboard)       --g0 0x0B--> per-TID slot bind / A-MPDU gate
TX BA state machine + notify                   --g0 0x1C--> internal MAC-core message 0x0B
                                               <-D2H 2/3/0x0F/0x1D-  fw->host BA events
config event key 0x00D7/0x00F1/0x01DB/0x032C   --g0 id1--> BAR tx / (NOP) / aggr-num / class
```

The firmware owns the per-TID contexts that actually gate aggregation; the host owns the
802.11 negotiation and a session mirror. Stock hostapd has none of the vendor WAL commands
(`addba_req` 0xBA, `delba_req` 0x324, `set_baw_size` 0x32C), so the negotiation must run
in-kernel (or through our own debugfs/nl80211 hook) - unchanged finding from `wifi-ba-agg`.

## 2. Host messages involved (inherited [V], re-checked against the dispatch table)

| direction | message | shape | role |
| --- | --- | --- | --- |
| H2D | **g0 id 0x0A** | 12 B hdr + 32 B payload = 44 B | BA relay: subtype 1 = ADDBA-response relay (configure the fw session), subtype 2 = DELBA relay (clear) |
| H2D | **g0 id 0x0B** | 12 B hdr + 8 B payload = 20 B | A-MPDU TX start (`payload[0]=0`) / end (`=1`) |
| H2D | **g0 id 0x1C** | 12 B hdr + 20 B payload = 32 B | TX BA notify (a MAC-core kick - see §4.3) |
| H2D | **g0 id 1 config event, key 0x00D7** | config-event frame | send a BAR (requires an *armed* fw slot ctx; §5.1) |
| H2D | **g0 id 1 config event, key 0x00F1** | config-event frame | dump BA bitmap - **firmware handler is a NOP** (negative result; §5.2) |
| H2D | **g0 id 1 config event, key 0x01DB** | config-event frame | set the A-MPDU aggregation number global (§5.3) |
| H2D | **g0 id 1 config event, key 0x032C** | config-event frame | 3-bit BA class into the module context (§5.4) |
| D2H | **id 2 / 3 / 0x0F / 0x1D** | fw->host BA events (create / delete / peer-DELBA / unified action) | host-side handlers decoded in `wifi-ba-agg` T7 |
| OTA | ADDBA req/rsp 33 B, DELBA 30 B | mgmt action frames | host builds/parses; field maps in `wifi-ba-agg` T8 |

Wire field maps for the three H2D messages are in `wifi-ba-agg/TABLES.md` T3-T5 and
`wifi-ba-tx-impl/TABLES.md`; they are byte-exact and are **not** re-derived here. The
firmware-side decode below confirms every field that the firmware actually reads, and
confirms which ones it ignores.

Payload field map used below (`payload = hdr + 0xC`):

* `g0 0x0A` subtype 1: `+0` u16 type=3, `+1` u8 subtype=1, `+2` u16 user key,
  `+7` u8 TID, `+9` u8 ADDBA status, `+0x0C` u16 BAW, `+0x10` u16 BA timeout,
  `+0x12` u8 A-MSDU, `+0x14` u16 dialog, `+0x15` u8 policy.
* `g0 0x0A` subtype 2: `+0` u16 type=3, `+1` u8 subtype=2, `+2` u16 user key,
  `+7` u8 TID, `+8` u8 initiator, `+0x14` u8 clear flag (must be 0).
* `g0 0x0B`: `+0` u8 start/end, `+1` u8 TID, `+2` u16 seq, `+4` u16 user key,
  `+6` u8 flow flag.
* `g0 0x1C`: `+0..1` u16 user key, `+2` u8 TID, `+3` u8 notify value (0/1/2).

## 3. Firmware dispatch (new [V])

The group-0 H2D dispatch table is a **12-byte-row table at CA `0x10CCFC`**
(`{u32 id, u32 fn|Thumb, u32 aux}`, sentinel/zero rows in the holes):

| id | firmware handler CA | role |
| ---: | ---: | --- |
| 0x01 | 0x43D58 | config-event carrier (key -> handler tables, §5) |
| 0x02 | 0xD6068 | alg-cfg carrier (used by the rate-control sibling) |
| **0x0A** | **0x5FF64** | BA relay (ADDBA-rsp configure / DELBA clear) |
| **0x0B** | **0x5E2F4** | A-MPDU TX start/end |
| **0x1C** | **0x5DFA0** | TX BA notify -> internal MAC-core message 0x0B |
| 0x0F | 0x62EC0 | (sibling - D2H-related host-core path) |
| 0x11 | 0x62E1C | scan-slot bind sibling (uses the same `0x95188` programmer) |

The BA relay handler (0x5FF64) was already fully decoded in
`../wifi-scan-full/REPORT.md` §3 - in this lane's model it is the writer of the **per-TID
slot context** (§4.1). The other two are decoded here.

## 4. What the firmware does with the host messages (new [V])

### 4.1 The per-TID slot context - the state that gates aggregation

The firmware's BA state is a per-object array of **8 slot contexts of `0x20` B** at

    slot_ctx(obj, slot) = obj + 0xEC + slot*0x20        slot = 0..7  (the TID)

where `obj = pool_object(user_key)` and the pool lookup is `0xD6A1E(key)` ->
`0xD6A1E = 0x94728(0, key)` -> pool descriptor `*(0,0x170E28)`; the pool is
**146 objects x 0x388 B at CA `0x126D18`** (`../wifi-scan-full/REPORT.md` §4; the descriptor
fields are count `+0x6E8`, stride `+0x6EC`, base `+0x6FC` - see §6.1 for the readback).

Slot-context fields (relative to the slot base; all `[V]` from the handler write/read sites):

| off | width | field | written by | meaning |
| ---: | ---: | --- | --- | --- |
| +0x05 | u8 | **role** | `0x95188` | `1` if `module[0x18C] & 0x20` else `2` - a TX/RX direction role `[I]` |
| +0x10 | u16 | **window start / BAW floor** | relay `+0x0C` (min rule), `0x95188` (min rule when `module[4]==2`) | smallest BAW seen; the aggregation window floor |
| +0x12 | u8 | **count / end** | cleared by the clear helper `0x5FEC0` | only the clear path writes it - the host cannot set it (`../wifi-scan-full` F7) |
| +0x13 | u8 | **state / enable** | relay subtype 1 sets **2** | **2 = armed**; the start path and the send-BAR path both gate on `== 2` |
| +0x15 | u16 | **compare / dialog+params** | relay stores `+0x14` dialog compare | mismatch with `+0x12 != 0` triggers the `0x950C4(module,obj,slot,1,0x20)` side path |
| +0x17 | u8 | **A-MSDU / mode** | relay `+0x12` | from `wifi-ba-agg`; also the scan-engine "mode" alias |
| +0x18 | u16 | **BA timeout** | relay `+0x10` | stored raw |
| +0x1A | u16 | **seq / value** | relay `+0x0C` = max(1,v); start `+0x2` = seq | `0x95188` writes it last |
| +0xFF | u8 | state copy = slot_ctx+0x13 | same write | the gate the A-MPDU start and send-BAR read |

### 4.2 `g0 0x0B` - A-MPDU TX start/end at CA `0x5E2F4`

```
hdr = msg_header(msg); payload = hdr + 0xC
module = 0x961AE(hdr[3])                       # band module by chip/band id
switch payload[0]:
  0: 0x95188(module, payload)                  # start -> bind the slot (below)
  1: obj = 0xD6A1E(u16 payload[4])             # end -> clear the slot
     if obj:
         u16(obj + (payload[1]+8)*0x20 + 6) = 0    # a per-slot credit word (slot+8 block)
         u8 (obj + payload[1]*0x20 + 0xF1) = 0     # role cleared
     else: log
  default: log
```

So **start** hands the whole payload to the bind programmer, and **end** clears exactly the
role + credit word - it does **not** touch the slot state `2` (that is the relay's clear
subtype, `g0 0x0A` subtype 2). The host contract is unchanged: start is only meaningful when
the slot is armed; end is unconditional in the host (`wifi-ba-agg` T4).

### 4.3 `g0 0x1C` - TX BA notify is a MAC-core kick, not a parameter message (new, important)

`0x5DFA0` does **not read its payload at all**:

```
hdr_in = msg_header(msg); saved = {hdr_in[1], hdr_in[2], hdr_in[3]}
m = 0x102822(0xCC, 6)                          # alloc an internal message node
hdr = msg_header(m)
hdr[0] = hdr[0] & 0xF0 | 2                     # dest/type nibble = 2
hdr[6] = 0x0B                                  # internal message id 0x0B
hdr[7] = 0; hdr[8] = 0
hdr[1] = hdr[1] & 0x0F | saved[1] & 0xF0       # copy the chip nibble
hdr[2] = saved[2]; hdr[3] = saved[3]
hdr[0xD0] = 1
0x102760(m)                                    # send; on failure 0xBEFF8 free + log
```

Consequences for the fire path:
* the 20-byte payload (`user key / TID / notify value`) is **ignored by this firmware build**;
  a payload-correctness bug in the host cannot corrupt the fw here - but it also cannot
  *carry* anything: the message is a "re-evaluate aggregation for this chip" kick that makes
  the MAC core emit its own internal `id 0x0B` message.
* only `hdr[1].high nibble`, `hdr[2]`, `hdr[3]` (the band/chip addressing bytes) matter.

### 4.4 `0x95188` - the per-slot bind programmer (shared with the scan-slot sibling)

`0x95188(module, req)` evaluates `req` as `{+1 slot, +2 u16 value, +4 u16 obj key,
+6 force flag}` (this is why the `0x0A` handler synthesises a 3-word struct `{slot,
payload+0x0C, obj+0x18, 0}` for it, and why `0x0B` start passes the payload directly):

1. `obj = 0xD6A1E(u16 req[4])`; no object -> log, return `100`.
2. **gate:** if `req[6]==0` (not forced) and `slot_ctx+0x13 != 2` -> log, return `0x8B2D`.
   (Return value rides back as the per-id `dev_ret` only in the alg family; here it is a log.)
3. `slot_ctx+0x05 = 1 or 2` (direction role from `module[0x18C] & 0x20`).
4. `0x5FE40(obj, slot, 1)` - the credit/guard helper (§4.5).
5. `u16(obj + slot*0x20 + 0x106) = req[2]` (the seq/BAW value; note `+0x106 = slot_ctx+0x1A`).
6. if not forced **and** `module[4]==2`: `slot_ctx+0x10 = min(slot_ctx+0x10, req[2])`.
7. if `obj index < 0x80` and `slot < 8`: update the **bind table**
   `CA 0x1064260` at entry `(index*0x28 + slot + 8)*2` (bit 11 of the u16 flags a valid
   record) and the **bind record array** `CA 0x1067BE0`, stride `0x28`: record
   `[+0] = value-1`, `[+1] = max(old, value-1)`, under the `0xB286C/0xB285C` lock.
8. The record arrays are **firmware RAM** (outside the image): only their fixed addresses are
   known; their initial values are runtime state (§6.2 readback).

Interpretation: this is the firmware's per-(band, TID) **aggregation bind**, not a generic
scheduler table. The `+0x106` value is the "seq/BAW" the slot uses; the bind record is the
per-object/per-slot watermark pair `(value-1, max(value-1))` - consistent with a per-TID
`[start, max-seen]` aggregation range `[I, high]`.

### 4.5 `0x5FE40` - the aggregation credit guard `[I]`

Called with `increment` 1 (bind) or 0 (clear). Reads `module[0x1D]` -> `0x9D188(chip)` ->
chip context; takes a "credit" word `module+0xE4` (u32) for module types 6/8, else
`module+0xE0` (u16); **only if that value > 9000 and `slot_ctx+0x106 > 8`** it bumps
`chip_ctx+0x1A90` by +/-1. The exact physical meaning of the >9000 gate is [U]; the code
shape (a fast-path counter adjusted on arm/disarm when a large bandwidth/rate value is
present) is a guard to be preserved, not reasoned about in the fire path.

### 4.6 `0x5FEC0` - the clear helper (relay subtype 2 / clear path)

`slot_ctx+0x12 = 0`, `0x5FE40(obj,slot,0)`, `u16(obj+(slot+8)*0x20+6)=0`,
`slot_ctx+0x05 = 0`, `0xBCD54(band, slot_ctx)`. Note it does **not** clear `+0x13` (state)
here - the BA relay's action branch calls `0x5FEC0` before writing `+0x13`; the actual state
transition is in the relay handler (`wifi-scan-full` §3.3).

## 5. The BA config-key surface (new [V]; keys from the firmware key table)

The g0 id 1 config-event handler (CA `0x43D58`) scans two 8-byte-row tables by the u16 key
at `payload+8`: a **217-row main table at CA `0x10C23C`** and an **88-row secondary table at
CA `0x103BF8`**; the row is `{u16 key, u16 x, u32 fn}`. The BA-relevant rows:

### 5.1 `key 0x00D7` -> CA `0x8746C` - send a BAR (BlockAckReq)

* validates the slot: `obj[slot*0x20+0xFF] == 2` else log + `0x8B2D` (the same armed gate).
* allocates a 600-byte buffer, builds a BAR through `0xBD0BC(...)` (`*frame = 0x84` - the
  BAR control word; `frame[0x11] = slot_ctx[0] << 4` (the per-slot class/TID byte the fw
  stores at slot+0x00 `[I]`); `frame[0x30] = (frame[0x30] & 3) | 0x84`), posts it via
  `0xBFE54(band, module, buf)`, and on success calls `0x9480C(slot_ctx, 0)` (clears the
  per-slot BAR bookkeeping).
* **this is the only host-triggerable BA control-frame path** and it is gated on the same
  armed state - a good fire observable after a session is configured.

### 5.2 `key 0x00F1` -> CA `0x80E62` - "dump BA bitmap" is a **NOP**

The handler is literally `return 0;`. The host `hmac_config_dump_ba_bitmap` config event has
**no firmware effect in this build** - any plan that expects a firmware BA bitmap dump via
this key is dead. Use the host-side session mirror + D2H events + the §6 readback instead.
(This is a firable negative: send it once, confirm no fw log/no state change.)

### 5.3 `key 0x01DB` -> CA `0x8121C` - A-MPDU aggregation number

`if payload[0]==0: u16(CA 0x165BD0) = 0 else u16(CA 0x165BD0) = u16(payload+2)`; logs line
`0x758`. The global `CA 0x165BD0` is a **firmware-RAM observable** (see §6.2). The host
sender is `hmac_config_set_ampdu_aggr_num` (inherited T6).

### 5.4 `key 0x032C` -> CA `0x81250` - 3-bit BA class into the module context

`module[0xDA] = (module[0xDA] & 0xF8) | (payload[1] & 3) | ((payload[0] & 1) << 2)`; logs
`0xD9A`. The host-side sender for WAL cmd 0x32C is `hmac_config_set_baw_size`
(`wifi-ba-agg` T1), so this is the firmware store of the host's BAW-size class
`[I: the 3 bits are a BAW/window class]`. **The same `module[0xDA]` byte carries the TWT
flags in bits 6/7** (`key 0x035D`, `wifi-ax-twt-impl`) - a shared capability/class byte;
do not write it blindly from two features on the same boot.

### 5.5 `key 0x032B` -> CA `0x81914` - band flag bit 6

`band = *(module+0x190); band[0x19A] = (band[0x19A] & 0xBF) | ((payload[0] & 1) << 6)`.
Host identity of key 0x32B is [U] (no host WAL row mapped in the inherited tables); recorded
so a later fire does not mistake it for the BAW key.

## 6. What the host must set, and what it can read back

### 6.1 State the host must set (the minimal real-session sequence)

1. Host negotiates ADDBA (OTA) - the AP is the TX originator (`ba-tx` B3). On the peer's
   ADDBA response: post **g0 0x0A subtype 1** with the negotiated fields (TID, user key,
   BAW, timeout, A-MSDU, dialog, status 0, policy). Firmware result: slot state `2`, BAW
   floor at `+0x10`, timeout at `+0x18`, dialog at `+0x15`, A-MSDU at `+0x17`, value at
   `+0x1A`, role at `+0x05`.
2. On every A-MPDU start (TX): **g0 0x0B start** `{0, TID, seq, user key, flow flag, 0}`.
   Firmware result: bind table/record update + gate check. On the session end: **g0 0x0B
   end** `{1, TID, 0, user key, 0, 0}`.
3. On DELBA: **g0 0x0A subtype 2** with `+0x14 = 0` (the clear flag must be zero).
4. Optional control: **config key 0x00D7** (BAR, only when armed), **key 0x01DB** (aggregation
   number), **key 0x032C** (BAW class).
5. The TX BA notify **g0 0x1C** can be sent as a kick at any point; its payload is ignored by
   the firmware.

### 6.2 Observable readback (firmware RAM via the driver's BAR0 window)

`firmware RAM phys = CA + 0x406B8000`; the on-box read form is `bar0read3 <phys>` (the
existing fire-script helper; `BAR0 = phys - 0x40000000`). Full machine-readable map:
`tools/fw_tables.py --readback`.

| observable | CA | phys | width | expected |
| --- | ---: | ---: | ---: | --- |
| object-pool descriptor (count/stride/base at `+0x6E8/+0x6EC/+0x6FC`) | 0x170E28 | 0x40828E28 | u16/u32/u32 | `0x92 / 0x388 / 0x126D18` - proves the BA pool is up |
| per-object slot ctx (TID n) | `base + 0xEC + n*0x20` (base=pool[+0x6FC]) | +0x406B8000 | 0x20 B | `+0x05` role 1/2; `+0x10` BAW floor; `+0x13` = **2** armed; `+0x18` timeout; `+0x1A` value |
| per-slot credit word | `obj + (n+8)*0x20 + 6` | +0x406B8000 | u16 | 0 after end; nonzero while bound |
| bind table | 0x1064260 | 0x4171C260 | 2 B entries | entry `(obj_idx*0x28+slot+8)*2`, bit11 valid |
| bind records | 0x1067BE0 | 0x4171FBE0 | 0x28 B stride | `[0]=value-1`, `[1]=max` |
| ampdu aggregation number | 0x165BD0 | 0x4081DBD0 | u16 | last `key 0x01DB` set value (0 = cleared) |
| module `[0xDA]` class byte | `module + 0xDA` (band0 module CA 0x174BF0 -> phys 0x4082CBF0 `[I: same object as the handler's module]`) | 0x40830CCA | u8 | low 3 bits = last `key 0x032C`; bits 6/7 = TWT |
| band `[0x19A]` bit 6 | `*(module+0x190) + 0x19A` | dependent | u8 | last `key 0x032B` |

Readback caveats: the pool/slot/bind state is **runtime RAM** - read it only after the AP is
up and the message was posted; a zero slot means the relay did not land or the wrong user key
was used. The `bar0read3` window is the driver's iATU-mapped firmware-RAM view (the same
window the `w3knob`/`dfs` lanes use); never use the RC misc window.

### 6.3 D2H / log observables (no new driver work)

* D2H ids **2/3/0x0F/0x1D** are the firmware's own BA events (host side decoded in
  `wifi-ba-agg` T7): id 2 = fw asks for a TX BA setup, 3 = delete, 0x0F = peer DELBA,
  0x1D = unified action (action 1 carries an embedded ADDBA response). These are the
  *firmware-initiates* path: on a boot with a live client, any of them proves the fw BA
  engine is running.
* `key 0x01DB` and the BAR path log through the firmware's own log ring (visible on the
  UART/OAM capture, human-attended only).
* Our driver's `cfg80211_status` `ba:` line remains the host-side mirror (peers/active/
  pending counters) - it is **not** a firmware proof.

## 7. What a fire needs (the rungs)

**Rung BA-B2R (re-confirm, no peer, no RX gate):** fire `/home/shibbityshwab/firepack/ba-tx/`
(`ba_enable=1`) exactly as `../firepack/FIRE-ORDER.md` R8. PASS = the existing markers **plus**
the new readback: pool descriptor `{count 0x92, stride 0x388, base 0x126D18}`, aggregation
number global = 0 (untouched), no `ba:` state (host active=0), page golden. This proves the
firmware BA object pool is alive before any session exists.

**Rung BA-B3 (the real session; needs the RX gate closed - the AP must have a client):**

1. fire `ba-tx` with `ba_enable=1`, 2.4 GHz AP up (existing load line);
2. host completes ADDBA and posts the three messages (§6.1). Rate-limit: one session, one
   TID (TID 0 / best effort), never post twice;
3. readback after the ADDBA response relay: slot state `+0x13 == 2`, role `+0x05 in {1,2}`,
   BAW floor `+0x10` == negotiated BAW, timeout `+0x18` == negotiated;
4. post exactly one `key 0x00D7` BAR (optional) and read the per-slot credit word;
5. **PASS** = the step-3 readback matches the negotiated parameters **and** the AP keeps
   beaconing/page golden **and** no exception. D2H BA events, if any, are recorded.
6. **STOP** on: slot state != 2 after the relay (the message did not land or wrong user key),
   any `0x8B2D` gate sign, a firmware exception/OAM line, a second session attempt on the
   same boot, or page != golden.
7. Rollback: power-cycle; the module is never `rmmod`ed.

**Never:** write `key 0x00F1` and expect a bitmap; assume `g0 0x1C` carries the notify
parameters; send `key 0x032C` and the TWT `key 0x035D` on the same boot (shared
`module[0xDA]` byte); re-post a consumed relay.

## 8. Gaps (parked, with the reason)

| gap | status |
| --- | --- |
| D2H ids 2/3/0x0F/0x1D **sender** CA in the firmware | [U] - the host contract is complete; locating the senders needs a D2H-ring xref walk, not needed for B3 |
| object identity/role of the 146-object pool | [U]/[I] - `wifi-scan-full` §4 reads it as the BA/user context pool; the slot array fits |
| `0x5FE40` >9000 gate and `chip+0x1A90` counter meaning | [U] - preserve, do not interpret |
| the exact semantics of bind record `(value-1, max)` pair | [I, high] |
| whether the fw requires a user-sync item after the relay | [U] - the bench artifact does not send one; if B3 readback shows state 2 but no aggregation, that is the first thing to test |
