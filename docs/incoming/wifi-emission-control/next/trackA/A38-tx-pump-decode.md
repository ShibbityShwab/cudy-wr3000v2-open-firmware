# A38 - the AP TX pump is dead, and the host never sends the vendor TX-schedule handshake: where the data-class fetch actually stops

**Lane:** wifi-emission-control (bench reversal, track A), task A38 - **Phase-8 decoder for the
TX PUMP / queue-key bind wall**, after the A37 fire confirmed the per-STA TX context is now built
on hardware but the firmware still never consumes the user-1 ring.
**Host-only, read-only:** no router/SSH/fire/device contact, no driver-tree or fire-script edits,
no commit. This file is the only write.
**Date:** 2026-12-05 (capture: round292-a37, attended fire; cross-boot data from round290-a33,
round291-a35; pinned firmware and vendor 2.4.15 host module).
**Markers:** [V] = verified against a named file/command/artifact this session (path/CA given);
[V*] = device-measured in an earlier attended lane and cited in the project reports;
[I] = inference; [U] = unknown (fail-closed, not guessed).

---

## 0. Answer in one paragraph

**A. The A37 class control is invalid as a data-fetch probe - not because it was pre-association
(it was post-association this time) but because the whole A33/A35/A37 host line never sends the
vendor's per-VAP TX-schedule handshake, so no DP-ring entry of any class or user can be requested;
on top of that the user-0 broadcast pair is structurally unfetchable after association (the
per-user SMAC bind deterministically picks the highest allocated user = 1, the STA peer's pending
bit is clear, and the fire's multi-user descriptor field is invalid 0xffffffff [I that it is the
pump's VAP multi-user object]).** B. The firmware AP TX pump
FUN_00061F1C that A36 made the centre of the chain is **dead code in the pinned image**: its
callback slot [vap+0xCA4] is stored at CA 0x48960 and cleared at CA 0x86E24 but **read nowhere**
(the function literal 0x0006279D occurs exactly once - the install). C. The real host-to-firmware
data-TX handshake is a pair of H2D **group-0 messages**: **id 0x23** (CA 0x8D4BC) sets the VAP
schedule state (`vap+0xDF0` enable, `vap+0xDF1` request count) and **id 0x22** (CA 0x8F668)
runs the per-VAP scheduler **FUN_0008F120**, which builds the HAL per-(user,TID) request
(FUN_000B80D8), evaluates the exact gate A36 decoded (`(req+0x22 & 0x3f80) != 0` - the A37
per-STA context) and submits it to the SMAC (FUN_000B7474 + FUN_000B89C4). The vendor host sends
both (hmac_cfg_tx_sched_switch 0x1B8B0 -> g0 id 0x23; hmac_tx_schedule_notify 0x1B4CC -> 0x1ADC0
-> g0 id 0x22) after each ring push / TX completion; **our line sends neither** (A37
`h2d_status`: `frames_sent=3` = ctx_create + txq_sync72 + txq_addr only; driver-tree grep for
g0 id 0x22/0x23 senders: 0). A37's per-STA context install (nrates 0x0C, 10 posts, 0 refused) was
**necessary but unused**: the HAL builder that reads it is never invoked. The minimal fix is
therefore driver-only and default-off: send the decoded g0 id 0x23 + id 0x22 handshake behind a
new `data_tx_kick` parameter after the first user-keyed DP-ring post, then fire once on the A37
line.

---

## 1. Fire identity and capture manifest (round292-a37)

| item | value | evidence |
| --- | --- | --- |
| wave dir | `build/linux-kbuild/waves/round292-a37/` (box-out.log 47,240 B, fire.log 11,018 B, a28/ post-run pack, a33-early/ boot snapshots, supplicant.log) | file listing |
| module (fired, stripped) | deploy `3d9b0a6a1eb70a74fdbdd303dc0e224dc75104fb9c8f13525cb161551ccc2af5`, 581,428 B, 101 params | fire.log:3,19-21; a28/identity.txt |
| firmware | FIRMWARE.F1b.bin `bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4` (base PD4 `cfe24bfb...`; 30-byte F1b deposit patch only) | fire.log:20; build/fw-staged/FIRMWARE.F1b.bin.manifest.txt |
| wrapper / rung (executed) | wrapper `dd207604825e7f1783fdcecd552c8d2be9b7d4e6d8b4f5ac02d267a2a1dade86` (assoc-final-fire-lineA.sh); rung `9a8ee30bd6ffb53b1cfae1c2fcb3a048593e0f174c5364981f2a8c4da4d56a59` (lineA-box.sh) | fire.log:1-2,18 |
| intent (subset) | `ap_mlme=1 ap_mlme_assoc_fix=1 ap_mlme_notify_late=1 ap_mlme_user_cfg=1 data_tx=1 data_tx_peer=1 data_tx_ap_gate=1 data_tx_recover=1 data_tx_timeout_ms=2000 data_tx_user=1` | a28/identity.txt; box-out.log params |
| gate result | A28 identity gates PASS; F1b image gate PASS; AP_START=OK; client ASSOCIATED at poll1; assoc_rsp_tx=2; no on-air capture (box-side only) | fire.log:19-21,81-99 |
| H2 witness | `authuser id=1 nrates=0x0c` (true user+0x29 cell) after assoc; `ap-mlme wire ... user_cfg=10 ... host=1`, `cfg_refused=0` | a28/cfg80211_status.txt; box-out.log:87-102 |
| TX result | `u1t0=ok{0x837e1000, wptr=0x00000004, rptr=0x00000000}`; `posts=4 completed=0 ... eapol tx=0 msg1=0`; client EAPOL-Key RX = 0, connected = 0 | a28/dp_tx_status.txt; a28/data_tx_status.txt; fire.log:107-109 |
| class control | post-association (assoc 43.977 s, poll 50.895 s): type 1 then type 4 on user 0, `verdict=POST-ONLY pending=2 table={0x841b7000,2,0}` | box-out.log:90-94; a28/dmesg.txt:27,305; a28/dp_tx_status.txt |
| H2D state | `frames_sent=3 txq_sent=1 ctx_sent=1 ... txq_addr_sent=1` - exactly the accepted-line pre-data handshake | a28/h2d_status.txt; box-out.log "C2/H2D send path" |
| driver tree read | `/home/shibbityshwab/stockparity/tree` (read-only; current tree has the A37 patch 0017-R1: hi5622_ap_mlme.c, hi5622_dp_txrx.c) | sha256/lib listing |
| pinned firmware | `/home/shibbityshwab/firmware-rescue/FIRMWARE.bin` sha256 `7fc87e20...`; CA = file offset + 0x40000; decompiler dump `/home/shibbityshwab/fwruntime/dump.c` | TOOLING.md; sha256sum |
| vendor host module | `/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko` (2.4.15, md5 `1745ef77...`, unstripped) | md5sum |

**Rung-verdict caveat [V]:** the A37 rung printed `A37 RESULT: INVALID - the five config posts did
not all succeed (cfg_posts=10 cfg_refused=0)`. That is a **rung-rule artifact**, not a failed
install: `cfg_posts=10` = two association exchanges x five keys (`assoc_rsp_tx=2`,
dmesg:27 "re-assoc"), and `cfg_refused=0` means every post succeeded. The H2 witness line
(`nrates=0x0c`) is the direct install proof. The A38 fire should fix the rule to
`cfg_posts % 5 == 0 && cfg_refused == 0`.

---

## 2. Part 1 - control-instrument re-validation [V]

### 2.1 What `dp_tx_frame` submits (source read, current tree)

Read in `/home/shibbityshwab/stockparity/tree/hi5622_dp_txrx.c`: `dptx_build_frame()` line 477,
`hi5622_dp_tx_frame_store()` line 521, `dptx_table_publish_user()` line 445, the TXQ publish at
line 643-653; helper layout in `dp_txrx.h` sec. 7 (lines 258-291) and `dp_txrx.c`
`dp_txrx_txq_publish()` line 545.

| writable value | built frame | 802.11 class | ring target | length |
| --- | --- | --- | --- | --- |
| 1 | probe request (mgmt), DA=ff:ff:ff:ff:ff:ff | vap 1 / tid 0 / hdr_flag 1 / path 0 | user 0 / TID 0 | 32 B |
| 2 | null-data, broadcast DA | vap 2 / tid 0 / hdr 0 | user 0 / TID 0 | 24 B |
| 3 | QoS-null, broadcast DA | vap 2 / tid 0 / hdr 0 | user 0 / TID 0 | 26 B |
| 4 | broadcast ARP (QoS data, LLC/SNAP 0x0806) | vap 2 / tid 0 / hdr 0 | user 0 / TID 0 | 60 B |

The instrument hard-codes `DP_TXRX_TX_USER_DEFAULT = 0` (dp_txrx.h:97; used at
hi5622_dp_txrx.c:434,469,645,2024,2026) - it cannot address the bound STA user at all. Its entry
(`{buf_devva, ctl}`) and 12-byte device-RAM cell publish are the same encoding/publish path as
the data lane (`hdtx_send()` -> `hi5622_dp_tx_data_post_user()` -> `dptx_data_post_user()`, lines
384/2028/1886), so the instrument is a **valid submission probe** but only for user 0 / broadcast.

### 2.2 What the firmware can do with it - three independent structural blocks

1. **No host-reachable request is ever built for any DP-ring entry on this line** (the A38 decode,
   section 3.6): the per-VAP scheduler FUN_0008F120 is only reachable from the H2D g0 id 0x22
   handler (and a couple of internal firmware paths); our line sends no g0 id 0x22/0x23 at all
   (a28/h2d_status.txt: `frames_sent=3`). Without a HAL request the SMAC never walks the ring, so
   *both* classes and *both* users stay frozen. This alone makes the A37 POST-ONLY uninformative
   about class encoding (H3) - exactly like the A35 pre-association run, but for a different reason.
2. **The user-0 entry is not the bound user after association [V].** FUN_0008D19C (the per-user
   SMAC bind, CA 0x8D19C) scans the authuser allocation bitmap and binds the **highest allocated
   user**. The A37 read pack measures `authuser bitmap[0]=0x00000003` (ids 0 and 1 allocated) ->
   user 1 is the bound user; user 0 can never be in the bound window while the STA exists.
3. **The user-0 broadcast path has no valid multi-user object [V fire / I attribution].** A37
   `smac_gate` measures the band multi-user descriptor `musr=0xffffffff` (probe source
   `hi5622_cfg80211.c:2290`, firmware RAM CA 0x0013AA0+0xD0) with `musr+0x224=0x70801a03`; the
   pump's broadcast/multicast request path begins `FUN_000d6a1e(vap+0xacc)` which returns 0 for an
   invalid id (log 0x2a5). The probe field is not the VAP+0xacc word that A36 decoded, so the
   attribution is [I], but the pump's multi-user branch also requires `vap[0x4f7]==0` /
   `vap[0x4a8]!=0` / `vap[0x4f6]!=0`, none of which the line can set without the schedule
   handshake - even the dead pump could not have requested a broadcast entry on this boot.
4. Secondary: the STA peer's pending byte is measured `peer[0x204]=0x12` (bit 0x80 **clear**,
   a28/rx_attrib.txt id=1). The pump's per-peer loop (FUN_00061F1C, section 3.1) would skip the
   peer anyway; that bit is only set by the firmware's own frame-forwarding enqueue paths
   (CA 0x8F77C line 40651, CA 0x91BB4 line 41649), never by host ring posts.

