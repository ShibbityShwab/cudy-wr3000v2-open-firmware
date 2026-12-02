# B2 - the CPU0 firmware RX-mgmt classification: where a unicast AUTH dies

**Agent:** b2-rx-classify (TrackB-2). **Date:** 2026-12-02 (repo clock). **HOST-ONLY**:
no router contact, no build, no fire, no git. Every address below is a firmware CA
(**CA = file offset + 0x40000**) re-derived from the pinned image in place; the KAT
[tools/b2_rx_classify.py](tools/b2_rx_classify.py) --selftest **111/111 PASS**.

**Pins**

| artifact | value |
| --- | --- |
| vendor firmware | /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin, 928,920 B, sha256 7fc87e20...c3ef311b |
| vendor module (host side, dispatch-table cross-refs only) | rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko, sha256 de78ec07...5dcfd9521 |
| decompiler dumps | /home/shibbityshwab/fwruntime/dump.c, /home/shibbityshwab/vendorassoc/ko25-dump.c |
| SMAC image (embedded) | ITCM = file 0x0D7BC4, DTCM = file 0x0E252C; SMAC-local 0 = CA 0x117BC4 |
| host windows | CPU0 RAM phys = CA + 0x406B8000; device IO phys = CA + 0x3B8000 (prior lanes) |

Grades: **[V]** re-derived here and asserted by the KAT; **[V*]** committed lane/bench
datum (cited, not re-assumed); **[I]** inference; **[U]** needs a device read.

---

## THE ANSWER (one paragraph)

**The unicast AUTH is not dropped by a comparison inside the CPU0 RX path - it is
routed away from the host path by two MAC-stamped descriptor fields, and the CPU0
firmware only consumes them.** The end-to-end chain is: SMAC RX-complete ISR
(ITCM 0x2A98) -> CPU0 IRQ handler 0xB53A4 posts an internal g2/id3 event ->
consumer 0xBBC9C -> per-frame datapath 0xBA1C8 -> the CRX builder 0xB9780.
The builder's gate block (G1 0xB97EE, Gsel 0xB9816, Gclass 0xB9864,
S3/S4/S5 0xB9A84..0xB9BAC, P 0xB9C1A, Gmgmt#1 0xB9CFE) leaves exactly one
per-frame routing decision: the **SPLIT at 0xB9D16-0xB9D20**, which tests the
normalized rxinfo[0x15] = the raw MAC descriptor u16 at node+0x2A (bits 2-3 =
route, bits 4-6 = D2). Route 0 -> the host delivery entry 0xB9EAA -> 0x914CC
-> the drain loop 0xBA0A0 builds **g1 id13** (0xBA144-0xBA17A). Route 8 -> the
firmware-local management consumer 0xB9D24, which either posts a
**g1 id0x14/0x15 "send disassoc/deauth" request** (only when D2 == 0x40) or logs
0x6FC and frees the frame - **the host g1 id13 is never built on that branch**.
The route/D2/class/type bytes are MAC-stamped: a full-image census finds **no CPU0
writer** for any received-frame descriptor byte except the single class re-stamp at
0xB2DCC (and that one only under the per-frame forward flag, from the SMAC
completion container). The firmware compares **no frame address** to decide host vs
local; the only address comparisons in the RX path are (a) the local report's SA
lookup into the module station table (0xBD6B8 -> 0x8CFF8 -> 0x1028F4) and
(b) inside the host-route dispatcher 0x914CC (DA vs [module+0x190] for
control/data frames, SA vs the station table, and - for management frames - a
newly decoded host-delivery gate in 0x8F77C). That gate contains an
**AUTH-specific duplicate/rate-limit block gated by u8[chip_instance+0x501] bit1,
the 802.11k switch mirror**, which the host can set/clear with H2D config event
**key 0x02C2** (firmware worker CA 0x84A44); it is the only host-reachable,
AUTH-specific RX drop found. Why the client's auth carries route 8 (while its
broadcast probes carry route 0) is **not decided by any CPU0 code**: it is decided
by the MAC's RX classification state, whose only host-reachable control surface is
the per-VAP RX-mode configuration (Track A).

---

## 1. The receiver chain, re-derived (with corrections)

0xBBC9C -> 0xBA1C8 -> 0xB9780 is confirmed, but two prior-lane readings are
corrected here:

