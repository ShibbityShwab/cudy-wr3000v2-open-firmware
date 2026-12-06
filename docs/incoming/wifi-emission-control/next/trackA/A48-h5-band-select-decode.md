# A48 - H5 decoded: the band path and the per-band block are installed by the HCC g0-id2 host cfg-param channel (type 0x101), and our line never sends it

STATUS: host-only Phase-A48 deliverable of lane wifi-emission-control, TrackA.  Inputs: the
round297-a46 VALID fire pack (build/linux-kbuild/waves/round297-a46/, incl. a28/h2d_status.txt,
a28/dmesg.txt, a28/dp_tx_status.txt, box-out.log, fire.log), A37/A38/A41-A47 decodes, the pinned
vendor firmware (FIRMWARE.bin sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b;
CA = file offset + 0x40000), and the shipped 2.4.15 vendor host module
(rootfs-2.4.15/lib/hisilicon/ko/hi5622v100_wifi.ko, has local symbols).  No router / SSH / fire /
device contact; read-only on the driver tree and fire scripts; this file is the only write; no
commit.  Grades: [V] re-derived here from a named file/command, [V*] committed prior-lane datum
cited not re-derived, [I] inference, [U] needs a runtime read or a missing decode.

The headline changes the A46/A47 model in one place: the failing gate is not inside the class-1
walk (FUN_000EF2A8) yet.  The per-band selector tells the request builder which sub-builder class
to run, and with selector 0 the band/data sub-builder is not the default; the per-band rate-context
block is installed by the same uncoupled host-message channel.  Both writers are host-cfg-param
handlers on the HCC group 0 / id 2 message (internal type 0x101), and our line has never sent
a single group-0-id-2 frame.

---

## 0. THE ANSWER (one paragraph)

The per-band selector u8[CA 0x001A6C18 + 4*idx + 2] (idx = band + 2*u8[ctx+0x4B8][+0xD6C],
idx 0 for this fire = chip0/2.4 GHz band0) is the default sub-builder class of the TX request
builder CA 0xEC8A8: when the request's own class field req[+2]&3 is 0 the builder runs the record
in the class table CA 0x11674C whose u8 class equals the selector; 1 = class 1 = the band/data
sub-builder FUN_000EF2A8 (the walk), 0 = class 0 = the other (mgmt/frame) sub-builder FUN_0xF0928.
Its only writer is the firmware host-cfg-param handler CA 0xEC7E8 (dispatch range 0x2BC-0x2C0),
sub-key 0x2BD: body[2]=0 sets byte+2 from body[0xA] (body[2]!=0 is the get direction); sub-key 0x2BE
sets byte+3.  The per-band 6-byte MAC/flag/rate block CA 0x1A8480+0x380*chip+0x1C0*band+0xA4 is
installed by host-cfg-param handler CA 0x66920 (dispatch range 0x320-0x329): sub-key 0x321 memcpy's
body[0xA..0xF] to block+0xA4, 0x322/0x323 set block+0xAA (flag 1/2) and one class rate entry
(+6 validity, +8 rate word from body[0xE], +4 from body[0x12]), 0x324 clears the listed class
entries.  Both handlers are reached only through the firmware's HCC group 0 / id 2 message
handler CA 0xD6068, which reads an internal type u16 at hdr+0x14 and dispatches type 0x101
through table CA 0x106EFC to CA 0xD5FA6, whose 12-byte range table CA 0x106D64 maps 0x2BC-0x2C0 ->
0xEC7E8 and 0x320-0x329 -> 0x66920.  The vendor host builds exactly these frames in
hmac_config_alg_send_event (CA 0x60BB8: payload = 8 B two caller words, u16 type at +8, u16 body
len at +0xA, body at +0xC), and the type-0x101 body is filled by
wal_config_alg_cfg_param_host_entry (CA 0xFC284, send at 0xFC450) from WAL cfg packets received
from vendor user space (wal_config_process_pkt -> wal_config_process_entry CA 0xFC714, type
0x101/0x102 dispatch at 0xFC7E0/0xFC7F4).  Our line sends the g0-id1 config-event family
(0x07D1/0x07D5/0x07D3/0x07D4/0x07D7/0x0077), the TXQ/ctx/notify frames, the g0-id6 mgmt frames and
the g2-id0 WAL cfg family, but never a group 0 id 2 frame - so both RAM cells stay at their
zero-initialised values.  The A47 sel=0 / bmac=0 is therefore not a defect in the walk: it is the
missing host input.  Minimal fix: an extra default-off param (104 -> 105) that, after the user-sync
family on association, posts two g0-id2 type-0x101 frames - cfg-param 0x2BD value 1 (default class
1 = band path) and cfg-param 0x321 with the STA MAC (per-band block MAC) - fail-closed and
bounded.  The A46 Stage-2 IE-parity lever (0x07D1/0x07D5 HE/VHT/HT handles) is a different gap:
[V] it cannot write either cell, it only feeds the per-user HT/VHT/HE blocks.