### 2.3 Verdict and the valid control

**Verdict: the class-control instrument is structurally valid as a submission probe (same
entry/publish path as `hdtx_send`) but INVALID as a fetch discriminator on the A33/A35/A37 line,
and the A37 post-association invocation is additionally unusable because it targets user 0 /
broadcast.** Its POST-ONLY(`pending=2`) result must not be used to rank H3. A same-boot class A/B
cannot be built with the current instrument because it cannot post on the bound user-1 ring.

**Valid control (for the fix fire and afterwards):**

* Primary: the **unicast EAPOL msg1 post on user 1** is the only control that exercises the
  destination user's ring + the per-STA context; it is already the fire's PASS-STEP read
  (completed>=1, eapol tx>=1, msg1>=1, client EAPOL-Key RX). No extra instrument is needed.
* Class A/B (H3), only after the schedule handshake exists: add a read-only-effect driver
  instrument that posts **both classes on the bound user's ring in the same boot** - e.g. a
  `dp_tx_frame` variant that selects `t->tx_user` and a mgmt-class entry (`vap 1 / hdr 1`) next to
  the data-class (`vap 2 / hdr 0`) entry - then interpret the u1 cell FIFO exactly as A36 section
  2.6 proposed (wptr0+2 both fetched; +1 mgmt-only -> H3; +0 neither -> trigger/bind wall).
  Posting *two classes on user 0* is not a valid substitute.
* A second EAPOL-class frame after the context install (`data_tx_probe`) is a useful
  same-class repeat but cannot separate H3.

---

## 3. Part 2 - the pump, the bind and the submit path, decoded

All firmware addresses below are CA (file offset + 0x40000) of FIRMWARE.bin sha `7fc87e20...`;
raw instructions were produced with
`build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump -D -b binary -m arm -M force-thumb
--adjust-vma=0x40000 --start-address=<CA> --stop-address=<CA+len> FIRMWARE.bin` and cross-checked
against `/home/shibbityshwab/fwruntime/dump.c`. The F1b patch touches only CA 0x0C66B4 /
0x0C676E / 0x1083A0 (D2H deposit loop + cave), so this decode applies to the fired F1b image.

### 3.1 The AP TX pump FUN_00061F1C is real code - but it is never invoked

A36 decoded FUN_00061F1C (CA 0x61F1C, called only by FUN_0006279C CA 0x6279C) as the AP downlink
pump. Re-reading it confirms the shape:

* entry checks: band object +0x1a00 non-null, VAP exists, `vap[0xe]` in {1,2};
* a VAP queue-lock + `FUN_0008d19c(chip)` per-user bind (section 3.4);
* peer-list walk `vap+0x17c`, **only peers with `peer[0x204] & 0x80`**: for each TID it reads the
  host TXQ count via FUN_0008D338 and calls only `FUN_000a48ac` (the VAP pending bitmap) - **the
  pump does not build/submit any per-peer request itself**;