1. **info[+6] is NOT a forward flag.** The drain-loop byte rxinfo[6] is the
   **module/destination index** the builder itself writes: 0xB9BDA
   (strb r3,[r5,#6] = *module_ctx) on the ordinary S5 path, and 0xB9F8C
   (strb r3,[r2,#6], the module-18 / per-VAP branch). G7
   (0xBA0FC load, 0xBA108 bl 0xBC524) resolves that index through the
   per-module destination-stamp table, not a boolean. [V]
2. **The real per-frame forward flag is bit 6 of the raw descriptor byte at
   node+0x1D** (0xB9820 load, 0xB982E ubfx #6,#1), normalized into
   rxinfo[9] bit0. If set, the builder calls 0xB2CF4, which walks the SMAC
   frame chain and **re-stamps the class nibble** of every frame from the
   completion container (u8[container+7]>>4, store at 0xB2DCC); if clear the
   frame nodes are appended directly (0x102662 at 0xB9860). The flag gates the
   *class source*, never the host/local route. [V]

0xBA1C8 is the per-frame datapath: it pops the SMAC completion queue
(0xD1A6C at 0xBA254), increments the per-band descriptor counter
(band+0xCC1 at 0xBA240-0xBA248), extracts the RSSI/status fields from the
completion object (+0x14/+0x15, +0x18, +0x27>>4, +0x28, +0x96), builds
one internal g2/id2 message per frame with hdr[0xC] = frame, hdr[0x14] = band
object, hdr[0x1D] = RSSI, hdr[0x1E] = RSSI16 (0xBA444-0xBA488) and calls the
CRX builder (bl 0xB9780 at 0xBA48A). It does **not** read descriptor route or
class bytes itself. [V]

### 1.1 Buffer geometry (needed to read the field table)

0x409EA(frame) returns the 12-byte node header of the received-frame buffer;
then

| derived pointer | expression | KAT |
| --- | --- | --- |
| rxinfo | 0x40CBA = 0x409EA + 0x0C | [V] |
| MPDU | 0x40CCE = 0x409EA + 0x3C | [V] |
| per-module destination stamp | 0xBC524(id) = u32[0x170E08+0x650+4*id] + u16[0x170E08+0x6FC], valid id <= 0x12 | [V] |

The RX descriptor prefix sits at node+0x0C..0x3B (48 B, MAC-stamped); the MPDU
starts at node+0x3C. The normalize block (0xB98F8-0xB9A56) reads the *raw*
fields at node+0x1C..0x37, builds a 48-byte block on the stack and memcpys it
over rxinfo (bl 0xC1E44 at 0xB9A56). Raw -> normalized map (only the fields
that matter here):

| raw node offset | target rxinfo | meaning (consumer) |
| --- | --- | --- |
| +0x1D bit6 | rxinfo[9] bit0 (0xB9974) | **forward flag** -> 0xB2CF4 class restamp |
| +0x1D bit7 | rxinfo[9] bit1 (0xB9984) | secondary flag [U] |
| +0x1F hi nibble | rxinfo[8] hi nibble (0xB99CC) | **class nibble** (Gclass + Gmgmt#1) |
| +0x1E | rxinfo[0x0A] (0xB99A4) | [U] |
| +0x2A u16 | **rxinfo[0x15] u16 (0xB9A04 load / 0xB9A26 store)** | **route bits 2-3 + D2 bits 4-6** |
| +0x2C u16 & 0xFFF | rxinfo[0x13] (0xB99F8/0xB9A00) | **12-bit MAC-stamped user id** (used by 0x914CC/0x8F77C) |
| +0x2E byte | rxinfo[4] (0xB99AC) | frame-type/AF selector -> module table 0xF4B58 |
| +0x32 u16 | rxinfo[0x11] (0xB99C4) | MPDU length |
| +0x37 lo nibble | rxinfo[9] bits 5:2 (0xB9994) | local-report address-source selector |
| node+0x3C | not normalized | MPDU byte 0 = 802.11 frame control |

---

## 2. 0xB9780's gate block, gate by gate

All rows re-derived from forced-Thumb disassembly; log ids as used by the firmware.

| gate | CA | condition (pass) | state read | failure |
| --- | --- | --- | --- | --- |
| entry | 0xB979C | message non-NULL | internal msg node | log 0xA89, ret 100 |
| resolve | 0xB97AE | 0xA4FC8(u8[node],u8[node+1]) != 0 | node+0/+1 -> band object 0x15CA08+0x1B68*band | log 0xA94, ret 0x8B2D |
| **G1** | 0xB97EE/0xB97F2 | u32[band+0x1A00] != 0 | per-chip RX context pointer | log 0xA4E, ret 0x8B2D |
| **Gsel** | 0xB9816-0xB983E | fwd flag -> 0xB2CF4 succeeds | node+0x1D bit6 + container bytes | log 0xA5D, ret 0x8B2D |
| append | 0xB9858-0xB9860 | first frame pointer != 0 | container [r7-4] | log 0xA65 |
| **Gclass** | 0xB9864-0xB986A | class nibble != 0 and != 3 | node+0x1F>>4 | log 0xA6A, 0xC510A frees both lists, ret 0x8B2D |
| **S3** | 0xB9A84-0xB9A8C | rxinfo[2] <= u16[rxinfo+0x11] | 802.11 header length vs MPDU len | log 0x9A4 |
| **S4** | 0xB9A8E-0xB9B30 | type window on rxinfo[4], gated by u8[band+0x5E] | frame type byte | log 0x9F5/0x9EE/0x9FF |
| **S5** | 0xB9B9E-0xB9BD4 | 0xF4B58(u32[band+0x1A00], rxinfo[4], &rec) != 0, then 0x961AE(*[rec+5]) != 0 | chip RX-ctx per-type module table | log 0x36F / 0x384 |
| P | 0xB9BF0-0xB9C4C | [band+0xE20], u8[+0x70], MPDU[0]&0xFC==0x40, 0xBDE98==0 | BA/module state | logs 0xA28/0x1B3; builds g1 id0x27 |
| **Gmgmt#1** | 0xB9CFE-0xB9D14 | rxinfo[8] & 0xF0 == 0x10 (class == 1) | normalized class | log 0x984, ret 0x8B2D |
| **SPLIT** | 0xB9D16-0xB9D20 | rxinfo[0x15]&0xC != 8 -> host route | **MAC route bits** | route 8 -> local path |
| R1 | 0xBA07E-0xBA08C | 0xFE578(0,rxinfo[6]) != 0 | module table | log 0x8A5 |
| R2 | 0xBA092-0xBA09A | 0x914CC(frame,module,host-list) == 0 | dispatcher (see 4) | log 0x822 |
| **G8** | 0xBA110-0xBA118 | len+0x30+0xC <= 0x680 | length | log 0x497, band+0xCC5++ |
| **G7** | 0xBA0FC/0xBA108/0xBA134 | 0xBC524(rxinfo[6]) != 0 | module id -> destination stamp | log 0x49F |
| build/post | 0xBA144-0xBA17A | g1 id13 build, MPDU copy 0x4BDCE, 0x102760 | - | log 0x4B3 |

**G7 is a module-id validity gate, not a forward flag** ([V]; see 1). Its
returned 3-byte stamp {*p, p[1], p[2]} is written into the host header as
hdr[3]=p[0], hdr[2]=p[1], destination nibble hdr[1]>>4=p[2] (0xBA15C-0xBA172),
i.e. the "wire constants at 0xBA14A/0xBA150" the earlier lane reported.

---

## 3. The SPLIT - the only per-frame host/local decision [V]

0xB9CFE  ldrb  r2,[r5,#8]        ; rxinfo[8] hi nibble = class (from node+0x1F)
0xB9D04  cmp   r3,#0x10          ; class == 1 required
0xB9D16  ldrh.w r3,[r5,#0x15]    ; rxinfo[0x15] = raw u16 at node+0x2A
0xB9D1A  and   r3,r3,#0xC        ; route = bits 2-3
0xB9D1E  cmp   r3,#8
0xB9D20  bne.w 0xB9EAA           ; route != 8 -> host delivery
                                 ; route == 8 -> fall through to 0xB9D24

The route-8 branch (0xB9D24-0xB9E9C):

| step | CA | condition | failure |
| --- | --- | --- | --- |
| rxinfo refetch | 0xB9D26 | non-NULL | log 0x6E5 |
| Gmgmt#2 | 0xB9D3C-0xB9D44 | class == 1 again | log 0x6ED, ret 0x8B2D |
| **D2** | 0xB9D32/0xB9D4E-0xB9D54 | rxinfo[0x15]&0x70 == 0x40 | log 0x6FC, ret 0x8B2D (silent, no counter) |
| user index | 0xB9D72-0xB9D96 | 0x961AE(rxinfo[6]), 0xD6A1E(u16 rxinfo[0x13]) | log 0x68E |
| **address** | 0xB9DA8/0xBD6B8 (also 0xB9E4C) | 6-byte address from MPDU or node+6..0xB | log 0x609 |
| **SA lookup** | 0xB9DE6/0x1028F4(module,addr,6,&id) | station-table hit | - |
| user object | 0xB9DFC/0xD6A1E(id) | object != 0 | - |
| report A | 0xB9E5A/0xBD738(...,7) | module[4]==2, object[0x3D]!=3 | **g1 id 0x14** |
| report B | 0xB9E7E/0xBD738(...,6) | object == 0 | **g1 id 0x15** |
| post | 0xBD8A6/0x102760 | - | log 0x270/0x32e/0x33f |

**What the firmware does with a route-8 frame:** it treats it as a *station-state
violation* and asks the host to send a disassoc/deauth frame to the frame's
**transmitter**:

* payload of the built message = 10 B: {reason, 0, id, 0, SA[6]} where the id is
  0x14 (arg 7 -> disassoc) or 0x15 (arg 6 -> deauth) and the SA is selected from
  the MPDU by the FC ToDS/FromDS bits (0x8CFF8: no-DS -> MPDU+0xA addr2, FromDS
  -> MPDU+0x10 addr3, WDS -> MPDU+0x18 addr4; 0x8CFF8 refuses a multicast SA).
  Reasons 6 and 7 are exactly the 802.11 "Class 2 frame from nonauthenticated
  STA" / "Class 3 frame from nonassociated STA" codes [V instruction fact; I
  semantic read].
* the vendor driver's host dispatch table maps **group1 id 0x14 and 0x15 to
  hmac_mgmt_send_disasoc_deauth_event** (module symbol 0x5a5bc; the handler
  sends the deauth when the D2H id is 0x15, else the disassoc). [V*: committed
  lane table wifi-vendor-mlme/evidence/d2h-tables.txt entries [14]/[15]].

So a route-8 frame is **reported to the host only as a deauth/disassoc request,
and only if D2 == 0x40**; no g1 id13 is ever built for it. This is the exact
structural reason "the auth is never delivered".

---

## 4. The host route after the SPLIT - 0x914CC is a dispatcher, not an enqueue

The prior lane's model ("0x914CC enqueues the frame into the host list") is
incomplete. FUN_000914CC(frame, module, host_list) (0x914CC-0x9198C) is a full
per-frame dispatcher; the drain loop only sees frames whose internal delivery
flag (stack byte at sp+0x19) is still 1 at the end, where the frame is appended
by 0x102662 (0x9196A):

* **management frames** ((MPDU[0]&0xC)==0 at 0x918E6) go through the VAP
  mgmt-subtype bitmap at [module+0x188] (0x918EC; this is the key-0x02EA
  filter). A set filter bit only sets an rxinfo[5] bit5 marker
  (0x918FE-0x91904) - it does **not** gate delivery, matching round 246's
  filter-on/off null result [V + V*].
* then FUN_0008F77C(band, module, frame, &deliver_flag) - the received-management
  processor (section 5);
* **control/data frames** take the other branch (0x9152E): it resolves the
  MAC-stamped user id u16[rxinfo+0x13] through 0xD6A1E, compares a selected
  frame address with **memcmp against [module+0x190]** (0x91600 load,
  0x91604 blx 0x1035A8, 6-byte ARM memcmp) - the Lead's suspected VAP-object
  MAC - then does the SA station lookup (0x9162C -> 0x1028F4) and either feeds
  the internal user path, builds a g1 id0x15 report (0x91728), or calls
  0x101D56 (a frame-forward path, see 10);
* a user object found for rxinfo[0x13] diverts the frame to per-user callbacks
  ([module+0x33C]/[module+0x340]) and clears the host-delivery flag
  (0x9153E-0x91568).

**Consequence:** even when the SPLIT sends the frame to the host route, two
further per-frame filters can stop the g1 id13: (a) a control/data DA mismatch
against [module+0x190] (0x91608-0x9160A -> free, no host message), (b) the
management processor 0x8F77C clearing the delivery flag. The mgmt frame type
(probe-request vs auth) selects different code inside (b) - see section 5.

---

## 5. The AUTH-specific block in FUN_0008F77C - chip+0x501 bit1 (802.11k switch) [V]

This is the cross-feed target from TrackC-1, now decoded end-to-end.

### 5.1 The gate object and the bit

* FUN_000581C8(0) (0x581C8) is a wrapper: bl 0x943AC then return it (0x581CC).
  FUN_000943AC(0) loads the literal DAT_000943C8 = **0x170E28** = the chip
  instance (0x170E08 + 0x20). So [FUN_000581C8()+0x501] = u8[0x171329] (host
  phys **0x40829329** under the CA+0x406B8000 window). [V]
* The reader in the RX path is at 0x8F800 (ldrb.w r3,[r3,#0x501]) followed by
  0x8F804 (lsls r2,r3,#0x1e) and 0x8F806 (bpl 0x8F82E): **bit1 set -> take the
  auth-specialised block; bit1 clear -> straight to the general path.** [V]
* **bit1 is host-settable**: the H2D config-event handler table (base literal
  0x10C23C loaded at CA 0x43E18, 8-byte {handler,key} entries) has the entry
  {handler 0x84A45, key 0x02C2} at 0x10C8D8/0x10C8DC. The worker 0x84A44 does
  chip = 0x581C8(0) (0x84A5E), then read-modify-writes u8[chip+0x501] with
  bfi r3,body[0],#1,#1 (0x84A78, 0x84A80, 0x84A84). So **H2D g0 id1 config event
  key 0x02C2 with body[0]&1 sets or clears this gate**. [V]
* **What key 0x02C2 is in the stock driver:** hmac_config_set_11k_switch (vendor
  module 0xcf5cc) sends hmac_config_send_event(vap, 0x2c2, len, body) with
  body[0] = 11k_enable & 1; the WAL debug path wal_hipriv_set_11k_switch
  (0x146294) also posts {key=0x2C2, len=1, enable}. Prior lane wifi-vendor-cmds
  lists 0x02C2 as the 11k switch in the stock's steady-state key set [V*]. [V]
* **Boot default is bit1 = 1**: the chip init sweep at 0x48628-0x48646 does
  ldrb r3,[r5,#0x501]; bfi r3,r4,#0,#1; orr r3,#2; strb r3,[r5,#0x501], i.e.
  bit0 := 0, bit1 := 1. So the auth block is **active on a stock boot** unless
  the host posts 0x02C2 with 0. [V]
* bit0 of the same byte is written by the worker for H2D key **0x011F**
  ({handler 0x43321, key 0x011F} at 0x10C338/0x10C33C; worker 0x43320 sets bit0
  = body[0]&1 and [band+0xEC3] = body[1]). No RX-path reader of bit0 was found;
  only bit1 matters here. [V]

### 5.2 What the block does (instruction-level)

0x8F808  MPDU = 0x40CCE(frame); rxinfo = 0x40CBA(frame)
0x8F818  r0 = u16[rxinfo+0x13]; bl 0xD6A1E        ; user object by MAC user id
0x8F822  MPDU != 0 -> 0x8F874
0x8F874  ldrb r3,[MPDU]; and #0xF0; cmp #0xB0      ; only 802.11 authentication
0x8F87E  ldrh r3,[rxinfo+0x11]; cmp #0x1D          ; len <= 0x1D -> return 0
0x8F888..0x8F958                                    ; read snapshot: u32 ts at
   band+0x1AC4, u16 at +0x1AC8, 6-byte SA at +0x1ACA..+0x1ACF, u16 at +0x1AD0,
   then update the snapshot from the frame's MPDU+0xA/seq/duration
0x8F966  if (now - prev_ts) > 0x1387 (4999) -> 0x8F9BA
0x8F96A.. if seq != prev_seq, or memcmp(prev_SA, MPDU+0xA, 6) != 0
   (0x8F982 blx 0x1035A8), or dur != prev_dur -> 0x8F9BA
0x8F994  *deliver_flag = 0 ; free frame ; log 0x746 ; return 0   <- DUPLICATE DROP
0x8F9BA  if (user_object == 0) or (rxinfo[6] != user[0x1D]) -> general path
0x8F9CC.. rate limiter per user object: window user+0x244 (0x1387 units),
   user+0x204 / user+0x25F state, threshold from the module record at
   [module+0x190]+0x10/0x14 and the per-VAP multiplier at module+0xA68
0x8FA16  *deliver_flag = 0 ; log ; free frame ; return 0          <- RATE DROP
   (log ids 0x6E7, 0x6F5, 0x70C, 0x746)
else     -> 0x8F82E general management processing (delivery flag untouched)

So: **with chip+0x501 bit1 = 1 (the boot default), an AUTH frame that matches a
live user object (MAC-stamped user id rxinfo[0x13] resolving through 0xD6A1E,
module id matching user[0x1D]) is subject to duplicate suppression (identical
SA+seq+duration within 5000 units) and a per-user auth rate limit. If either
fires, the frame is freed and never appended to the host list - no g1 id13.**
Probe-requests (FC 0x40) never enter this block: the FC check at 0x8F87A sends
them to the general path. This is a **frame-type-asymmetric, host-controllable
drop** and therefore a prime candidate for the auth-vs-probe asymmetry *if* the
auth makes it past the SPLIT. [V instructions; [I] causal relevance to the bench -
needs the read-only probe in section 9].

---

## 6. Every load of a frame address / user id in the CPU0 RX path, and the state compared

Census method: full-image Thumb sweep, (a) all callers of 0x40CCE (the MPDU
resolver) and the stores within 14 instructions after each call, (b) all #0x501
and #0x190 accesses, (c) all address-selecting code in the RX functions. Result:

| # | site | address read | compared against | purpose |
| --- | --- | --- | --- | --- |
| 1 | 0xBD6B8 -> 0x8CFF8 | MPDU+0xA / +0x10 / +0x18 = **SA** (FC ToDS/FromDS) | module station table (0x1028F4) + chip user table (0xD6A1E) | route-8 deauth/disassoc report only |
| 2 | 0xBD6B8 other branch | node+6..+0xB (6 bytes) | same | route-8 report when rxinfo[9]&0x3C == 0 |
| 3 | 0x914CC control/data | DA (MPDU+4 or +0x10 by ToDS) | memcmp vs **[module+0x190]** (0x91600/0x91604) | control/data dispatch |
| 4 | 0x914CC | SA = MPDU+0xA | module station table (0x1028F4 at 0x9162C) | user lookup / report |
| 5 | 0x8F77C auth block | SA = MPDU+0xA | last-auth snapshot band+0x1ACA..0x1ACF (memcmp at 0x8F982) | auth duplicate suppression |
| 6 | 0x8F77C + 0x914CC | u16 rxinfo[0x13] (MAC 12-bit **user id**) | chip user table (0xD6A1E = 0x94728: size chip+0x6E8, stride +0x6EC, base +0x6FC) | per-user routing/rate |
| 7 | 0x101D56 (from 0x914CC at 0x91766 and from the builder at 0xB9A80) | MPDU FC + MPDU+4/+0xA/+0x10 | - | frame-relay/forward path (semantics [U], see limits) |

**Decisive negative:** no site compares an address to decide host vs local
delivery. The SPLIT decision (0xB9D1E) reads only MAC descriptor bits; Gclass /
Gmgmt read only the MAC class byte; G7 reads the builder-written module index.
The CPU0 firmware is a **consumer** of the MAC's classification, with exactly two
address-comparison layers *after* the route decision (the local report's SA lookup
and the host dispatcher's user/DA resolution). [V]

Store census for the received-frame descriptor bytes: after every call to
0x40CCE in the whole image, exactly one store writes a raw descriptor byte
(0xB2DCC, the class re-stamp in 0xB2CF4); no CPU0 code writes node+0x2A
(route/D2) or node+0x2C (user id) on any path. **The route/D2/user-id fields are
MAC-stamped.** [V]

---

## 7. Broadcast probe vs unicast AUTH - what differs, what is proven

[V] The SPLIT is the only CPU0-side discriminator, and it reads MAC bits.
Delivered probes therefore had class 1 and route != 8; a non-delivered auth must
have had either (a) route == 8 at the SPLIT, (b) never reached the builder, or
(c) route != 8 but was diverted in 0x914CC/0x8F77C (sections 4/5). CPU0 code can
only implement (c); (a)/(b) are MAC-side.

Bench data available [V*]:

* rounds 228/231/245/246: broadcast probe requests are delivered
  (mgmt RX delivered, subtype 0x04, rssi -28..-38) while the client's unicast
  auth never is; the 0x02EA mgmt filter on/off is identical (round 246).
* PD9 (2026-11-28): the client's frames reached the SMAC/CPU0 counters
  (P24 = 0x0b0b = band+0xCC0/0xCC1 = 11/11) yet all delivery-route counters
  stayed 0 and no g1 id13 was seen - in that boot **every client frame was
  split-8**, i.e. the route stamp is a boot/config state, not a pure frame-type
  function. That is a warning against assuming probes and auth always differ at
  the SPLIT.

[I] The plausible frame-intrinsic difference an 802.11 MAC would use is the
DA/BSSID: probe-request = broadcast DA / broadcast-or-AP BSSID; auth = unicast
DA = the AP MAC (and BSSID = the AP MAC). If the MAC tags frames addressed to the
AP's own MAC with route=8 ("firmware-local" = violation/report path), a unicast
auth is diverted once the AP's user/MAC state is programmed, while broadcast
probes are not. The state that would make a unicast frame host-route instead is
the MAC's per-VAP RX configuration (Track A: the g0 id1 0x0069/0x0073 messages ->
0xF4EF4 16-entry RX-mode rewrite, wifi-vendor-assoc lane). Nothing in the CPU0
firmware can change the stamp. **[U]** - the live route/D2 value of a client auth
has never been read; section 9 gives the cheapest read-only way.

---

## 8. SMAC -> CPU0 handoff, and what marks a frame "for CPU0 to forward"

[V] SMAC 2g RX-complete ISR at ITCM 0x2A98 (CA 0x11A65C):

1. scans the 8 per-user slots of SMAC DTCM (0x129A8, stride 0x6C, cursor
   u8[0x129A8+0x8F0]) for u8[slot+0x525] == 1; if none, it falls back to slot 8
   and continues anyway (**it never drops an admitted frame**);
2. invokes the per-user callback from the table at 0x129A8+0xCCC indexed by
   u8[bandctx+0xED] (slot 0 = the ACK/BA response builder);
3. ack's the MAC source ([[bandctx+0xE4]+0x1C] = 8, 0x11A6FE-0x11A70A);
4. tail-calls the SMAC queue-insert at ITCM 0x1D4 (CA 0x117D98) with the per-slot
   pointer, posting a completion.

[V] CPU0's own IRQ handler (band0 IRQ 49 / band1 IRQ 55) 0xB53A4:
status gate -> band+0xCC0++ -> dequeue the completion (0xB084C from band+0x348) ->
0xB0C88 device-address translation -> unlink/re-arm the PPDU descriptor (0xB2BD8,
0xB52F0 at 0xB5458) -> allocate the 20-byte internal message and fill
hdr[0]=group 2, hdr[6..7]=3, hdr[0xC]=frame chain, hdr[0x14]=band object,
hdr[0x1D]=0 -> post via 0x102760 (0xB5492).

**Hand-off marker:** there is none on the SMAC side - every hardware-admitted
frame produces a completion; the CPU0 dispatcher then builds the internal g2/id3,
and the consumer chain (0xBBC9C -> 0xBA1C8 -> 0xB9780) decides. "Forward to host"
is not a flag in the SMAC payload: it is the outcome of the MAC-stamped
class/route gates plus the host-route dispatcher. The only SMAC-side gate that can
suppress a frame is the hardware address filter upstream (SMAC image: no address
comparator [V*] wifi-smac-rev), and the SMAC ACK path (per-link+0x115 == 1)
explains "no ACK", not delivery. [V/V*]

---

## 9. What this changes for the bench

1. **No host message can flip the SPLIT.** The route/D2 word is MAC-stamped and
   has no CPU0 writer. A host-only fix must change the MAC's RX classification
   (Track A's per-VAP RX-mode/state messages), or the *effect* of route 8.
2. **New host-reachable lever found: chip+0x501 bit1 (11k switch), settable by
   H2D config event key 0x02C2.** With bit1 = 1 (boot default), auth frames that
   match a live user object are subject to duplicate suppression and a per-user
   auth rate limit in 0x8F77C, and are dropped **without a host message**.
   The fail-closed experiment is: (a) read 0x40829329 (expect 0x02 on a stock
   boot); (b) as a *driver param* b2_auth_gate_11k=0 post g0 id1 key 0x02C2 body
   {0x00} once after AP start, read back 0x00; (c) re-run the pinned auth burst.
   PASS = the auth subtype 0x0b appears in mgmt RX delivered / g1 id13. This is
   *not* a stock-parity change (the vendor also sends 0x02C2 in steady state), so
   keep it default-off and treat a PASS as "this gate was involved", then
   reconcile with Track A.
3. **Cheapest decisive read-only probe (no firmware change, one attended boot):**
   after the auth burst, read the band0 object 0x174BF0 last-auth snapshot:
   +0x1AC4 u32 timestamp = host phys **0x4082E6B4**, +0x1AC8 u16 =
   **0x4082E6B8**, +0x1ACA..0x1ACF SA = **0x4082E6BA**, +0x1AD0 u16 =
   **0x4082E6C0**; and chip+0x501 = **0x40829329**. Interpretation:
   * snapshot SA == the client MAC and timestamp recent -> the AUTH frames
     **reached the host-route management processor** (they passed the SPLIT and
     Gmgmt) and were dropped by the 0x8F77C auth block / rate limiter or later;
   * snapshot unchanged/zero -> the auth never reached the host route (SPLIT
     route-8 or never built) -> the MAC stamp is the cause and Track A owns it.
   This splits the frontier in one read pass.
4. **A fail-closed firmware witness (if the probe is inconclusive):** patch the
   SPLIT branch site 0xB9D20 with a counting cave (PD11 style: route x D2 x
   FC-subtype counters in the zero gap, plus a copy of the raw u16 at node+0x2A
   for FC 0xB0/0x40), unarmed-equivalent behaviour, read the counters around the
   auth burst. Do not fire without the Lead's gate.

---

## 10. Limits / what remains [U]

* **[U] Live route/D2/class values of an AUTH frame.** Never observed. The probe
  in section 9.3 is the cheapest resolver; the stamp semantics (which MAC
  classification produces route 8 / D2 0x40) are hardware-defined and not
  encoded in either firmware image.
* **[U] FUN_00101D56** (called per received frame at 0xB9A80, and from 0x914CC at
  0x91766): it reads the MPDU FC and (in branches) MPDU+4/+0xA/+0x10, stages a
  frame copy in the 0x170E08-based context and submits it via 0x41B28/0x41C64.
  It is not the g1 id13 builder (that is the drain loop) and it is not gated by
  the SPLIT; its host-visibility is not decoded here. A candidate alternate frame
  path, flagged for a follow-up lane.
* **[U] The exact condition that makes the MAC stamp route 8 for a unicast auth**
  while stamping route 0 for broadcast probes (and why the PD9 boot stamped
  everything 8). The CPU0 side is exonerated; the answer lies in the MAC RX
  classification state (chain pairs / mode words / per-VAP RX-mode table /
  user-table entries).
* **[U] 0x8F77C is ~8 KB** and only its AUTH block is fully decoded here. Other
  branches containing address compares (memcmp against module+0x494, per the
  dump) are un-decoded and could hold another mgmt drop. Flagged for the next
  lane.
* **[U] SMAC per-user slot offsets:** this lane read the 2g ISR flag at
  slot+0x525 (0x11A696); the committed wifi-smac-rev summary says 0x8F5/2g.
  Direct read wins for the KAT but the discrepancy is flagged for the smac lane
  to reconcile (not load-bearing for the delivery answer).
* No router contact, no build, no fire was performed in this lane.

---

## 11. Corrections to prior lanes (explicit)

1. wifi-rx-mac-delivery / wifi-rx-crx-gating: **info[+6] is not the forward
   flag** - it is the module/destination index, written by the builder at
   0xB9BDA/0xB9F8C; G7 (0xBA134) validates a destination-stamp lookup, not
   "flag != 0". The actual forward flag is node+0x1D bit6 at 0xB9816. (Same
   correction as C1's cross-feed; independently re-derived here.)
2. wifi-rx-post-class / wifi-vendor-assoc: "the builder contains no condition that
   could admit a frame" is right for *admission*, but the builder **does** contain
   the host/local routing decision (the SPLIT), so "no firmware gate can drop the
   auth" is too strong: the route-8 branch and the D2 gate are deterministic
   firmware drops after a MAC stamp.
3. wifi-rx-post-class: 0x914CC is not a host-list enqueue; it is a per-frame
   dispatcher (user-id resolution, DA-vs-module+0x190, SA station lookup, mgmt
   filter, 0x8F77C auth block) that only conditionally appends to the host list
   at 0x9196A.
4. wifi-smac-rev 2g slot-flag offset (+0x8F5 vs +0x525 here) - see 10.

---

## 12. Regeneration

    cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
    P=.provision-venv/bin/python
    # every claim in this report (pins, literals, mnemonics, derived offsets):
    $P opensource/docs/incoming/wifi-emission-control/next/trackB/tools/b2_rx_classify.py --selftest
    # raw disassembly used while decoding (pin: CA = file offset + 0x40000, Thumb;
    # the helper /tmp/b2/fw.py is a 10-line capstone wrapper - recreate if absent):
    $P - <<'EOF'
    import sys; sys.path.insert(0,'/tmp/b2')
    from fw import dis
    print(dis(0xB9780, 0xBA4A4))   # builder + drain loop
    print(dis(0xBBC9C, 0xBBD80))   # g2/id3 consumer
    print(dis(0xBA1C8, 0xBA4A4))   # per-frame datapath
    print(dis(0x914CC, 0x9198C))   # host-route dispatcher
    print(dis(0x8F77C, 0x8FB20))   # mgmt processor (auth block)
    print(dis(0x84A44, 0x84AA0))   # H2D key 0x02C2 worker
    EOF
    # decompiler views (line pointers into the committed dumps):
    grep -n '===== FUN_000b9780\|===== FUN_0008f77c\|===== FUN_000914cc\|===== FUN_000bd738' \
      /home/shibbityshwab/fwruntime/dump.c
    # vendor host-table cross-reference (ids 0x14/0x15):
    sed -n '1,35p' opensource/docs/incoming/wifi-vendor-mlme/evidence/d2h-tables.txt
    # vendor key 0x02C2 sender:
    grep -n 'hmac_config_set_11k_switch' /home/shibbityshwab/vendorassoc/ko25-dump.c