---

## 1. THE SELECTOR IS THE DEFAULT SUB-BUILDER CLASS (per-instruction) [V]

Builder CA 0xEC8A8 (firmware, Thumb; raw decode with capstone 5.0.7, CA = file + 0x40000):

    ec8a8: push.w {r3-r8,sb,lr}                 ; builder(0,band,req,status)
    ec8dc: movs r3,#0; strb r3,[r4,#0xb]        ; req[+0xb]=0
    ec8e0: ldrb r3,[r4,#2]                      ; r3 = req[+2]  (request class field)
    ec8e2: strb r5,[r4,#0xc]                    ; req[+0xc]=band
    ec8e4: and r2,r3,#3; subs r2,#1; cmp r2,#2
    ec8ec: bhi 0xec94a                          ; (req[+2]&3)==0 -> use per-band default
    ec8ee: and r3,r3,#3                         ; else map explicit code
    ec8f2: cmp r3,#2; beq 0xec954 (r3=3)
    ec8f6: cmp r3,#3; beq 0xec958 (r3=2)
    ec8fa: ... adcs -> r3 = 1 iff req&3==1 else 0
    ec94a: ldr r3,[pc,#0xec]   = 0x001A6C18
    ec94c: add r3,r3,r5,lsl#2                   ; +4*band
    ec950: ldrb r3,[r3,#2]                      ; *** the per-band selector byte ***
    ec952: b 0xec900
    ec900: movs r2,#0
    ec902: ldr r1,[pc,#0x130] = 0x0011674C      ; class sub-builder table
    ec904: ldrb.w ip,[r1,r2,lsl#3]              ; table[idx].u8 class
    ec908: uxtb r8,r2
    ec90c: cmp ip,r3                            ; == wanted class ?
    ec90e: add.w r0,r1,r2,lsl#3
    ec912: bne 0xec95c                          ; next record (8 records)
    ec914: ldr.w sb,[r0,#4]                     ; handler = table[idx].handler
    ec918: blx sb                               ; handler(0,band,req,status)
    ec92e: cbz r6,0xec96a                        ; handler ret 0 -> continue to gate read
    ec930: ldr r3,=0x1A6C18; ... log 0x179; return 0x8B2D

Class table CA 0x11674C (8-byte records {u8 class; u8 pad; u16 pad; u32 handler}, decoded):

| class | handler CA | what it is |
| ---: | ---: | --- |
| 0 | 0xF0928 | other/mgmt frame sub-builder (large, uses 0xD039C) |
| **1** | **0xEF2A8** | **the band/data sub-builder = the A42/A46 walk** |
| 2 | 0xF07DC | sub-builder |
| 3 | 0xF08B4 | sub-builder |
| 4 | 0xEFBF0 | sub-builder |
| 5 | 0xF085C | sub-builder |
| 6 | 0xF063C | sub-builder |
| 7 | 0xEC7BC | small control/stub sub-builder (writes status[0]=0,status[1]=4) |

So the selector's values are class indices: 0 = class-0 sub-builder, 1 = class-1 sub-builder
(the walk decoded in A42/A46), 7 = the stub, etc.  The mapping applies only to the default path
(req[+2]&3 == 0); explicit request codes map {1->1, 2->3, 3->2} (0xEC8EE-0xEC8FE).
A47 expected 1 because that is the per-band default that routes TXQ requests to the data/band
sub-builder.  Value 0 means the default routes elsewhere (class 0); the walk only runs for
requests that carry an explicit class 1.

**Selector writer [V].**  A full literal/PC-relative census of the pinned image found exactly one
store to this byte: CA 0xEC7E8 (function, dispatch range 0x2BC-0x2C0):

    ec7e8: push {r3,r4,r5,lr}; mov r5,r1        ; FUN(r0=ctx, r1=msg)
    ec7ec: cbz r1 -> log 0x1db, ret 0x64
    ec800: r2 = [r0,#0x4B8]                     ; band/vap object; NULL -> log 0x1e3, ret
    ec814: movw r4,#0x2BD; r0 = u16[r5]         ; body[0..1] = cfg-param id
    ec81a: r3 = u8[r2,#0xD6C]; r1 = u8[r2,#0xD6D]   ; (chip/band-group, band)
    ec81e: cmp r0,r4; beq 0xec834               ; id == 0x2BD
    ec826: movw r2,#0x2BE; cmp r0,r2; beq 0xec87e   ; id == 0x2BE
    ec82e: ret 0x8B2D                           ; other id -> error
    ec834: r3 = r1 + (r3<<1)                    ; idx = band + 2*b31
    ec838: r1 = 0x001A6C18
    ec83a: r0 = u8[r5,#2]                       ; action: 0 = set, !=0 = get
    ec83c: r3 = r1 + (r3<<2)                    ; + 4*idx
    ec840: r1 = u8[r3,#2]                       ; current selector
    ec842: cbnz r0,0xec87a                      ; get: msg[0xA] = current
    ec844: r0 = u8[r5,#0xA]                     ; new value
    ec846: cmp r1,#7
    ec848: strb r0,[r3,#2]                      ; *** WRITE selector byte +2 ***
    ...
    ec87e: (id 0x2BE path) r2 = 0x1A6C18 ... strb r2,[r3,#3]   ; byte +3

The same function sets byte +3 (cfg-param 0x2BE; observed value 2, semantics [U]).  The A47 witness
read u8[0x1A6C18+4*band+2] = the correct cell for this fire: chip0/2.4 GHz gives
idx = 0 + 2*0 = 0; bytes read were 00 00 00 02 = byte+2=0 (selector), byte+3=2.  [V]

---

## 2. THE PER-BAND BLOCK INSTALLER (per-instruction) [V]

Handler CA 0x66920, reached from the same host cfg-param channel (range 0x320-0x329).  Entry:
FUN_00066920(r0=ctx, r1=event-body); it needs [r0+0x4B8] non-NULL and derives
chip = u8[r0+2], band = u8[[r0+0x4B8]+0xD6D].  Event id = u16[body+0]; switch on id-0x321,
8 cases (0x321..0x328; the range dispatch accepts the open interval 0x320 < id < 0x329, so exactly
0x321-0x328):

    case 0x321 @ 0x66972   block = 0x1A8480 + 0x380*chip + 0x1C0*band
                           dst = block + 0xA4
                           r2 = body+0xA; r1 = 6; bl 0xC1E44   ; memcpy(dst, body+0xA, 6)
                                                              ; *** the 6-byte MAC ***
    case 0x322 @ 0x66998   strb 1 -> block+0xAA                  ; flag = 1
                           class = u8[body+0xC]
                           entry = block + 0xA8 + 8*class      ; (0x15*8 = 0xA8)
                           strh 1      -> entry+6              ; validity=1, entry+7=0
                           str u32[body+0xE] -> entry+8         ; rate word
                           strh u16[body+0x12] -> entry+4
    case 0x323 @ 0x669D6   strb 2 -> block+0xAA                  ; flag = 2
                           strb 1 -> entry+6; strb u8[body+0xB] -> entry+7
                           str  u32[body+0xE] -> entry+8; strh u16[body+0x12] -> entry+4
    case 0x324 @ 0x66A12   for i in 0..u8[body+0x12]-1:
                               entry(u8[body+0xA+i]) = 0        ; clear listed class entries
    cases 0x325-0x328      (further rate-context fields; not needed for this decode)

The walk (CA 0xEF2A8) consumes exactly these cells: MAC at block+0xA4 as the resolver fast-path key
(CA 0x001A8524 for chip0/band0) and validity bytes at block+0xAE+8*r (A46 2.3/2.7).  The
0x1A8480 literal census shows only this handler (CAs 0x66986/0x6699E/0x669DC/0x66A22), the walk
literal (CA 0xEF324/0xEF488), and a read-only getter CA 0x66DA8 (no stores).  So the block has one
writer, and it is host-message-driven.  [V]

---

## 3. THE CHANNEL: HCC GROUP 0 / ID 2 -> INTERNAL TYPE 0x101 [V]

Firmware side (all byte-decoded here):

1. **HCC group 0 id 2 handler CA 0xD6068** (the firmware's receive handler for vendor sender
   hmac_config_alg_send_event; listed in the h2d-catalog group-0 table as handler 0xD6069).
   It calls the header twin CA 0x409EA, then:
   r4 = hdr; r0 = u8[hdr+3]; bl 0xBC5D6 -> ctx r5 (header byte 3 selects the context/vap);
   then it scans table CA 0x106EFC (8-byte records {u16 type; u16 pad; u32 handler}, entries
   0x00FE -> 0xD5B40, 0x0101 -> 0xD5FA6, 0x0102 -> 0xD5F80, terminated by 0x1451) comparing
   **u16[hdr+0x14]**; then calls handler(ctx, u16[hdr+0x16], hdr+0x18, {hdr+0xC..0x13 as two
   stack words}).
2. **Type 0x101 handler CA 0xD5FA6**: body = third arg; it zeroes body[4..7], reads
   sub = u16[body+0], then scans **12-byte range table CA 0x106D64**
   ({u16 lo; u16 hi; u32 aux; u32 handler}; record 2 at 0x106D7C = 0x0320..0x0329, aux 0x7A,
   handler 0x66921; record 1 at 0x106D70 = 0x02BC..0x02C0, handler 0xEC7E9; more records above),
   accepts lo < sub < hi, and calls handler(ctx, body).
3. HCC message layout implied by 1/2: 12-byte HCC header, then a 12-byte payload prefix
   [0..7] two caller words, [8..9] internal type u16, [0xA..0xB] body length, [0xC..] body -
   because u16[hdr+0x14] = payload+8 and body = hdr+0x18 = payload+0xC.

Vendor host side (objdump of the shipped 2.4.15 hi5622v100_wifi.ko, local symbols):

* hmac_config_alg_send_event CA 0x60BB8 builds exactly that layout: two u32 caller words at
  payload[0..7], strh type -> payload+8, strh len -> payload+0xA, memcpy body -> payload+0xC,
  then hcc_msg_tx.  Call sites: CA 0x60D4C (type 0xFE, hmac_config_alg_param),
  CA 0xFB970 (type 0x102, wal_config_cali_cfg_param_host_entry),
  CA 0xFC450 (type **0x101**, wal_config_alg_cfg_param_host_entry CA 0xFC284).
* The type-0x101 body is the host cfg-param blob carried by the WAL cfg packet path:
  wal_config_process_pkt -> wal_config_process_entry CA 0xFC714, which branches on the packet
  type u16: 0x101 -> alg cfg param host entry, 0x102 -> cali cfg param host entry
  (0xFC7E0/0xFC7F4).  These host_entry functions are the vendor kernel's forwarding point for
  WAL cfg packets arriving from vendor user space.
* Body schema from the firmware handlers: [0..1] = cfg-param id; per-id payload above
  (0x2BD: [2] action, [0xA] value; 0x321: [0xA..0xF] MAC; 0x322/0x323: [0xC] class,
  [0xE..0x11] rate word, [0x12..0x13] word; 0x324: [0xA..] class list, [0x12] count).

---

## 4. HOST-MESSAGE PARITY: what the vendor sends, what our line sends

Our line (fire.log line 5; module d776407f, 104 params; ap_mlme=1 user_cfg=1 kick=1 ntm=1 svi=2)
posts these H2D families:

| family | ids | where in our tree | in round297-a46 |
| --- | --- | --- | --- |
| g0 id1 config event (key/len/body) | 0x07D1, 0x07D3, 0x07D4, 0x07D5, 0x07D7, 0x0077 | hi5622_ap_mlme.c hap_post_cfg_frame / hap_post_user_cfg | cfg_posts=6, refused=0 [V*] |
| txq / ctx-create / notify / kick | g0 id6 (mgmt), txq-addr, ctx-create, tx_kick_notify_vend | h2d_send.c | frames_sent=8 [V*] |
| WAL cfg event (group 2 id 0) | VAP_ADD/START/AP_START/... | h2d_send.c + vapstart_frames.c | line brings AP up [V*] |
| **HCC group 0 id 2 (alg cfg param, type 0x101)** | **0x2BD, 0x321, 0x322...** | **absent - no builder exists** | **never sent [V]** |
| g0 id10 scan-context band cfg (not this channel) | type 0x01, subtypes slot/arm | hi5622_band_cfg.c, param-gated (scan_band_cfg) | not sent on this line; handler CA 0x5FF64 writes scan state, not 0x1A6C18/0x1A8480 [V] |

Note: the tree already has one g0 direct-frame builder (hi5622_band_cfg.c, id 10), so the A48 builder can
reuse its header shape (group 0, alloc=1, dst 0, vap 0, tag 0x5A5A) - but the id-10 family is a
different firmware handler and does not write either target cell [V handler 0x5FF64 vs the id-2 chain].

Vendor 2.4.15 host gaps that are *not* this channel (A46 Stage 2, kept for ranking):
hmac_config_user_rate_info_syn CA 0x633E8 sends key 0x07D5 (0x90 B) with
body[2] = HE handle (mac_user_get_he_hdl), body[0x3C] = VHT handle, body[0x54] = HT handle,
body[0x80] = u8[user+0x29] nrates, body[0x81..0x8C] = u8[user+0x2A..0x35] rates,
body[0x8D] = u8[user+0x20] protocol mode;
hmac_config_user_info_syn CA 0x634C4 sends key 0x07D1 (16 B) with body[2]=u8[user+0x53],
body[3]=u8[user+0x54], body[4..6]=u8[user+0x22]/[+0x20]/[+0x21], body[7]=u8[user+0x3A], ...,
body[12] bit0 = u8[user+0x57] bit6.  Our driver fills AID/nrates/legacy-rates but leaves the
HE/VHT/HT handles and most mode bytes 0 [V from tree].  Those fields feed the firmware's
**per-user** ht/vht/he blocks (A46 3, user blocks all zero) - they do **not** write CA 0x1A6C18
or CA 0x1A8480 [V literal/writer census], so they are a real but *different* gap.

---

## 5. WHY THE A47 FIRE SEES sel=0 AND bmac=0 [I, high for the mechanism]

The fire is the first live witness of the two cells: sel=0x00/0x00/0x00/0x02 and
bmac=00:00:00:00:00:00 flag=0x00.  Both are exactly the never-written state of the two
host-cfg-param targets:
* the selector is only written by CA 0xEC7E8 (sub-key 0x2BD), and
* the block MAC/flag are only written by CA 0x66920 (sub-key 0x321/0x322/0x323),
and neither can be written by any message family our line emits.  A47's own fast-path cache is
already correct (cf1 = 14:ac:60:46:83:9d = umac1, f8 = 1), i.e. the client/user-1 state is
fine; it is the band-context cell that was never installed.  So bmac != cf1 (fast path cannot
match) and selector != 1 (the default request class is not the walk).  The 0x20 band-failure
signature then came from the *class actually dispatched*, and there are two live sub-cases that the
witness cannot separate:

* if the TXQ request carried an explicit req[+2]&3 == 1, class 1 ran the walk and the walk's
  pass-2 uid resolution fell to the hash path with bmac=0 (bucket = sum(0) & 0xF = 0; user0 MAC
  sums to 9, user1 to 6, so neither is in bucket 0) - yet the builder error bit 0x4 is absent, which
  is the open inconsistency already flagged in A46; [U]
* if the request carried req[+2]&3 == 0, the selector 0 routed it to class 0 (0xF0928) and the
  0x20 signature has another author than the walk - also [U] without a class-dispatch witness.

In both cases the *fix targets the same two writes*, and the A48 fire's deciders (sel, bmac, and
whether the walk's own state returns) separate the two sub-cases: if setting selector=1 flips the
outcome, the H5 alarm was real; if the fire still shows state 0x20 with sel=1 and bmac=MAC, the
residual is the walk/uid path and A46's pass-2 analysis applies.

---

## 6. RANKED HYPOTHESES / DECISION

1. **H-BANDCTX (primary, [I] high): the missing input is the HCC g0-id2 type-0x101 host cfg-param
   family** - ids 0x2BD (selector -> 1) and 0x321 (per-band block MAC).  Verified writer paths and
   verified vendor host builder; our line provably has no g0-id2 sender.  This is the only decoded
   way to write either cell, so it must be the missing lever.  Ranked first.
2. **H-IE (Stage 2, [I] medium): the 0x07D1/0x07D5 HE/VHT/HT-handle IE parity.** Real gap (user
   blocks zero) but [V] it cannot write the selector or the block.  It becomes the *next* lever
   after H-BANDCTX if the walk still fails at the filler/rate stage.  Do not fire it first.
3. **H-SVI ([U]): 0x0077/svi effect.** Unchanged from A46; not a writer of either cell.
4. **H-BOOT ([I] low): the firmware sets the selector itself at band init.** Refuted for byte+2:
   no other store exists in the image; the only writer is the host cfg-param handler.  (Byte +3's
   writer is also host-message driven, 0x2BE.)

Decision: build the default-off band-context lever (H-BANDCTX), keep the IE-parity lever for the
following round; the A48 fire is a decode-decider, not a functional guess.

---

## 7. MINIMAL DRIVER-ONLY FIX SPEC (params 104 -> 105)

One new module parameter, default 0 (off), e.g. ap_mlme_band_ctx (u32, 0644):
0 = unchanged accepted line; 1 = after the existing user-cfg family on association
(after the 0x07D5/0x0077 posts, same hap_post_* context, fail-closed), post two HCC **group 0 /
id 2** frames.  No other tree change is needed for a first fire; the H2D safety catalogue/validator
must gain one structural allowlist entry for the new builder (same pattern as the WAL family
validator), and the wire builder is a new helper in hi5622_ap_mlme.c (a sibling of
hap_post_cfg_frame).

Frame shape (12 B HCC header + 12 B payload prefix + body + 4 B pad):

    hdr[0]=0 (group 0), hdr[1]=H2D_ALLOC_NIBBLE, hdr[2]=0, hdr[3]=vap_id (0),
    hdr[4..5]=total u16, hdr[6..7]=2 (id), hdr[8..9]=0, hdr[10..11]=0x5A5A tag
    prefix[0..7]=0 (two caller words; firmware type-0x101 path ignores them [V])
    prefix[8..9]=0x0101, prefix[10..11]=body_len
    body[0..1]=cfg-param id, ... , pad 4 B

Post A (selector): body_len 16; body[0..1]=0x02BD; body[2]=0 (set); body[0xA]=1.
 -> firmware CA 0xEC7E8 stores selector byte+2 = 1 = default class 1 (band/data path).
Post B (block MAC): body_len 16; body[0..1]=0x0321; body[0xA..0xF]=STA MAC.
 -> firmware CA 0x66920 case 0x321 stores block+0xA4 = STA MAC, so the walk's fast path
    memcmp(class+0xF1, block6)==0 becomes true and returns class+0xF8 = 1.
Optional (do NOT include in the first fire - known-fields-only policy): 0x0322 class 0 with
body[0xC]=0 and body[0xE..0x11]=rate word, body[0x12..0x13] word -> installs the pass-1 validity
byte; pass 2 does not need it, and its rate-word semantics are still [U].

Safety: default off; posted only once per association per frame; any refusal counted/logged
("ap_mlme_band_ctx" marker + key), association not aborted; no firmware RAM write, no new MAC
register; header byte 3 = vap_id mirrors the proven g0-id1 frames (the g0-id2 handler's context
lookup CA 0xBC5D6 by hdr[3] is [U] but the same value works for the sibling group-0 frames).

**Warning to the fire owner:** this is the first time the line sends g0-id2 traffic.  If the
firmware's g0-id2 handler rejects it (H2D refused/desync counters) or the box misbehaves, stop -
do not send the probe twice; the frame is fail-closed in the driver.

---

## 8. FIRE PLAN (round298-a48)

Line: the A47 line byte-for-byte (module d776407f line: ap_mlme=1 user_cfg=1 verbose=1
assoc_fix=1 notify_late=1 svi=2, kick=1 ntm=1 dtm=2000, uc=1, budgets 8) + the new module
(params **105**) with ap_mlme_band_ctx=1.  Same attended cold boot, one module load, no rmmod,
recovery door armed, bench link PASS, working fail-closed UART capture; W =
build/linux-kbuild/waves/round298-a48.

ENTRY WITNESS (mandatory, same as A47): client authenticated+associated, a28_valid=1,
switch_sent=1, notify_sent>=2, handler_runs>=1, cfg_posts % 6 == 0 and cfg_refused == 0, one
"ap_mlme_band_ctx" dmesg line per frame (2 expected), no SKIPPED decider, no read fault.

PASS-STEP: builder submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND
msg1 >= 1 AND the client shows an EAPOL-Key RX witness.
PASS-FULL: CTRL-EVENT-CONNECTED.

DECIDER TABLE (round297 -> round298 expectations):

| row | A47 (round297) | expected A48 if H-BANDCTX is right | interpretation if not |
| --- | --- | --- | --- |
| decider2 sel (0x1A6C18+4*idx+2) | 0x00 | **0x01** | still 0 -> the g0-id2 type-0x101 frame did not dispatch: re-decode header byte/lookup 0xBC5D6 and the type field; no functional retry |
| decider bmac | 00:00:00:00:00:00 | **14:ac:60:46:83:9d** | still zero -> same dispatch failure (both frames share it) |
| decider flag (block+0xAA) | 0x00 | 0x00 (no 0x322 sent) | nonzero would be unexpected with only 0x321 |
| bctx hash | 0x00 | 0x06 (=sum(MAC)&0xF) | corroboration only; A47's bctx node row is not a dereferenced hash node (it printed the list-head CA as head and the head storage as node), so do not gate on it |
| cf1/f8 | client MAC / 1 | unchanged | - |
| tx_kick state/submit | 0x20 / 0 | **no 0x20, submit >= 1** (or a new state code) | if sel=1 && bmac=MAC && state still 0x20 -> the walk ran and failed in its own pass-2/uid path; next lever = H-IE (0x07D1/0x07D5 handles), do not retry in the same boot |
| A38 state bit | 0x20 | 0 or 0x1 | 0x4 -> builder error (class not found/other), 0x8 -> user error, 0x2 -> request pool; classify as before |

FAIL/INVALID/STOP: unchanged A28/A30/A33/A35/A37/A41/A43/A45/A47 gates; module pin/params mismatch
(must be 105), any decisive SKIPPED witness, no working UART capture = INVALID.  First H2D refusal /
desync on the g0-id2 frame = STOP (new message family, one observation per load).  Crash/reset ->
functional result unreadable, re-run the A44 4.3 A/B arms before further decode.

---

## 9. HONEST STATUS [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| selector = default sub-builder class, used iff req[+2]&3==0; 1 = class 1 = FUN_000EF2A8 (walk) | [V] | raw decode CA 0xEC8A8-0xEC95C + table CA 0x11674C |
| selector byte+2's only writer is CA 0xEC7E8 (ids 0x2BC-0x2C0, sub-key 0x2BD, body[2]/[0xA]) | [V] | full image literal/PC-relative census + raw decode 0xEC7E8-0xEC88E |
| per-band block's only writer is CA 0x66920 (range 0x320-0x329; 0x321 MAC, 0x322/0x323 flag+entry, 0x324 clear) | [V] | literal census of 0x1A8480 (0x66986/0x6699E/0x669DC/0x66A22 + walk 0xEF324 + read-only getter 0x66DA8) + raw decode |
| both handlers are reached through HCC g0-id2 -> hdr+0x14 type -> table 0x106EFC (type 0x101) -> table 0x106D64 ranges | [V] | raw decode 0xD6068, 0xD5FA6, table dumps at CA 0x106EFC/0x106D64 |
| vendor host builder hmac_config_alg_send_event CA 0x60BB8 (payload prefix 8+2+2+body) and type-0x101 sender CA 0xFC450 / WAL packet path CA 0xFC714 | [V] | objdump of rootfs-2.4.15 hi5622v100_wifi.ko (symbols present) |
| our line sends no g0-id2 frame (only g0-id1 cfg keys, txq/ctx/notify, g0-id6 mgmt, g2-id0 WAL) | [V] | driver builders (hi5622_ap_mlme.c/h2d_send.c) + h2d_catalogue + fire.log frames_sent=8 |
| the vendor runtime actually pushes 0x2BD/0x321 for each STA association (i.e. that this is the exact missing input, not merely the only writer path) | [I] high | the 0x2BD/0x321 consumers and writers are [V]; which vendor user-space event produces them at assoc is not decoded here |
| A47 sel=0/bmac=0 is the never-written state of those two cells | [I] high | consistent with the [V] writer census; the two sub-cases in section 5 are not separated by the A47 witness |
| A46 Stage-2 IE parity (0x07D1/0x07D5 handles) can fix the walk by itself | [I] low/medium | [V] it writes neither cell; it fills user ht/vht/he blocks and is the next lever after H-BANDCTX |
| the g0-id2 header byte3 context lookup (CA 0xBC5D6) and the two prefix words are safe/zero-OK for our frames | [U] | first A48 fire; refusal/counters/garbage selector would overturn |
| the 0x2BD value 1 is the correct band default class for this AP | [I] high | A47 decider expectation; the vendor's own host source for the value is [U]; fallback: post A (0x2BD=1) alone already writes the selector [V] |
| byte+3 (0x2BE) semantics / observed 2 | [U] | not needed for this fix |
| 0x322/0x323 rate-word semantics | [U] | not used in the first fire; pass 2 does not need validity |

---

## 10. REGENERATION / EVIDENCE

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin   # sha 7fc87e20...
    CA = file offset + 0x40000; Thumb raw decode with capstone 5.0.7
    # firmware decode ranges used:
    #   0xEC8A8-0xEC95C builder/class select; 0x11674C class table;
    #   0xEC7E8-0xEC8A8 selector writer; 0x66920-0x66A42 block installer;
    #   0xD6068-0xD6218 g0-id2 handler; 0xD5FA6-0xD6068 type-0x101 range dispatcher;
    #   0x106EFC table B (type -> fn, sentinel 0x1451); 0x106D64 table TB (range -> fn);
    #   0xEF2A8 walk (A46), 0xEF324/0xEF488 block literal
    # vendor host decode (symbols present):
    OD=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    KO=rootfs-2.4.15/lib/hisilicon/ko/hi5622v100_wifi.ko
    $OD -d $KO > /tmp/vendor_ko.dis
    #   hmac_config_alg_send_event 0x60BB8; wal_config_alg_cfg_param_host_entry 0xFC284 (send 0xFC450);
    #   wal_config_cali_cfg_param_host_entry 0xFB8B8 (send 0xFB970); wal_config_process_entry 0xFC714
    #   (type 0x101/0x102 branch 0xFC7E0/0xFC7F4); hmac_config_user_rate_info_syn 0x633E8;
    #   hmac_config_user_info_syn 0x634C4
    # fire evidence: build/linux-kbuild/waves/round297-a46/{a28/h2d_status.txt,box-out.log,fire.log,
    #   a28/dmesg.txt,a28/dp_tx_status.txt}
    # A38/A42/A44/A45/A46/A47 decodes: opensource/docs/incoming/wifi-emission-control/next/trackA/