* for the VAP multi-user object (`vap+0xacc`) it drains class-5 frames (FUN_000c159c) and, if
  `vap[0x4f7]==0 && vap[0x4a8]!=0 && vap[0x4f6]!=0`, builds one descriptor `{user,tid,count>1}`
  and calls **FUN_0008DB28** (the SMAC data request). On our boot the fire's multi-user
  descriptor field reads 0xffffffff (a28/smac_gate.txt `musr=0xffffffff`; [I] that it is the
  VAP's multi-user object) and `FUN_000d6a1e(vap+0xacc)` returns 0 for an invalid user id -> this
  branch cannot run on our boot.

**Dead-slot proof [V]:** FUN_0006279C is installed only as the VAP callback
`*(code**)(vap+0xca4)` at CA 0x4895E-0x48960:
```
4895e: 4b10    ldr r3,[pc,#64]   ; literal 0x489a0 = 0x0006279d (thumb FUN_0006279c)
48960: f8c0 3ca4 str.w r3,[r0,#3236]  ; [vap+0xca4] = pump callback
```
A full-image grep of the disassembly for `ca4` finds exactly: this store, a **clear** at CA
0x86E24 (`str.w r9,[r3,#3236]` with r9=0), and an unrelated `movw r1,#3236` log-site at CA
0x83C26. The decompiler dump likewise reads `*(code**)(obj+0xca0)` (FUN_000b0c50 @ CA 0xB0C50,
dump line 58823) but **never `+0xca4`**. A 4-byte literal scan of the whole image finds
`0x0006279d` exactly once (the install literal). Conclusion: **FUN_0006279C is dead code in this
image - the periodic/per-peer pump never runs**, so every A36 statement that relied on "the pump
reads the TXQ count and schedules" needs the substitution decoded in section 3.6. This also
explains why the A37 `peer[0x204]=0x12` state was never pumped.

### 3.2 The TXQ count reader FUN_0008D338 (what the pump would have read) [V]

Raw, CA 0x8D338-0x8D3C4:

* arg0 = chip id (must be 0: FUN_0008d18c(0) returns the global host TXQ base `DAT_0008d198`;
  nonzero chip -> NULL -> log 0xa3, return 0);
* arg1 = user (<=0x91), arg2 = tid (<=7);
* user object lookup `FUN_00094728(...)`, chip ctx `FUN_000961ae(user_obj[0x1d])`;
* if chip data-path state `[chip+0x52f] & 0xf0 == 0x10`: ring-empty test `FUN_0008d2e6`
  (12-byte cell at `0x01060850 + 12*(tid + 8*user)`: `wptr==rptr` -> return 0);
* then the host TXQ block read:
```
8d3ac: eb00 1086  add.w r0,r0,r6,lsl#6    ; + user*0x40
8d3b0: 2e7f       cmp  r6,#0x7f
8d3b2: bf86       itte hi
8d3b4: f5a0 50fa  subhi.w r0,r0,#0x1f40  ; user>0x7f: high-user block
8d3b8: 381c       subhi r0,#0x1c
8d3ba: f200 5024  addwls r0,r0,#0x524     ; user<0x80: low-user block
8d3be: f830 0017  ldrh.w r0,[r0,r7,lsl#1] ; u16 count at block + 2*tid
```

So the firmware's count reader and our host writer agree exactly: **0x524 + 0x40*user + 2*tid**
(low users), and user>=0x80 lives at table-0x1f5c+0x40*user (our driver refuses those users).
The A37 post-run publish (u1t0 count=4) would have been readable by this function.

### 3.3 The per-user SMAC bind FUN_0008D19C and the 0x524-vs-0x564 offset [V offsets / U meaning]

Raw, CA 0x8D19C-0x8D292 (and dump lines 37264-37352):

* bitmap base `DAT_0008d29c = 0x00170e28`, pointer `[0x170e28+0x6f8]`, count `[+0x6f0]=0x92`,
  max users `[+0x6e8]`;
* picks the **highest set bit** of the 4-word authuser bitmap (bit-scan 0x8D208-0x8D28A), gives
  the user index; if the index is >= max_users the fallback user 0 is used. With bitmap 0x3 ->
  **user 1** (A37 read pack; A35 historical identical);
* chip object `chip*0x252C + 0x00167954`; TXQ devVA at `chip_obj+0x2524`; translated by
  FUN_000bc14c (ACP alias);
* `FUN_0004986c(TXQ_devva, 0, chip_obj, 0, (0x564 + 0x40*user) & 0xffff, 0)` - the SMAC
  command primitive writes `{smac(TXQ_devva), smac(chip_obj), value16}` into the IPC command
  block (FUN_0004986c CA 0x4986C; command block at its iVar4, `piVar3[2] &= 0xffff0000 | value`);
* on success it calls the HAL callback `[firmware RAM 0x001747C4 + 0x14c]` (function-pointer
  table in RAM, not in the image).

The command value is **0x564 + 0x40*user**, while the host writer (and the count reader) use
**0x524 + 0x40*user** - exactly one 0x40 block higher. The vendor host does not write anything at
0x564+0x40*user (vendor `hmac_update_user_tid_txq_table` disassembly 0x1B294: single add-pair
`#0x520` + `#4` -> 0x524, stores at +2*tid / +0x10+2*tid / +0x20+4*tid / bitmap `table+0x10+user`;
no other 0x564/0x520 immediate in the module's TXQ paths). Its **meaning in the SMAC's address
space remains [U]** - it may be a per-user context offset with its own header, not a host-table
pointer. What matters for this fire: **the id 0x22 handler ignores the bind return value**, and
the vendor's scheduled request path (section 3.6) is built by the HAL builder from the VAP/chip
state, not by reading the 0x564 window. So H5 is **secondary**, kept as the first fallback
experiment if the trigger fire does not fetch.

### 3.4 The data request submit FUN_0008DB28 and the (req+0x22 & 0x3f80) gate [V]

Raw/decompile CA 0x8DB28-0x8DBF0:

* user object `FUN_000d6a1e(user)` - missing => log 0x6c7, return 100;
* chip ctx; allocate `0x310`-byte request `FUN_000bf128(0xd75,0x6d5,0,0x310)`;
* `FUN_000b80b0(user,tid,1)` pre-hook; **HAL request builder via the RAM function-pointer table**
  `FUN_000b80d8(chip, band, req, &status)` = `[firmware RAM 0x001747C4 + 0x150]`; post-hook;
* gate: `if ((*(u16*)(req+0x22) & 0x3f80) != 0)` -> require user `(*(u16*)(req+0x92) & 0xfff)`
  == the firmware user and tid `(*(u8*)(req+0xa6) & 0xf)` == the request tid; then
  `FUN_000b7474(req)` + `FUN_000b89c4(band, chip, user_obj, req)` = **submit to the SMAC**;
  mismatch -> log 0x649 and no submit; empty request -> log 0x664, status=`(req+0x22 & 0x80)`.

This is exactly the A36 gate. Note two consequences:
* the A37 per-STA context (nrates 0x0C) is what makes `(req+0x22 & 0x3f80)` plausible - but the
  HAL builder that fills req+0x22 is **outside the bounded image** (runtime RAM table), so its
  exact input requirements stay [U];
* **the gate is only evaluated if something invokes the HAL builder** - which the A33/A35/A37 line
  never does (section 3.6). That is why the A37 install alone changed nothing.

### 3.5 What the vendor host does after the ring push / TXQ publish - the H2D TX-schedule handshake

**(a) The state setter: H2D group 0 id 0x23 handler at CA 0x8D4BC [V].**
Registered in the firmware g0 receive table (CA 0x10CCFC, 40 entries; entry idx 29 = id 0x23 ->
handler 0x0008D4BD = CA 0x8D4BC thumb). Raw 0x8D4BC-0x8D53E:

* `payload = FUN_000409ea(msg)` (message buffer; header byte1>>4 = dst);
* `vap = FUN_000a4fc8(dst, payload[2])` - this helper accepts **only dst==0 and payload[2]<2**
  (dump 0x000a4fc8: `if (param_1==0 && param_2<2) return DAT + param_2*0x1b68`);
* `vap[0xdf0] = payload[0]` (schedule enable); `vap[0xdf1] = payload[1]` (request count);
* `FUN_000a5054(vap)` (queue-state debug dump) and `FUN_0008d400(vap)` (per-peer/user count dump);
* returns 0.

**(b) The trigger: H2D group 0 id 0x22 handler at CA 0x8F668 [V].**
Registered in the firmware g0 table (entry idx 28) and shared by g2 id 0x2a (g2 table entry idx 18;
the same handler address 0x0008F669 appears in both tables). Raw 0x8F668-0x8F70E:

```
8f67a: bl 0x409ea                     ; data ptr
8f686: ldrb r2,[r0,#12]              ; payload[0]
8f68a: cmp  r2,#1 ; bls 8f69a        ; payload[0] must be 0/1 (vap/band index)
8f69a: ldrb r0,[r5,#1] ; lsrs r0,#4  ; dst = hcc header byte1>>4
8f69e: bl 0x8d19c                    ; per-user SMAC bind (section 3.3); return value ignored
8f6a2: ldr  r3,[pc,#112] ; (0x8f714) ; firmware RAM global 0x001A8478
8f6a6: cmp  r3,#1 ; bne 8f6c4        ; if ==1: optional direct per-user request
8f6aa..8f6b4: FUN_0008dcd0(dst, payload[0], u16 payload[4..5], payload[3])  ; user/tid request
8f6c4: ldrb r0,[r5,#1]; ldrb r1,[r4,#12]; lsrs r0,#4
8f6ca: bl 0xa4fc8                    ; vap = FUN_000a4fc8(dst, payload[0]) - requires dst==0
8f6d6: ldrb r3,[r4,#14]              ; payload[2]
8f6dc: cmp r3,#1 ; strbeq.w r3,[vap+0xdf0]  ; force scheduler enable for this pass
8f6e4: bl 0x8f120                    ; *** per-VAP TX scheduler ***
8f6f4: strb.w r6,[vap+0xdf0]         ; restore enable
8f6f8..8f70a: counter table 0x001a75ac + payload[0]*0x10: [ +4]++, [+8]=1
```

**(c) The scheduler FUN_0008F120 (CA 0x8F120) [V].** This is the function that actually builds the
per-(user,TID) HAL request for host-queued data:

* requires `vap+0xdf0 == 1` (else return 0);
* finds the VAP in the band's VAP list with `vap[0x533]&3 != 0` (any band TX-enabled VAP);
* optional direct per-peer request `FUN_0008dcd0(chip, vap_id, first_peer_user, 3)` when
  `vap+0x1ad4 != 0 && vap+0x1ad6 == 1` (firmware config state);
* allocates a 0x310 request, loops at most `vap+0xdf1` times:
  - `FUN_000b80d8(vap[0xd6c], vap[0xd6d], req, &state)` = the **same HAL request builder** (RAM
    table entry 0x150) that FUN_0008db28 uses;
  - the **same gate** `(*(u16*)(req+0x22) & 0x3f80) != 0`; then `FUN_000b7474(req)`;
  - user `(*(u16*)(req+0x92)&0xfff)`, user object lookup, peer lookup
    `FUN_000961b6(vap, req[0x2d], user)`, then **submit** `FUN_000b89c4(vap, peer, user_obj, req)`;
  - continues while the builder's returned state byte == 1; then logs and returns.

**(d) The vendor host sends both [V host module + V handler tables].**
`nm` on the shipped 2.4.15 module lists `hmac_cfg_tx_sched_switch` 0x1B8B0,
`hmac_cfg_tx_sched_req` 0x1BAE8, `hmac_tx_schedule_notify` 0x1B4CC,
`hmac_check_tx_sched_notify` 0x1B528, `hmac_get_tx_sched_info` 0x1AAA4, and the ops table
`.rel.data` offsets 0x2E0/0x2EC/0x2F8/0x308 bind them into the HAL ops struct. Disassembly:

* `hmac_cfg_tx_sched_switch` allocates `hcc_msg_alloc(4)`, fills HCC header (dst from
  `hmac[4]`, chip from `hmac[6]`, mode `hmac[1]`) and writes **HCC id 0x23** at `msg[6]`,
  payload[0]=req[0], payload[1]=req[1], payload[2]=`tx_sched[6]`; on success it programs the
  local `tx_sched[0x150/0x151]` state and calls `hmac_check_tx_sched_notify`.
* `hmac_tx_schedule_notify` -> helper CA 0x1ADC0: allocates the 8-byte-payload message, writes
  **HCC id 0x22** at `msg[6]`, payload[0]=`tx_sched[6]`, payload[2]=`tx_sched[0x152]`, rest 0,
  then `hcc_msg_tx` (the same SR/HCC carrier our driver uses for H2D).
* the TX-completion path (`hmac_tx_complete_event_handle` 0x1C58C -> `hmac_tx_skb_pop_tid`
  0x19378 -> ring push `hmac_tx_msdu_ring_push` 0x18F18 + TXQ publish
  `hmac_update_user_tid_txq_table` 0x1B294 at 0x19444) calls `hmac_check_tx_sched_notify` after
  the push (0x1C5F4), i.e. **the vendor "doorbell" after a ring push + TXQ publish is an H2D
  g0 id 0x22 message (preceded by the g0 id 0x23 state setter), not a MAC register write.**

> Note the vendor-host notify leaves payload[3]/[4..5] zero. The firmware handler still exposes
> the direct (user,tid) request path (payload[3]=tid, payload[4..5]=user) when the firmware config
> flag CA 0x001A8478 == 1; we can read that flag in the fire read-pack and, if it is 1, name the
> STA user explicitly (user 1, tid 0) without a second round trip. If it is 0 the FUN_0008F120
> path runs instead; either way the request is a fetch attempt on the associated STA's user.

### 3.6 What the A37 line actually sent [V] - the missing two frames

`a28/h2d_status.txt`: `frames_sent=3 txq_sent=1 ctx_sent=1 ... txq_addr_sent=1`, i.e. exactly
**ctx_create (g0 id1 key 0x0064)**, **txq_sync72 (g0 id1 key 0x0000)** and
**txq_addr_sync (g0 id1 key 0x0320)** - the accepted-line pre-data handshake. A tree-wide grep
of `/home/shibbityshwab/stockparity/tree` for g0 id 0x22/0x23 senders returns 0; the committed H2D
catalogue (`h2d_catalogue.inc` lines 113-114) lists the firmware handlers but no driver sender
exists. Therefore:

**the per-(user,TID) HAL request is never built for host-posted data on our line; the SMAC never
starts the MSDU-ring walk; the 12-byte cell rptr stays 0 for user 0 and user 1.** A37's
per-STA-context install (nrates 0x0C, 10 posts, 0 refused) was correct and necessary, but the
builder that reads it was never invoked - the A37 FAIL is therefore **H2-refuted-as-sole-cause /
new leading cause = missing H2D TX-schedule handshake (H4)**.

### 3.7 Queue-state words the scheduler/pump path reads vs what the A37/A38 line writes [V]

| word / region | read by | host writer in our tree | A37 fire value | status |
| --- | --- | --- | --- | --- |
| host TXQ table 0x2524 B, devVA handed over by H2D g0 id1 key 0x320 | firmware RAM object `obj+0x2524`; FUN_0008d18c returns the host base | `hi5622_dp.c:358-362` alloc + `h2d_post_txq_addr()` (h2d_send.c:484) | txq_table_devva 0x841b4000; `txq_addr_sent=1` | **written, gate passed** |
| 12-byte MSDU-info cells `{ring_devva,wptr,rptr}` at CA 0x01060850+12*(tid+8*user) | FUN_0008d2e6 (ring-empty test); the SMAC writes rptr on fetch | `dptx_table_publish_user()` hi5622_dp_txrx.c:445 | u0t0 {0x841b7000,2,0}; u1t0 {0x837e1000,4,0} | **written, rptr frozen** |
| 8-byte ring entries `{buf_devva, ctl}` in per-TID host rings | the SMAC ring walk (after the request) | `dptx_data_post_user()` / `dp_txrx_txe_encode()` | 4 entries user1/TID0; 2 user0/TID0 | **written** |
| TXQ per-user block `0x524+0x40*user`: u16 count @+2*tid, u16 start-SN @+0x10+2*tid, u32 bytes @+0x20+4*tid | FUN_0008d338 (count) | `dp_txrx_txq_publish()` dp_txrx.c:545 | u1t0 count=4, u0t0 count=2; bitmap `table+0x10+user` bits set | **written** |
| TXQ timestamp u16 at table+0 | vendor parity only | same publish call | 0x2412 | **written** |
| per-user bitmap byte `table+0x10+user`, bit tid | vendor host sets it; firmware does not read it in the decoded paths | same publish call | user0_flags=0x01 | **written** (not a gate in the decoded paths) |
| SMAC bind window 0x564+0x40*user | SMAC command semantics [U] | **no host writer exists** (vendor host writes only 0x524 blocks; verified in vendor disassembly) | n/a | **not a host gap**; [U] meaning |
| firmware RAM global CA 0x001A8478 (direct-request enable) | id 0x22 handler (byte==1) | host cannot write it | [U] - add a read-only probe to the read pack | **[U]** |
| `vap+0xdf0` / `vap+0xdf1` (schedule enable / count) | FUN_0008F120 precondition + loop bound | host cannot write; set only by H2D g0 id 0x23 | never set (no message) | **missing - the fix** |
| `req+0x22 & 0x3f80` (HAL per-STA TX context validity) | FUN_0008db28 and FUN_0008F120 | firmware HAL builder from the user object (A37 family installed) | A37 nrates 0x0C (user+0x29) | **installed by A37, but gate never evaluated** |

**Missing / uninitialised fields list:** (a) the two H2D schedule frames (g0 id 0x23 state and
g0 id 0x22 trigger) - the only host-writable missing inputs; (b) the 0x07D3 mpdu-depth body was
posted as 0 and the 0x07D7 cap blob as zeros - **not read by any decoded TX path** (the pump/bind/
submit/trigger decoders touch only user object +0x18 (user), +0x1d (chip), +0x1a0x ring table,
+0x29 nrates via the HAL builder unknown side); (c) the 0x564+0x40*user window has no host writer
in the vendor either, so it is not an A37 omission (H5 stays [U]-meaning, not a missing write);
(d) firmware RAM global 0x1A8478 and the HAL builder table at 0x1747C4+0x150 are outside the
bounded image - decode requires a runtime RAM dump (H12).

---

## 4. Part 3 - ring-cell / path encoding (H3) and pump trigger (H4)

* **H3 (class/header-info encoding): still OPEN but untestable on the current line.** The host
  entry encoding (`{buf_devva, ctl}`, ctl[11:0]=len, ctl[14:12]=path 0, ctl[15]=hdr_flag,
  ctl[19:16]=tid, ctl[21:20]=vap type, dp_txrx.h:86-97) and the 12-byte cell/TXQ publish match the
  vendor host builders (A36 [V]); the SMAC reads them only after a request exists. The A37
  user-0/broadcast class pair cannot decide H3 (section 2), and no request was ever issued.
  A same-boot class A/B on the bound user-1 ring is the correct discriminator (section 2.3).
* **H4 (pump trigger): the leading cause, now fully decoded.** The pump itself is dead (3.1), and
  the host never sends the H2D g0 id 0x23 + id 0x22 handshake that makes FUN_0008F120 build and
  submit the HAL request (3.5-3.6). The vendor's post-publish "doorbell" is that message pair.
* Ring-cell path: the A37 cell images are internally consistent (published wptr 2/4, rptr 0;
  ring devVAs inside the host DMA window; read-back checks in the driver passed), so there is no
  evidence of an H3-style malformed entry - only of a never-started fetch.

---

## 5. Ranked hypotheses and refutations

| # | hypothesis | verdict now | evidence | discriminator |
| --- | --- | --- | --- | --- |
| **H4** | **the host never sends the vendor per-VAP TX-schedule handshake (H2D g0 id 0x23 state set + g0 id 0x22 trigger), so no HAL per-(user,TID) request is ever built/submitted and the SMAC never starts the ring fetch** | **LEADING [V decode / I cause]** | 3.5/3.6: id 0x23 handler CA 0x8D4BC, id 0x22 handler CA 0x8F668 -> FUN_0008F120 -> HAL builder + gate + submit [V raw]; vendor host sends both (hmac_cfg_tx_sched_switch 0x1B8B0, hmac_tx_schedule_notify 0x1B4CC/0x1ADC0) [V module]; A37 line sends neither (`frames_sent=3`) [V fire]; pump callback dead [V] | the A38 trigger fire: u1t0 rptr/completed advances |
| **H2** | missing per-STA TX/rate/security context family | **REFUTED as sole cause; necessary-but-insufficient [V]** | A37 installed it: `cfg_posts=10 cfg_refused=0`, nrates=0x0C (user+0x29), u1 cell wptr=4 -> still rptr=0. It is however the input to the `req+0x22` gate that the trigger path evaluates - so the fix *needs* A37's lever on |  the trigger fire must be run with `ap_mlme_user_cfg=1` |
| **H5** | SMAC per-user bind offset 0x564+0x40*user vs host block 0x524+0x40*user (one 0x40 block) | **OPEN, secondary [V offsets / U meaning]** | 3.3: bind raw instrs; vendor host writes only 0x524 blocks; no other 0x564 writer in the host module; id 0x22 handler ignores the bind rc; the scheduled request is built from the VAP/HAL, not the bind window | fallback experiment if the trigger fire does not fetch: duplicate the user-1 per-TID queue state at `table+0x5A4` (= 0x564+0x40*1) and refire |
| **H3** | data-class entry encoding / header-info gate | **OPEN, untestable [I]** | section 2 and 4: no request ever issued; user-0/broadcast class control invalid | class A/B on the bound user-1 ring after H4 is fixed |
| **H1** | queue-key mismatch (post on user 0 instead of STA user) | **REFUTED [V]** | A35 user-1 posts frozen; A37 user-1 posts frozen | - |
| **H4b** | the periodic pump FUN_00061F1C/PUMP callback is the scheduler | **REFUTED [V]** | 3.1: callback slot written/cleared only; no reader; literal 0x0006279D occurs once (install); pump can't be the vendor data path | - |
| **H6** | F1b firmware regression | **REFUTED [V]** | F1b edits CA 0x0C66B4/0x0C676E/0x1083A0 only; all decoded functions untouched (A36 3.1, re-checked) | - |
| **H7** | pre-MAC-arm posting / boot IPv6 stall | **REFUTED [V]** | A37 `data_tx_ap_gate=1`, posts after AP ready, preattach=0, ap_ready=1, stalled=0 | - |
| **H8** | MAC role-5 tail +0x5c/+0x6c unprogrammed | **REFUTED [V]** | a28/dp_mac_ext.txt: +0x5c/+0x6c = 4 (vendor-live) | - |
| **H9** | EAPOL classification drops the frames | **REFUTED [V]** | no entry ever consumed (rptr 0); classification is host-side (`eapol posts=4`) and downstream of the fetch | - |
| **H10** | completion consumer gap (tx_ba_info / D2H) is the cause | **REFUTED as cause [V]** | cell rptr itself frozen; txba[0..3]=0; downstream | - |
| **H11** | the A37 user-0 class control is a valid data-fetch probe | **REFUTED / INVALID as fired [V]** | section 2: no trigger at all; user 0 not the bound user; multi-user descriptor invalid [I]; peer pending bit clear [V] | - |
| **H12** | the HAL request builder FUN_000B80D8 itself rejects even when called (its RAM function-pointer body is outside FIRMWARE.bin) | **OPEN [U], fallback** | builder = RAM table `0x001747C4+0x150` ([V] thunk disasm), body not in the bounded image; the gate input is A37's context | needs a runtime RAM dump / next decode if the trigger fire builds no request |
| **H13** | the 11-28 management-class DP COMPLETED datum was a normal fetch (counter-evidence to H4) | **UNRECONCILED / cross-lineage [V*]** | T37: 2026-11-28 dp-tuning module 175a4617, PD4, AP-only boot (sta_join=0), type-1 broadcast probe, cell rptr 0->1. Different module lineage/boot, no client/user 1; that module's H2D budget was 10 and its exact frame set was not captured. If the A38 trigger fire still freezes, this datum must be re-opened (H5 / an unknown trigger in that module's H2D traffic) | resolved by the A38 fire outcome |

**Ranking:** H4 (leading, actionable) > H2 (refuted as sole cause; required as a gate input) >
H5 (secondary offset) > H12 (HAL builder unknowns, fallback) > H3 (untestable until H4 fixed).
H1/H4b/H6/H7/H8/H9/H10/H11 refuted; H13 open counter-evidence.

---

## 6. Recommended minimal fix (driver-only, default-safe, param-style)

**Carrier:** two H2D HCC frames on the same SR/HCC send path the accepted line already uses
(`h2d_post()` in h2d_send.c; `h2d_build_raw()`/exact builders in h2d_frames.c). Group 0, ids
0x23 and 0x22, dst nibble 0 (both handlers require dst==0 via FUN_000a4fc8). No new MAC register,
no firmware change, no change to the accepted line at the default parameter value.

**New parameter:** `data_tx_kick` (uint, 0644, default **0**). At 0 the accepted line is
byte-identical: the call sites are guarded and no H2D frame is built/posted; the parameter count
becomes 102, so the A28 build gate `EXPECT_PARAMS` moves 101 -> 102. (If a 101-param artifact is
required for other reasons, the same fix can ride behind an existing always-0 parameter but a new
named parameter is cleaner for the read-delta.)

**Behaviour at 1:** after the first successful user-keyed DP-ring post + TXQ publish in
`hdtx_send()` (hi5622_data_tx.c:543-556, i.e. the EAPOL lane), from non-atomic work context
(e.g. the existing `d->poll` delayed work, never under `d->lock`), send at most three frames per
load through the existing H2D gates/budget:

1. **H2D g0 id 0x23**, 4-byte payload `{0x01, 0x01, 0x00, 0x00}`:
   payload[0]=1 -> `vap+0xdf0` schedule enable; payload[1]=1 -> `vap+0xdf1` request count;
   payload[2]=0 -> VAP index for `FUN_000a4fc8(dst=0, index)`.
2. **H2D g0 id 0x22**, 8-byte payload `{0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0x00}`:
   payload[0]=0 (VAP index, must be 0/1), payload[2]=1 (force `vap+0xdf0` for the pass),
   payload[3]=0 (tid) and payload[4..5]=0x0001 (user 1, LE) for the firmware's direct
   `FUN_0008dcd0` path if the firmware flag CA 0x001A8478 == 1; remaining bytes 0.
   The handler then runs FUN_0008F120 (or the direct user-1/tid-0 request) -> HAL builder ->
   `(req+0x22 & 0x3f80)` gate (A37 context) -> `FUN_000b7474` + `FUN_000b89c4` submit to SMAC.
3. optional retry: one more **id 0x22** frame ~500 ms later if the u1 cell rptr has not advanced
   (same payload). Total new frames <= 3; A37 used 3 of the 8-frame budget, so no budget change.

   The **id 0x23 frame is mandatory**, not just a nicety: FUN_0008F120's loop bound is `vap+0xdf1`
   (0 if never set), so a lone id 0x22 forces `vap+0xdf0` for the pass but runs a zero-iteration
   loop and submits nothing. (If firmware flag CA 0x001A8478 == 1 the id 0x22 handler's direct
   `FUN_0008dcd0` path would still name user 1/tid 0, but the vendor's own port always sends the
   id 0x23 state frame first.)

**Builder/gate work:** add `H2D_MSG_TX_SCHED_SWITCH` / `H2D_MSG_TX_SCHED_NOTIFY` to
`enum h2d_msg` (h2d_send_logic.h) with fixed-payload exact builders (`h2d_build_raw` with a
constant payload is sufficient - the payloads are vendor-decoded, no pointer fields), name/parse
rows, two gate rows (legal only after this load's ctx_create + txq_addr; max 1 + max 2 per load),
and two dev_dbg/dev_info lines (`H2D tx_kick: ... rc=...`) so the fire can grep them. Add
read-only counters `kick_frames`/`kick_ok` to the h2d_status line and `u1 cell before/after`
to `data_tx_status`. Default-off proof: `if (hi5622_data_tx_kick)` guards the only new call
site; at 0 no frame is built (source guard + built-module branch check as A37 section 3).

**Why not the alternatives:** H5's shadow publish is a [U]-meaning host hack and not what the
vendor does (3.3/3.7); H12 needs a runtime RAM dump of the HAL builder and cannot be patched
blindly; H3 cannot be tested before a request exists; a firmware patch is not justified - the
firmware-side scheduler exists and is the *consumer* we are failing to invoke.

---

## 7. Fire plan - ONE attended entry-witness F1b fire (A38-F1)

**Line:** the A37 line exactly (wrapper/rung lineage from round292-a37) + the A38 module
(params 102; `data_tx_kick=1`). One cold boot, one module load, no rmmod, no reload, recovery
door armed, bench link PASS, UART read-only. Wave: `build/linux-kbuild/waves/round293-a38/`
(owner). Keep the A28/A30/A33/A35/A37 gates; fix only the A37 count rule
(`cfg_posts % 5 == 0 && cfg_refused == 0`).

**Rung changes (owner-side, no driver change needed for these):**
1. Remove/neutralise the post-association user-0 class-control block (it is an invalid probe,
   section 2); if kept for the record, run it only after the kicks and mark it informational.
2. After association + the first EAPOL post, sample `dp_tx_status` u1t0 twice (>=500 ms apart)
   and after the retry window; grep dmesg for the new `tx_kick` lines and `h2d_status`
   `frames_sent` (expected 3 + kick frames).
3. Read the firmware RAM flag CA 0x001A8478 read-only (the rx_attrib/reader mapping
   phys=0x40000000+0x6b8000+CA; if the reader window refuses it, record SKIPPED - do not guess).
4. Post-run pack unchanged + the two u1t0 samples + the kick lines + full dmesg.

**PASS / FAIL / INVALID / STOP:**
* **ENTRY WITNESS (mandatory):** user-1 cell ring != 0 and wptr >= 1 (CA 0x010608B0);
  `ap_mlme_user_cfg` posts = multiple of 5 with `cfg_refused=0` and nrates=0x0C after assoc;
  **new:** the kick frames were actually sent (`h2d_status frames_sent` = baseline + 2 (+1) and
  the dmesg kick lines present), otherwise INVALID.
* **PASS-STEP:** `data_tx_status` completed >= 1 AND eapol tx >= 1 AND msg1 >= 1 AND the client
  supplicant/kernel log shows an EAPOL-Key RX witness in the same window.
* **PASS-FULL:** `CTRL-EVENT-CONNECTED` (4-way completes).
* **PARTIAL-TX:** u1t0 rptr advances / completed >= 1 but the client shows no EAPOL-Key RX ->
  next wall is on-air/rate/RX (record, no retry in the same boot).
* **FAIL:** u1t0 rptr still 0 after the trigger frames and the retry -> H4 refuted as sole cause.
  Same-boot read-out first: CA 0x1A8478 value; then next decode is either H5 (shadow-publish the
  user-1 block at `table+0x5A4` = 0x564+0x40*1) or H12 (runtime RAM dump of the HAL builder and
  the built req words), plus re-opening the 11-28 datum (H13).
* **INVALID:** any standard A28/A30/A33/A35/A37 gate failure (module sha/size/params=102, F1b
  identity `bac39a19...`, page golden 0x86807fef/7/2/0xabcd, mask CA 0x400008=0, staging 0),
  AP_START absent, entry witness missing (ring/wptr), class-control verdict used as evidence,
  kick frames absent, or a non-empty post-run `data_tx_status` missing.
* **STOP:** unchanged from A33/A35/A37 (no reload/reset; failed table read-back closes the lane;
  page/mask drift -> stop; H2D refusals beyond the liveness stub, heartbeat stop, SError/panic ->
  stop; one completion poll per load).

**Expected observations with the fix:** `h2d_status frames_sent` 5-6; `data_tx_status`
completed>=1, eapol tx>=1, msg1>=1; u1t0 rptr>0; on PASS-FULL CTRL-EVENT-CONNECTED. If the fetch
works but the client does not answer, the wall has moved off the bootstrap and onto the air/rate
path (record; the next lane is emission/rate, not the queue key).

---

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the A33/A35/A37 line never sends H2D g0 id 0x22/0x23 (no TX-schedule handshake) | [V] | a28/h2d_status.txt `frames_sent=3`; driver-tree grep = 0 senders; would be overturned by a box-side H2D log showing such ids |
| the firmware AP TX pump callback [vap+0xca4] is never called in the pinned image | [V code] | full-image objdump grep: one install store CA 0x48960, one clear CA 0x86E24, no reader; literal 0x0006279D occurs once; would be overturned by a runtime trace / an image segment outside the bounded file |
| H2D g0 id 0x23 sets vap+0xdf0/0xdf1 and id 0x22 runs FUN_0008F120 (bind + optional direct request + HAL builder + gate + submit) | [V raw decode] | CA 0x8D4BC / 0x8F668 / 0x8F120 raw disassembly + dump; the HAL builder body itself is [U] (RAM table) |
| the vendor host sends both frames after its TX push/completion | [V module] | hmac_cfg_tx_sched_switch 0x1B8B0, hmac_tx_schedule_notify 0x1B4CC/0x1ADC0, ops table .rel.data 0x2E0-0x308 |
| the A37 per-STA context is installed (nrates 0x0C) | [V fire] | cfg80211_status `ap-mlme user_cfg w ... nrates=0x0c`; 10 posts/0 refused; assoc_rsp_tx=2 |
| A37's A37 RESULT=INVALID is a rung-rule artifact (10 = 2x5 posts, 0 refused) | [V] | fire.log:99/gates + dmesg re-assoc; cfg_posts=10, cfg_refused=0 |
| user 0 cannot be scheduled after association (bind picks highest user = 1) | [V] | FUN_0008d19c raw + A37 authuser bitmap[0]=0x3 |
| the STA peer pending bit is clear; the fire's multi-user descriptor field is 0xffffffff | [V fire] / [I attribution] | a28/rx_attrib.txt b204=0x12; a28/smac_gate.txt musr=0xffffffff; VAP+0xacc attribution is A36's decode, the probe field source differs |
| H4 (missing handshake) is the leading cause of the frozen rptr | [I] | code + vendor parity + A37 state; the fire is the discriminator. Would be overturned by FAIL with the kick frames confirmed sent |
| H2 alone is insufficient (context installed, no fetch) | [V] | A37 fire |
| H5 (0x564 vs 0x524) is the fetch gate | [U meaning] | offsets [V]; vendor host has no 0x564 writer; id 0x22 handler ignores the bind rc; fallback experiment |
| the exact id 0x22 payload values (vap index 0, force-enable 1, user 1/tid 0) | [I] | derived from the handler's byte reads and the vendor builder structure; the fire decides |
| the HAL builder FUN_000B80D8 will accept the A37 context and build a valid request | [U] | body is a runtime function pointer (RAM 0x1747C4+0x150), not in FIRMWARE.bin; if the kick is sent and no request appears -> H12 decode |

---

## 9. Risks and limits

1. **The trigger payload values are decoded fields but not a captured vendor frame.** Payload[0]
   (VAP index) and payload[2] (force enable) are forced by the handler code; user/tid are only used
   by the firmware flag path. A wrong value can make FUN_0008F120 build for the wrong user (e.g.
   user 0) and still no fetch - the fire's u1 cell is the read.
2. **The HAL builder body is [U]**: even with the trigger, the builder may reject the A37 context
   (e.g. needing rate/bandwidth fields from 0x07D1/0x07D7 that were posted as zeros/legacy). Then
   the failure looks identical (rptr 0) and the next step is a runtime RAM dump (H12), not another
   blind body change.
3. **The 11-28 mgmt-class COMPLETED datum (H13) is unreconciled.** It is cross-lineage (different
   module/firmware/boot, no client) and its H2D frame set was never captured. If the A38 fire
   fails, it becomes the main counter-evidence and must be re-opened.
4. **Firmware OAM logs are invisible** (D2H g4 decoder keeps 0 frames), so a firmware-side reject in
   the trigger path is not directly observable; the observable is the u1 cell rptr + the client.
5. **H2D policy risk:** these are real firmware receive handlers; the g0 table has them [V], and the
   decoded handlers read only fixed payload bytes (no payload pointers), but the fire must keep the
   standard recovery door and the standard STOP rules. Default-off keeps the accepted line inert.
6. **One boot, one idea:** do not mix the H5 shadow-publish into this fire; keep `ap_mlme_user_cfg=1`
   and `data_tx_user=1` unchanged so the A37 lever stays on.
7. **No on-air capture:** PASS-STEP relies on the client's own EAPOL-Key RX witness.

---

## 10. Evidence map / regeneration

Capture (read-only):

    build/linux-kbuild/waves/round292-a37/{fire.log,box-out.log,a28/,a33-early/,supplicant.log}
    build/linux-kbuild/waves/round291-a35/{fire.log,a28/dp_tx_status.txt,data_tx_status.txt}
    build/linux-kbuild/waves/round290-a33/a28/dp_tx_status.txt

Measured state / quotes:

    grep -n 'A37|CLASS CONTROL|U1 CELL|H2D send path|DP_TXQ_SYNC' build/linux-kbuild/waves/round292-a37/box-out.log
    grep -n 'RUN VERDICT' -A30 build/linux-kbuild/waves/round292-a37/fire.log
    sed -n '81,115p' build/linux-kbuild/waves/round292-a37/fire.log
    cat build/linux-kbuild/waves/round292-a37/a28/{dp_tx_status,data_tx_status,h2d_status,rx_attrib,smac_gate}.txt
    grep -nE 'user_cfg|ASSOCIATED|tx_complete_poll' build/linux-kbuild/waves/round292-a37/a28/dmesg.txt

Firmware decode (read-only in place):

    OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    FW=/home/shibbityshwab/firmware-rescue/FIRMWARE.bin      # sha256 7fc87e20..., CA = file offset + 0x40000
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d19c --stop-address=0x8d2a0 $FW  # bind
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d338 --stop-address=0x8d3cc $FW  # count reader
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d4bc --stop-address=0x8d54c $FW  # g0 id 0x23 handler
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f668 --stop-address=0x8f720 $FW  # g0 id 0x22 handler
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f120 --stop-address=0x8f420 $FW  # FUN_0008f120
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8db28 --stop-address=0x8dc00 $FW  # submit gate
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x4893e --stop-address=0x48970 $FW  # pump callback install
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x86e10 --stop-address=0x86e30 $FW  # callback clear (dead slot)
    # decompiler dump: /home/shibbityshwab/fwruntime/dump.c
    #   FUN_00061f1c pump; FUN_0006279c callback; FUN_0008d19c bind; FUN_0008d338 count read;
    #   FUN_0008d2e6 ring-empty; FUN_0008db28 submit; FUN_0008f120 scheduler; FUN_000a4fc8 vap resolve

Vendor host 2.4.15 module (read-only in place; md5 1745ef77...):

    KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
    NM=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-nm
    $NM -S -C $KO | grep -E 'hmac_(cfg_tx_sched|tx_schedule_notify|check_tx_sched|update_user_tid_txq|tx_skb_pop_tid|tx_msdu_ring)'
    $OBJ -d --start-address=0x1b4cc --stop-address=0x1b620 $KO   # schedule notify + state struct
    $OBJ -d --start-address=0x1b8b0 --stop-address=0x1bbd0 $KO   # switch (g0 id 0x23) + req (enable)
    $OBJ -d --start-address=0x1b0b4 --stop-address=0x1b5ec $KO   # table init + publish (0x2524/0x524/0x320)
    $(dirname $NM)/arm-none-linux-gnueabihf-readelf -r $KO | sed -n '/.rel.data/,/rel.gnu/p' | grep -E 'tx_sched|1b8b0|1bae8|1a[abc]'

Driver code read (worker tree, read-only):

    /home/shibbityshwab/stockparity/tree/{hi5622_dp_txrx.c,hi5622_data_tx.c,hi5622_dp.c,dp_txrx.c,dp_txrx.h,
      hi5622_ap_mlme.c,h2d_send.c,h2d_send_logic.c,h2d_send_logic.h,h2d_frames.c,h2d_frames.h,h2d_catalogue.inc}
    # instrument: hi5622_dp_txrx.c dptx_build_frame:477, dp_tx_frame_store:521,
    #   dptx_table_publish_user:445, dptx_data_post_user:1886, hi5622_dp_tx_data_post_user:2028,
    #   hi5622_dp_tx_data_user_bind:2086, txq publish:643-653
    # data lane: hi5622_data_tx.c hdtx_send:384, post:543-556, poll:623
    # H2D path: h2d_send.c h2d_post:197, h2d_post_txq_addr:484, h2d_send_store:496;
    #   h2d_send_logic.h enum + keys; h2d_catalogue.inc g0 id 0x22/0x23 rows (113-114)

Committed tables used:

    opensource/docs/incoming/wifi-h2d-catalog/REPORT.md Appendix A (g0 table CA 0x10CCFC: entry 28 id 0x22 -> 0x8F669,
      entry 29 id 0x23 -> 0x8D4BD; g2 table entry 18 id 0x2a -> 0x8F669)
    opensource/docs/incoming/wifi-datapath-rev/DATAPATH-REFERENCE.md 2.3/2.4 (TXQ 0x2524 object, 0x524/0x564 note)
    opensource/docs/incoming/wifi-re-report/TABLES.md T37/T38 (2026-11-28 TX COMPLETED datum, cross-lineage)
    Previous lane docs: A34 (queue-key/completion decode), A35 (user-1 fix), A36 (class control + per-STA
      context decode), A37 (user_cfg fix + fire)

---

## 11. Revision history

- **R0 (2026-12-05):** first A38 report. Re-validates the class control (invalid as a fetch
  discriminator: no H2D schedule handshake on the line; user-0/broadcast structurally unfetchable
  after association). Decodes the dead pump callback slot [vap+0xCA4], the count reader
  FUN_0008D338, the per-user bind FUN_0008D19C (0x564+0x40*user), the submit FUN_0008DB28 and its
  `(req+0x22 & 0x3f80)` gate, and the actual host->firmware TX-schedule handshake (H2D g0
  id 0x23 -> id 0x22 -> FUN_0008F120 -> HAL builder -> FUN_000B7474/FUN_000B89C4) with vendor
  2.4.15 parity. Ranks H4 leading (H2 refuted as sole cause), recommends the default-off
  `data_tx_kick` driver fix + the one-fire plan, and records the unreconciled 11-28 datum (H13).
