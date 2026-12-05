# A42 - the band stage decoded: what the HAL class-1 data sub-builder reads before it can fill the submit gate, and why the A41 fire stopped at state 0x20

STATUS: host-only Phase-A42 decode of lane wifi-emission-control, TrackA. No router/SSH/fire/device
contact; no driver-tree, fire-script, patch or firmware edit; no commit. This is the only file
written. Inputs: pinned firmware FIRMWARE.bin sha256
7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b (CPU0 image: CA = file offset +
0x40000), vendor module hi5622v100_wifi.ko md5 1745ef77e728c411cef1921af3dc8731 (2.4.15), the
accepted A37/A39/A41 driver tree /home/shibbityshwab/stockparity/tree, and the VALID capture pack
build/linux-kbuild/waves/round294-a40-run1/ (the A41 fire: fire.log, box-out.log,
a28/{dmesg,cfg80211_status,data_tx_status,dp_tx_status,dp_rings,dp_txq_table,h2d_status,dp_mac_ext,
rx_attrib}.txt) plus the A40 decode report. Code/data inside the image uses CA = file offset + 0x40000;
firmware RAM/BSS objects are named by their runtime CPU0 address (0x0010xxxx-0x0021xxxx), exactly as
the prior lanes and the driver's hi5622_fw_ram_read do. Grades: [V] re-derived here from a named
file/command, [V*] committed prior-lane datum cited (not re-derived), [I] inference, [U] needs a
runtime read or a missing decode.

---

## 0. THE ANSWER (one paragraph)

The A41 fire's decisive witness is not "the gate silently stayed empty" (A40's H2R wording): state bit
0x20 is set only by the CA 0x8F120 band-failure branch, and that branch runs only after the class-1
sub-builder on the builder's class table (CA 0xEF2A8 - a sibling copy of the same 8-class walk at
CA 0xCC7xx exists but is not in that table, section 2.7) wrote status[0]=status[1]=2 because its
rate-context walk failed on both passes; the scheduler then sends a band-stage notification (an 8-byte alloc, the HW register
CA 0x40030100 or the FUN_00102760 path), ORs 0x20 into the per-band state word and returns without a
submit. The walk can only pass if, for at least one rate class, (a) FUN_000EE49C(user,class) returns
nonzero - this is required in BOTH passes, the second pass drops only the validity-byte test and the
vap+0x144c fallback - (b) that class's per-(chip,band,rate) entry at CA 0x001A852C/0x001A852E is
valid==1 (first pass only), (c) the class's AC group byte u8[vap+0xdfd+0x14*group] is < 2, and (d)
FUN_000EE4D4 can fill the request (user object, per-class rate flag clear, peer object, band check); it
is the helper that sets req+0x22 bit 7, the scheduler's 0x3f80 gate. The fire shows status 2 on all
four scheduler passes and no 0x4/0x8 byte, so the builder itself succeeded but the rate-context fill
returned nothing; the most economical reading is that the per-user rate lookups are zero for all 8
classes (or that the helper's early branches block them all), because otherwise the second pass would
have passed without any validity-byte help. The host gaps that best explain this are the vendor
parity of the per-STA rate/band contexts: the vendor 0x07D5 body carries real HE/VHT/HT handle blocks
(58/24/44 B) that our line posts zeroed, its 0x07D1 body carries nonzero bandwidth/protocol fields that
our line posts zeroed, and the vendor sends the 0x0077 sta_vap_info_syn frame right after the 0x07D5
(frame + firmware worker CA 0x083E70: writes VAP AID/uapsd fields, a per-user AID table at CA
0x01064260, and fires an internal notification) which our line never sends at all. The next fire must
therefore (P0) add read-only witnesses for the exact rate-fill inputs and (P1) post the missing
vendor-parity 0x0077 frame behind a new default-off parameter; the witnesses then name the single
failing input instead of guessing.

---

## 1. WHAT THE A41 FIRE MEASURED (round294-a40-run1, VALID pack)

Source: fire.log:100-105, a28/h2d_status.txt, a28/data_tx_status.txt, a28/dp_tx_status.txt,
a28/cfg80211_status.txt, a28/dmesg.txt.

| witness | value | meaning |
| --- | --- | --- |
| vap0 schedule enable/count (CA 0x0015D7F8/9) | 0x01 / 0x01 | id 0x23 handler ran and wrote the HAL VAP object; FUN_0008F120 entered |
| id 0x22 handler runs (CA 0x001675B0) | 4 | the trigger handler ran 4x (one switch + 4 notify attempts; h2d notify_sent=4; the first notify was refused by announce_inflight, dmesg 55.726134) |
| handler seen flag (CA 0x001675B4) | 1 | handler's own byte store at state+8 (CA 0x8F70A) |
| scheduler submit count (CA 0x001675AC) | 0 | no request ever reached FUN_000B89C4 |
| scheduler state bits (CA 0x001675B8) | 0x00000020 | the CA 0x8F120 band-failure branch ran (section 2.5); NOT the silent gate skip (that leaves 0) and NOT a builder error (that adds 0x4) |
| direct-request flag (CA 0x001A8478) | 0 | id 0x22 used the scheduler path; payload[3..5] unused |
| user-1 MSDU cell (CA 0x010608B0) | {0x84477000, 4, 0} | ring + wptr published (4 EAPOL posts + 1 kick) but rptr frozen 0 |
| data-tx | posts=4 completed=0 eapol msg1=0; u1t0 rptr=0 | downstream of submit is never reached |
| A37 context witness | b29 (0x07D5 nrates cell, user+0x29)=0x0C; cfg_posts=10; cfg_refused=0 | the corrected 0x07D5 body was applied to firmware user AID 1 at CA 0x001270A0 |
| AP/VAP start | band_start=1 posted=1, vap_start_g0=1 posted=1, set_freq body {band=0 bw=1 ch=6}, vap_set_mac=1, chan_tx_cali=1 | the stock's captured AP-start band-config sequence is present (box-out.log:64-75) |
| ap_mlme wire | user_add=0 asoc_syn=0 user_cfg=10 host=1 (but dmesg 54.607898 proves the ap_mlme_user_add g0 id7 frame WAS posted; the counters count another arm) | user/peer creation and the whole 0x07D7/0x07D1/0x07D5/0x07D3/0x07D4 family are present (2 assoc rounds x 5 = 10) |
| timeline | ASSOC req 54.44/54.87, user_add 54.61, user family 54.71-54.82 and 55.40-55.53, switch 55.70, notifies 55.77/56.70/57.75/58.70, client DEL_STATION 59.73 | the four band-stage attempts happened 0.2-4.3 s after the rate family landed: the failure is deterministic, not a 1-shot race |

### 1.1 The one witness byte A40/A41 did not decode: handler_flag (u32 at CA 0x001675B4) = 1

The id 0x22 handler stores ONE BYTE 1 at state+8 (raw CA 0x8F708-0x8F70A: movs r2,#1; strb r2,[r3,#8]),
while the scheduler's band-failure notification path writes state+8=0 and state+9=status[1]=2
(CA 0x8F490-0x8F498, reached only when FUN_000961AE(u8[vap+0xd6f]) != NULL and the 8-byte notification
alloc succeeds). Because the handler byte-store leaves +9 alone, the fire's handler_flag u32 = 0x00000001
means byte +9 = 0: the scheduler took the early band-failure branch (the u8[vap+0xd6f] peer lookup
returned NULL, or the 8-byte notification alloc failed), not the full message path. This is a
notification-path fact only - it does not change the band-stage diagnosis - but it means the fire's
state word alone cannot distinguish "peer lookup failed" from "notification alloc failed", and it
confirms the branch wording of section 2.5. [I; a P0 byte dump of CA 0x001675B4 confirms it.]

### 1.2 What it proves

The H2D handlers ran (H4b refuted), the class/header path was correct (H3N refuted - only the class-1
sub-builder writes status 2), the builder body exists (H12O refuted) and the builder did not hard-error
(H12E refuted: no 0x4), the scheduler never submitted (H5/H6 not in path). The wall is inside the
class-1 rate-context fill: H2R, at the explicit-failure marker, not the silent gate skip.

---

## 2. THE BAND STAGE, INSTRUCTION BY INSTRUCTION [V]

### 2.1 Where it sits

A39/A40 chain, re-verified against the pinned image: id 0x22 handler CA 0x8F668 -> bind CA 0x8D19C ->
FUN_0008F120 (CA 0x8F120, the scheduler); per loop it calls FUN_000B80D8 (thunk CA 0xB80D8 -> HAL ctx
0x001747C4+0x150, installed at boot by CA 0x5B426) = the request builder CA 0xEC8A8; the builder
selects a class sub-builder from the table CA 0x11674C:
{0->0x0F0928, 1->0x0EF2A8, 2->0x0F07DC, 3->0x0F08B4, 4->0x0EFBF0, 5->0x0F085C, 6->0x0F063C, 7->0x0EC7BC}.
The line's req[+2]&3 is 0, so the selector is the per-band default u8[0x001A6C18+4*band+2]
(CA 0xEC94A-0xEC954); the A41 state marker points at the class-1 data sub-builder CA 0xEF2A8, which writes
status[0]=status[1]=2 on a rate-fill failure (CA 0xEF43C-0xEF442). A second copy of the same 8-class
walk exists at CA 0xCC7xx-0xCC8C8 (marker CA 0xCC8BE-0xCC8C4) but it is not in the class table, so it is
not reachable through the CA 0xEC8A8 class select; the residual question whether some table
sub-builder calls it is noted in section 2.7 (it does not change the fire reading: the class table is
the only route from the builder, and no 0x4 class-error bit exists).

### 2.2 The builder CA 0xEC8A8 (raw CA 0xEC8A8-0xECA2E)

1. arg check (0xEC8B4-0xEC8C8): chip == 0 and band <= 1, else log 0x15a and return 0x8B2D (=100).
   Both callers pass chip = u8[vap+0xd6c], band = u8[vap+0xd6d].
2. req reset (0xEC8DC-0xEC8E2): u8[req+0xb]=0, u8[req+0xc]=band; class select as above.
3. sub-builder call (0xEC918-0xEC920): (0, band, req, status_ptr) via BLX; the sub-builder gets the
   scheduler's status pointer as its 4th argument.
4. return handling (0xEC922-0xEC92E): r6 = sub-builder return; if the class-table match index r8 == 8
   or r6 != 0 -> log 0x179 and return r6 (the scheduler then sets state bit 0x4).
5. gate read (0xEC96A-0xEC972): ldrh r3,[req+0x22]; and r3,#0x3f80; cmp #0; beq 0xECA26 - if the
   sub-builder left bits 7..13 of req+0x22 zero, the builder cleans up and returns 0 (silent from its
   own point of view; the scheduler still sees the sub-builder's status byte).
6. if the gate is nonzero: per-band 12-bit sequence counter CA 0x001A6C18+4*band, written into req
   dword0 bits[15:4] and req+0xb (0xEC974-0xEC994); user = u16[req+0x92]&0xfff -> FUN_00094728 user
   object (null -> log, return 100); user-object[+0x1d] -> FUN_000BC5D6 band-object check (0xEC9D6);
   if u8[user+0x22]==10 set req+0x27 bits[2:1]; optional u16[req+0xe] = [r7] when the CA 0x001A6F?
   byte is 1 (0xECA12-0xECA24); release; return 0.

### 2.3 The class-1 data sub-builder CA 0xEF2A8 (raw 0xEF2A8-0xEF47A) - the band stage

Signature: (chip=0, band, req, status). Order of operations:

1. FUN_000EF150(chip, band, req, status) (0xEF2B6). The per-band TX-object/band-stage pre-builder:
   FUN_000A4FC8(chip,band) -> HAL VAP; FUN_000B7284(vap) ref; FUN_000D6BAC(vap,1,&obj); either
   FUN_000ECAF4(u16[obj+0xa0],u8[obj+0xa2],stackstruct) or FUN_000EE8C4(obj,stackstruct); then requires
   stackstruct byte[8]==1 (else return 0x8B2D); sets status[1]=4 (band stage); calls
   FUN_000EEC18(vap, stackstruct+4, u8[obj+0x163], status); if status[1]==3 calls FUN_000ED698; then
   FUN_000EEDFC(vap, obj, stackstruct, req) - which fills req+0x90..0xa6 and, on its success path, DOES
   set req+0x22 bits 7..13 = 1 (raw 0xEEE7E-0xEEE88) - then maps the class to its AC group, clears
   u16[vap+2*(0xb8+group)] (0xEF25C-0xEF262), checks u8[vap+0xdfd+0x14*group] and sets status[0]=1
   (group byte 0) or status[0]=0/status[1]=3. Any hard failure returns 0x8B2D -> builder -> state 0x4.
   The A41 fire did not take that path (no 0x4), so FUN_000EF150 succeeded.
2. gate clear: u16[req+0x22] bits7..13 = 0; status[0] = 0 (0xEF2CC-0xEF2DA); req+0x98 bits[5:0] = 0x20.
3. vap = FUN_000A4FC8(chip, band) (0xEF2E8). NULL -> log 0x1135, return 0x8B2D (state 0x4).
4. user-id lookup: FUN_00102A0C(0, vap, CA 0x001A8480 + 0x380*chip + 0x1c0*band + 0xa4, &u16)
   (0xEF312-0xEF334). It resolves a user id for this VAP/band (FUN_000FDDD8 per-chip object ->
   FUN_001028F4 -> out16). Nonzero return -> log 0x113d, return 0x8B2D. The A41 fire did not hit this
   either (no 0x4), so a user id was resolved.
5. 8-class rate walk (0xEF340-0xEF3D2). Class order = the 8 bytes at CA 0x0010B315 (literal CA 0xEF47C
   = 0x0010B315): {7, 6, 5, 4, 2, 1, 3, 0}. For each class r:
   - call FUN_000EE49C(user, r). If it returns 0, the class is only accepted when
     u8[vap+0x144c] - 1 < 3 (0xEF368-0xEF374); otherwise next class.
   - validity byte: u8[0x001A8480 + 8*(0x70*chip + 0x38*band + r) + 0xAE] == 1, i.e. for chip0/band0
     CA 0x001A852E + 8*r (0xEF376-0xEF388). != 1 -> next class.
   - AC group map (0xEF38A-0xEF3A0): r in {0,3} -> group 0; {1,2} -> 1; {4,5} -> 2; {6,7} -> 3.
   - flow-control byte: u8[vap+0xdfd+0x14*group] must be < 2 (0xEF3A4-0xEF3AE); >= 2 -> next class.
     This field is the per-AC queued-request count: FUN_000A7044 (CA 0xA7044) increments
     u8[vap+0xdfd+0x14*group] when it links a request into vap+0xdf4+0x14*group and decrements it on
     dequeue/retry (raw 0xA708C-0xA70A0, 0xA7154-0xA7160).
   - FUN_000EE4D4(user, r, CA 0x001A852C+8*r, req) (0xEF3CE). The filler: maps the class to group
     bVar17; user = FUN_000D6A1E(user); fails (returns 0 without touching the gate) when
     u8[user + r*0x20 + 0xf0] != 0 (rate class state busy, log 0x109d), when
     FUN_000961AE(u8[user+0x1d]) is NULL (peer object, log 0x10a3), and when the VAP/band check at the
     end fails (0x1077/0x1080). On success it fills req+0x21..0x33, req+0x90..0x9e, req+0xa6,
     req+0x2d etc. from the user/peer rate context and sets req+0x22 = (req+0x22 & 0xc07f) | 0x80
     (raw 0xEE63E-0xEE648; decompiled: *(ushort *)(param_4 + 0x22) = ... & 0xc07f | 0x80), i.e. gate
     bit 7. Only then does the sub-builder's gate test succeed.
   - first class that fills the gate -> step 6; else next class; if all 8 fail -> pass 2.
6. second pass (0xEF3D2-0xEF434) - only if the gate is still 0: same class order; for each class r:
   FUN_000EE49C(user, r) MUST return nonzero (the vap+0x144c fallback is gone), then the group byte
   must be < 2, then FUN_000EE4D4 fills. There is NO validity-byte test in pass 2 (raw
   0xEF3E8-0xEF430). First success -> gate check.
7. failure (0xEF43C-0xEF444): if the gate is still 0 after both passes: status[0]=2; status[1]=2;
   return 0. The builder's own return is 0; the scheduler reads status[0].

### 2.4 What the walk's inputs are (map, not guess)

- FUN_000EE49C(user, r) = u32 at chip-object CA 0x00167954 + 0x524 + 0x40*user + 0x20 + 4*r, through
  FUN_0008D18C(0) (= 0x00167954, literal at CA 0x8D198) and FUN_00052DC8 (CA 0x52DC8: base + user*0x40,
  +0x524 for user<128, a second block at 0xA4 for 128..145). Its sibling FUN_000EE854 reads the u16 at
  the same row +0x10+2*class. These are the firmware's per-user rate/TID context rows (0x40-byte
  stride); which firmware agent populates them is [U]. The host's TXQ publish writes the HOST table at
  the devVA (CA 0x00167954+0x2524; firmware worker CA 0x81444 stores that devVA - key 0x0320 TXQ
  address sync), not these firmware rows. The A41 fire's host-table read-back shows our driver's row
  fields: count=4 for u1t0, start-SN=0, bytes=0, bitmap=0 - and bytes (+0x20+4*tid) = 0 is exactly the
  slot FUN_000EE49C reads for class r if the firmware rows are mirrors of the host rows [I, unproven;
  witness needed].
- the valid-byte table: CA 0x001A852C + 8*r (u16 value at +0, u8 valid at +2, u8 at +3, u32 at +4)
  inside the per-(chip,band) 0x1c0-byte block at CA 0x001A8480 + 0x380*chip + 0x1c0*band. The block is
  memset and initialised by the band-init path (CA 0x5BE34-0x5BF48: block+0x160 channel-ish 0x78,
  block+0x162 chip, 8 list heads at +0x28..0xb8, rate defaults at +0x19c..0x1b0, block+0x198=1) but
  the +0xAC rate entries are NOT written by that path; which firmware path marks them valid is [U].
- vap+0x144c = CA 0x0015DE54 (vap0 = CA 0x0015CA08 from CA 0xA4FF4): the VAP rate-family/bandwidth
  configured byte; readers require it in 1..3 (CA 0xC75F0, the CA 0x8F120 path, the AP TX pump
  CA 0x92918, the request retry worker CA 0x4DBxx, the MAC command builder CA 0xB798C). No writer of
  this byte exists in the CPU0 image as a movw #0x144c store (17 movw sites scanned, all reads); it is
  set by a bulk config/copy path or by the other CPU, and its value is [U] - it needs a read-only witness.
- the per-AC flow byte CA 0x0015D805 + 0x14*g (g=0..3): queued-request count, must be < 2.
- user object for AID 1 = CA 0x001270A0 (base 0x00126D18 from CA 0x171514, stride 0x388 from
  CA 0x171518; A37 witness code, re-read in the A41 pack). The filler needs user+0x18 (u16 user
  id/idx), user+0x1d (peer idx), user+0x20 (protocol), user+0x29 (nrates, 0x0C measured), user+0x2a..
  0x35 (legacy rates), user+0x3a (assoc state), and the per-class 0x20-byte sections at
  +0xec/+0xf0/+0xf1/+0xfc (rate index, busy flag, flags, limit). Where those sections are built is [U].

### 2.5 The scheduler's band-failure branch (CA 0x8F120 raw 0x8F240-0x8F288)

After the request loop exits, the scheduler reads the sub-builder's status byte at [sp+12] and requires
it to equal 2 (0x8F252: ldrb r3,[sp,#12]; cmp r3,#2; bne 0x8F142 -> normal return 0). If 2:
1. u8[vap+0xd6f] -> FUN_000961AE (peer object). NULL -> log 0x25d, OR 0x20 into
   [0x001675AC + 0x10*band + 0xC] and return (0x8F25C-0x8F286).
2. else if status[1] <= 1 -> alloc 6/20 -> the 0x8F400 path; if status[1] > 1 (our case, =2) ->
   FUN_00102822(8,6) alloc; on success build an 8-byte notification (writes the peer byte, the band,
   status), free it, write HW register CA 0x40030100 (literal 0x8F524) and FUN_000C1D70(8), or on
   failure FUN_00102760; in the no-direct path FUN_00102760 is called and its result logged; then
   OR 0x20 and return.
3. the message path (alloc succeeded, and at 0x8F49A u8[CA 0x001A8478]==1) writes state+8=0 /
   state+9=2 before the notification; the early path does not (section 1.1).
In all cases the scheduler returns 0 to the id 0x22 handler, which then increments handler_runs and sets
state+8=1. Consequence: state bit 0x20 is a one-to-one marker of "class-1 rate fill failed", with the
notification outcome in bit 9 of the u32 at 0x001675B4. It is not a separate "band/peer list error" and
there is no other writer of 0x20 in CA 0x8F120.

### 2.6 Correction to A40 section 3.3/5 and to the A41 rung text

- A40 wrote the gate test as "gate == 0 -> skip to loop-continue: NO status bit is set" and then listed
  0x20 as "band/peer-list error". That is only half right: the gate==0 skip is silent FOR THE BUILDER,
  but the class-1 sub-builder has already written status[0]=2, which the scheduler reads after the loop
  and converts into state 0x20. The silent-gate-skip case (state 0) can only come from a class
  sub-builder that returns with gate 0 WITHOUT writing status[0]=2 (e.g. the FUN_000EF150 early-failure
  path that returns 0 and clears the gate, or a class-2..7 sub-builder); it is not what produced the
  A41 fire.
- A40's fire-plan FAIL row "vap 1/1 AND handler_runs>=1 AND submit==0 AND state==0 -> H2R confirmed"
  must be split: state==0 = silent gate skip (H2R-silent); state==0x20 = H2R confirmed with the rate
  fill's explicit failure marker (this fire). Both are H2R, but the deciders differ (the new band-stage
  witnesses).
- A40 section 3.4's precondition list is directionally right but incomplete: it omitted (i) the second
  pass (which needs FUN_000EE49C != 0 but NOT the validity byte), (ii) the per-AC group byte < 2
  flow-control test, and (iii) that the first-pass fallback is vap+0x144c, not the user rate table. The
  narrowed logic is in section 2.3.

### 2.7 A second copy of the same walk (CA 0xCC7xx) and the residual question

A scan for the status[0]=status[1]=2 marker (movs r3,#2 followed by strb r3,[rX,#0]; strb r3,[rX,#1])
finds exactly two writers in the CPU0 image: CA 0xEF440 (the class-1 sub-builder decoded above) and
CA 0xCC8BE-0xCC8C4, inside a second 8-class rate walk that also calls FUN_000EE49C (CA 0xCC8EC), tests
u8[user+r*0x20+0xf0] (CA 0xCC8F8) and the AC group byte u8[vap+0xdfd+0x14*g] (CA 0xCC91A) - a
byte-for-byte sibling of the class-1 walk, likely the variant used for the other chip/band direction or
by another HAL caller. Its function start and callers were not enumerated in this session; it is not one
of the eight entries the CA 0xEC8A8 builder can select (table CA 0x11674C), so on this path it is
reachable only if one of those eight calls it. Residual [U]: enumerate the callers of the CA 0xCC7xx
walk. This does not change the A41 classification (the builder's selector table is the only route from
CA 0xEC8A8 and the fire carries no class-error bit), but the state-0x20 marker identifies "a
class-1-family rate fill failed" rather than uniquely "the CA 0xEF2A8 function executed". The P0 witness
line covers both, because it reads the shared rate tables both walks consume.

---

## 3. THE MISSING-INPUT TABLE

Every read between the user stage (state 0x8) and the submit is listed. "Our state" is what the A41 pack
proves and what the driver tree posts.

| # | input | where read in firmware (CA) | vendor host source / path | our state | grade |
| --- | --- | --- | --- | --- | --- |
| 1 | chip==0, band<=1 | 0xEC8B4 | vap+0xd6c/0xd6d from VAP add/start (key 0x0064/0x0065) | vap0/band0, AP up on 2437; handlers ran | [V] present |
| 2 | class selector (req[+2]&3; default u8[0x1A6C18+4*band+2]) | 0xEC8E4-0xEC960 | class derived by the MAC from the TXQ/data path | class-1 ran (status 2 marker) | [V] present |
| 3 | FUN_000EF150 band/TX-object build (band object, per-band lists, status[1]=4) | 0xEF2B6-0xEF30A | vap start + band start + 0x07D1/0x07D5 rate contexts | succeeded (state has no 0x4) | [V] present |
| 4 | user-id resolution FUN_00102A0C over CA 0x001A8480+block | 0xEF312-0xEF334 | user exists after g0 id7 user_add | succeeded (no 0x4); user AID1 object CA 0x001270A0 | [V] present |
| 5 | FUN_000EE49C(user,class) per-user rate/TID context value, CA 0x00167954+0x524+0x40*user+0x20+4*class | 0xEE49C (called 0xEF35E, 0xEF3E8) | which fw agent populates the firmware rows is [U]; the vendor host writes the host TXQ table at the devVA (key 0x0320 sync), not these rows | host table row u1t0 count=4, sn=0, bytes=0; firmware row value unmeasured | [U] value; [V] our bytes=0 |
| 6 | per-(chip,band,rate) valid byte CA 0x001A852E+8*class and the u16/u32 pieces of the 8-byte entry at CA 0x001A852C+8*class | 0xEF376-0xEF388 (valid), helper 0xEE4D4 (entry) | populated by the fw band/rate setup [U writer]; ultimately fed by the 0x07D5/0x07D1 per-STA rate contexts | unmeasured | [U] |
| 7 | vap+0x144c rate-family/bw state, CA 0x0015DE54, must be 1..3 for the first-pass fallback | 0xEF368, 0xC75F0, 0x92918, 0x4DBxx, 0xB798C | set by channel/bandwidth config; our line posts the stock band sequence (key 0x0052 body {band=0,bw=1,ch=6}, 0x003C, 0x0065, 0x0242) | posted (box-out:64-75); fw value unmeasured (no writer found in the CPU0 image) | [V] posted / [U] value |
| 8 | per-AC queued-request count u8[vap+0xdfd+0x14*group] < 2, CA 0x0015D805+0x14*g | 0xEF3A4-0xEF3AE | fw-internal (FUN_000A7044 adds/removes queued requests) | no request was ever submitted, so expected 0; unmeasured | [U] |
| 9 | FUN_000EE4D4 filler preconditions: user object, u8[user+class*0x20+0xf0]==0, peer FUN_000961AE(u8[user+0x1d]) != NULL, VAP/band check | 0xEE4D4-0xEE860 | user object built by g0 id7 user_add + 0x07D1/0x07D5 | user_add posted (dmesg 54.607898); the rate-class sections at user+0xec.. are unmeasured | [U] |
| 10 | user object rate content: +0x20 proto, +0x29 nrates=0x0C [V measured], +0x2a..0x35 rates, +0x50 HT 44-byte block, +0x7C VHT 24-byte block, +0x94 HE 58-byte block, +0x3a/+0x3b/+0x3c/+0x3d | 0x07D5 worker 0x83F4C, 0x07D1 worker 0x87C54, setters 0xFE450/0xFE48C/0xFE504/0xFE4B4 | vendor 0x07D5 builder CA 0x633E8: handles from mac_user_get_he/vht/ht_hdl; 0x07D1 builder CA 0x634C4: body [2]/[3]/[4..6]/[8]/[9]/[10]/[11]/[12] from its mac_user struct | OUR 0x07D5 POSTS THE HE/VHT/HT BLOCKS ALL ZERO; OUR 0x07D1 POSTS [2]/[3]/[4..6]/[8]/[9]/[10]/[11]/[12] ZERO (A37 bodies; only AID + assoc state nonzero) | [V] gap |
| 11 | 0x0077 sta_vap_info_syn: firmware worker CA 0x083E70 writes vap+0x3e0=AID(u16), the per-user AID row at CA 0x01064260+0x50*user+8 bits[10:0], vap+0x3e4=uapsd, vap+0x18c bit1, and calls FUN_0008E51A; the vendor sends it as the 4th frame of the assoc user-sync (hmac_process_assoc_rsp_user_sync CA 0x547A8, call 0x54804, right after the 0x07D5) | 0x83E70 | vendor 0x63704 hmac_config_sta_vap_info_syn: body {AID, uapsd, mac_vap_get_txopps}, 4 B, g0 id1 key 0x0077 | OUR DRIVER NEVER POSTS 0x0077 AT ALL (no builder, no param; grep of the tree: 0 hits) | [V] gap |
| 12 | per-AC group/qos state used later by the MAC request (band start 0x0065/0x0242, EDCA key 0x006D) | not the first wall | vendor AP start | our line posts the stock AP-start sequence | [V] present |

Bottom line: inputs 1/2/3/4/12 are measured present; 5/6/7/8/9 are unmeasured and must be witnessed;
10/11 are proven host gaps (zeroed bodies / a frame never posted).

---

## 4. VENDOR-PARITY SEQUENCE COMPARISON [V module, V fire]

### 4.1 After association (the window the band stage runs in)

Vendor AP host, hmac_process_assoc_rsp_user_sync (module CA 0x547A8-0x54810, disassembled here):
cap_syn (0x07D7, 0x63344) -> if ok info_syn (0x07D1, 0x634C4) -> if ok rate_info_syn (0x07D5,
0x633E8) -> if ok sta_vap_info_syn (0x0077, 0x63704, body = 4 B {AID, uapsd, txopps}) -> optional
proxy-sta sync. Each step is gated on the previous one's success. Body sources decoded from the
builders:
- 0x07D5 (0x633E8): body[0..1]=u16[user+0x18] (AID), body[0x02..0x3B]=mac_user_get_he_hdl(user) (58 B),
  body[0x3C..0x53]=mac_user_get_vht_hdl (24 B), body[0x54..0x7F]=mac_user_get_ht_hdl (44 B),
  body[0x80]=u8[user+0x29] nrates, body[0x81..0x8C]=user+0x2a legacy rates, body[0x8D]=u8[user+0x20]
  protocol. Matches the firmware 0x07D5 worker byte-for-byte (0x83F4C: FE450 copies body+0x54 44 B to
  user+0x50; FE48C copies body+0x3C 24 B to user+0x7C; FE504 copies body+0x02 58 B to user+0x94;
  user+0x29=body[0x80]; user+0x2A=body[0x81..]; user+0x20=body[0x8D]).
- 0x07D1 (0x634C4) [V* A36]: body[2]=user+0x53 cur bw, [3]=user+0x54 avail bw, [4..6]=user+0x22/0x20/
  0x21 protocol modes, [7]=user+0x3A assoc state, [8]/[9]=user+0x3B/0x3C, [10]=(user+0x44>>4)&1,
  [11]=user+0x3D state, [12] bit0=(user+0x57>>6)&1. The firmware 0x07D1 worker 0x87C54 stores
  body[8]/[9] via FE4B4 to user+0x3b/+0x3c, and builds the 44-byte HT block it copies to user+0x50
  from a stack struct patched with body[2]/[3]/[12].
- 0x0077 (0x63704): body = {u16 AID from vap+0x3e0, u8 uapsd from vap+0x3e4, mac_vap_get_txopps(vap)
  byte}; 4 B. Firmware worker 0x83E70 (literal CA 0x01064260 confirmed): AID -> vap+0x3e0 and the
  per-user AID row 0x01064260+0x50*user+8; uapsd -> vap+0x3e4; body[3] bit0 -> vap+0x18c bit1; if
  u8[vap+4]==1 calls FUN_0008E51A(vap).

Our line (A41 pack, dmesg 54.61-55.53, box-out:502): user_add g0 id7 + 0x07D2 state 1->3 + the five
family frames, twice (10 posts, 0 refused). 0x0077 is ABSENT. The 0x07D5 HE/VHT/HT blocks and the
0x07D1 bandwidth/protocol fields are posted as ZEROS. The A37 witness nrates=0x0C proves the 0x07D5
worker applied the body (a user object exists at CA 0x001270A0 and body[0x80] landed), but it proves
nothing about the handle blocks (all-zero bodies also "apply").

### 4.2 After a ring push / before the fetch

Vendor: the host writes the TXQ row (hmac_update_user_tid_txq_table, module CA 0x1B294: count, start-SN,
bytes, bitmap at host-table +0x524+0x40*user) and then sends the per-push g0 id 0x22 notify
(hmac_check_tx_sched_notify six call sites incl. the TX-completion/publish path 0x1C5F8; payload
[3..5]=0 from the memset(8) builder 0x1ADC0) [V* A40, re-cited]. Our A41 line sends the switch once + a
notify after every user-keyed post: h2d notify_sent=4, handler_runs=4 - the cadence worked and is not
the wall [V fire]. What the vendor does after the first fetch (completion consumer, rate/BA update) is
not in the path yet.

### 4.3 Band/channel state

Our line posts the stock's captured AP-start band-config sequence (set_freq key 0x0052 body
{band=0, bw=1, ch=6}, key 0x003C, VAP start 0x0065, band start 0x0242) [V box-out]. The firmware's own
per-band rate block is initialised in that path (CA 0x5BE34-0x5BF48), but the 0x07D5/0x07D1 user rate
contexts are the only host input that can mark per-user rate classes usable, and those are the frames we
post zeroed. The 0x0077 frame is the only vendor host frame in the whole assoc window that we do not
send at all.

---

## 5. RANKED HYPOTHESES (H2R sub-causes, then the rest)

| # | hypothesis | grade | evidence / what would refute it | decider |
| --- | --- | --- | --- | --- |
| H2R-1 | the per-STA rate context is empty: FUN_000EE49C returns 0 for all 8 classes (firmware per-user rate/TID rows all zero), so both passes fail; the zeros trace to the 0x07D5 HE/VHT/HT handle blocks being posted as zeros and/or the host TXQ row bytes field being 0 | LEADING [V gaps, I cause] | the 0x07D5 worker only stores nrates/legacy rates/proto from the body, and the handle blocks (user+0x50/+0x7C/+0x94) are filled ONLY by the body blocks (FE450/FE48C/FE504) - our bodies are all zero [V]; the fire is deterministic 4/4 over 4.4 s [V]; the second pass REQUIRES FUN_000EE49C != 0 and it failed too [V decode] | P0 witness #5 (rate rows u0/u1) and #6 (valid bytes) plus user-object blocks #10; then the fire's submit result under P1 |
| H2R-2 | the missing 0x0077 sta_vap_info_syn is the missing band-stage input: its worker writes the VAP AID/uapsd fields, the per-user AID row at CA 0x01064260, and fires an internal notification right before the scheduler's first notify window | HIGH [V gap, I cause] | it is the only vendor host frame of the assoc user-sync we never post [V]; its worker is in the same VAP/band block family the class-1 sub-builder uses; but no decoded band-stage read in section 2 reads the fields it writes, so it is more likely a prerequisite/ordering input than a direct one | P1 fire: if posting it alone flips submit>=1, confirmed; otherwise the P0 witnesses classify H2R-1/H2R-3 |
| H2R-3 | the VAP rate-family/bw state vap+0x144c (CA 0x0015DE54) is 0, and with H2R-1's zero lookups the first pass falls through (the second pass still needs the lookups, so H2R-3 alone cannot explain the fire) | MEDIUM [U value] | no writer of the byte exists in the CPU0 image (17 movw sites, all reads); it is set by a bulk config path, and the A41 band/vap start sequence is present [V]; if it were 1..3 the first pass would still need the validity byte and the helper | P0 witness #7 |
| H2R-4 | flow-control: every class's AC group count u8[vap+0xdfd+0x14*g] >= 2, so the helper is skipped after a nonzero lookup | LOW-MEDIUM [U] | no request was ever submitted by this line, so the queues should be empty; but mgmt TX queueing could have touched the group counters | P0 witness #8 |
| H2R-5 | the helper FUN_000EE4D4 early-returns for every class (user+class*0x20+0xf0 != 0, or peer FUN_000961AE(u8[user+0x1d]) NULL) | LOW-MEDIUM [U] | user_add + 0x07D2 state 3 are posted and the user object exists [V]; the scheduler's own fallback peer lookup u8[vap+0xd6f] apparently failed (handler_flag byte+9=0, section 1.1), which hints the VAP-to-peer linkage may be incomplete, but that fallback field is a different field from user+0x1d | P0 witnesses #9 and the user-object dump |
| H2R-6 | race: the notify arrived before the rate context was ready | LOW [refuted-ish V fire] | four attempts at 55.77/56.70/57.75/58.70, each 0.2-4.3 s after the family posts; all four failed identically; a race would have to persist across 4.4 s on a local context write | n/a |
| H3N | class/header encoding is wrong | REFUTED [V] | the class-1 sub-builder ran (the builder's class table maps selector 1 there; its failure marker is status[0]=status[1]=2; the sibling walk at CA 0xCC7xx is not in the table); the builder accepted chip/band and the resolved user id; the failure is inside the rate fill, not class selection | n/a |
| H12E | builder hard error (0x4) | REFUTED [V fire] | state has no 0x4; FUN_000EF150 and FUN_00102A0C returned 0 | n/a |
| H12O | builder body missing | REFUTED [V* A40] | CA 0xEC8A8 installed at boot | n/a |
| H4b | H2D frames not dispatched | REFUTED [V fire] | vap 1/1, handler_runs=4 | n/a |
| H5 / H6 | SMAC bind / submit-path failure | NOT IN PATH [V fire] | submit=0; the builder never reached FUN_000B89C4 | if submit>=1 and rptr=0 later |
| H-NEW | the host TXQ publish must also update the firmware-side per-user rows (a 0x00D8/other H2D sync) and our line only writes the host table | OPEN, LOW [U] | the firmware reads CA 0x00167954+0x524 rows; the host writes the devVA table; which agent mirrors them is undecoded; our per-user bytes field is 0 in the fire, which is the slot FUN_000EE49C reads if the rows are mirrors [I] | P0 witness #5 compares the firmware row value with the host row we wrote |

---

## 6. MINIMAL FIX SPECIFICATION (driver-only, default-safe)

### P0 - read-only band-stage witnesses (REQUIRED; no functional change)

Add one read-only status line (family: h2d_status, or a new data_tx_status row) built only from
hi5622_fw_ram_read with the existing bounds/armed checks. Print SKIPPED when the window is not
programmed, the VAP/user is not found, or a read is out of range; a SKIPPED decider makes the fire
INVALID, not a FAIL. Suggested line (CA values are for chip0/band0; band and AID are read from the live
AP state):

  bandstage: vap144c=0x.. grp=0x........ d6f=0x.. | rate_valid=0x........ | rate_entry=0x... (8x)
             | urow0=0x........ urow1=0x........ | usr18=0x... usr1c=0x.. usr20=0x.. usr29=0x..
             | ht[0x50..0x7c)=.. vht[0x7c..0x94)=.. he[0x94..0xce)=.. | cls=<8x {ec,f0,f8,fc}>

Exact reads (all read-only, no writes, no locks):
1. VAP: CA 0x0015CA08 is vap0; print u8 CA 0x0015DE54 (vap+0x144c rate-family byte; also the u32 around
   it), u8 CA 0x0015D777 (vap+0xd6f, the scheduler's fallback peer index), the 4 bytes CA 0x0015D805,
   0x0015D819, 0x0015D82D, 0x0015D841 (per-AC group counts; must be <2), and the corrected schedule
   witnesses already in the A41 line (enable/count at 0x0015D7F8).
2. Band-block rate entries: for r=0..7 read u32 CA 0x001A852C+8*r and u32 CA 0x001A8530+8*r; the valid
   byte is byte 2 of the first u32 (CA 0x001A852E+8*r). Print the raw u32s so the decode is auditable
   (valid = (word>>16)&0xff, low16 = helper u16, second u32 = rate value).
3. Per-user rows: for user 0 and 1 read the row base CA 0x00167E78 + 0x40*user; print the 8 u32 at
   row+0x20+4*r, plus the u16 count at row+2*tid and the row timestamp for cross-check with the host
   table (this settles the "mirror or not" question in data, not by inference).
4. User object for the associated AID (resolve exactly as the A37 witness does: meta CA 0x171510:
   count@+0, stride@+4, base@+0x14; bitmap ptr at 0x171518; obj = base+stride*aid): print the u32 at
   +0x18, +0x1C, +0x20, +0x24, +0x28, the u16 at +0x3A, bytes at +0x3B..+0x3D, the HT block
   [user+0x50,0x7C), VHT [0x7C,0x94), HE [0x94,0xCE), and for r=0..7 the u32 at +0xEC+0x20*r,
   +0xF0+0x20*r, +0xF8+0x20*r, +0xFC+0x20*r.
5. VAP 0x0077 fields: u16 CA 0x0015CA08+0x3e0 (AID), u8 +0x3e4, u8 +0x18c, u16 +0x3e2 - the "was the
   0x0077 worker effect present" witness for P1 (expected: before P1 the AID field is 0/stale; after P1
   it equals the client AID).

All of P0 is inert: it only adds read-only prints behind the existing "window armed" gates and does not
touch the accepted line (data_tx_kick=0 / ap_mlme_user_cfg line unchanged).

### P1 - the vendor-parity missing input (new default-off parameter; the only functional change)

Add a new parameter ap_mlme_sta_vap_info (uint, default 0; only consulted inside hap_post_user_cfg when
ap_mlme_user_cfg=1), and when set post the vendor's 0x0077 frame immediately after the 0x07D5 in the same
five-frame family loop:
- carrier: the proven g0 id1 config-event shape (header 12 + token 8 + key 2 + len 2 + body + pad 4),
  exactly the existing hap_post_user_cfg wire builder; key 0x0077; len 4; body = {AID lo, AID hi,
  uapsd=0, txopps=0}; pad 4 x HSOP_CFG_PAD_VALUE; fail-closed (counted/logged; association never
  aborted). The firmware worker CA 0x083E70 only consumes body[0..1] (AID), body[2] (uapsd) and body[3]
  bit0 (VAP flag), so zeros in the last two are decoded-safe [V].
- default 0 = byte-identical accepted line (the family loop does not gain a post); the A37/A39/A41 gates
  and the kick path are untouched. params 103 -> 104, build gate EXPECT_PARAMS 104, KATs and the host
  frame/gate harness updated for the new frame (one extra exact message).
- Also (same new parameter, [I] grade): complete the 0x07D1 body vendor parity by setting body[2]=cur_bw
  =1, body[3]=avail_bw=1 for the 20 MHz AP (the stock band-config bodies use bw=1 for 20 MHz; our
  current bodies post 0 and A36's "0 = 20 MHz" comment is unproven). Keep this in a separate sub-lever
  (ap_mlme_sta_vap_info=2) so the two effects can be separated in one boot: 1 = 0x0077 only, 2 = 0x0077
  + 0x07D1 bw fields. Do NOT guess the HT/VHT/HE handle blocks in this fire: the 44/24/58-byte layouts
  have not been decoded - that is the A43 decode if the witnesses point there.

NOT recommended: the H5 shadow publish (refuted [V* A40]; it does not touch this stage) and any 0x07D5
handle-block guess (the layouts must be decoded from the assoc IEs first).

---

## 7. FIRE PLAN round295-a42

Line: the A41 line exactly (F1b image, rung lineage round293-a38, 103 -> 104 params) + this module +
data_tx_kick=1 data_tx_notify_mode=1 data_tx_user=1 ap_mlme_user_cfg=1 ap_mlme_sta_vap_info=2
h2d_send_budget=8 (the P0 read-only witnesses are unconditional but SKIPPED-safe). One attended cold
boot, one module load, no rmmod/reload; recovery door armed, bench link PASS, UART read-only; keep every
A28/A30/A33/A35/A37/A41 gate/verdict block. Wave round295-a42.

ENTRY WITNESS (mandatory): u1t0 cell ring != 0 and wptr >= 1 (CA 0x010608B0); switch_sent=1;
notify_sent >= 2; handler_runs >= 1; the corrected A40 witnesses present and not SKIPPED; every new
band-stage witness cell not SKIPPED; cfg_posts % 5 == 0 && cfg_refused == 0 (A37 rule); and the P1 post
visible in dmesg as one ap_mlme_user_cfg line with total 48 B (key 0x0077) in each assoc family. A
SKIPPED decider -> INVALID (do not substitute a guess).

Deciders (all read-only): the corrected A40 witnesses (vapsched 1/1, handler_runs, submit, state,
direct_flag), the P0 band-stage witnesses, and the 0x0077 VAP-field witness (vap+0x3e0 == client AID
after P1).

PASS-STEP: submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND msg1 >= 1 AND
the client log shows an EAPOL-Key RX witness in the same window.
PASS-FULL: CTRL-EVENT-CONNECTED (the 4-way completes).
PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> the next wall is on-air/rate/RX;
record, no retry in the same boot.

FAIL classification (with the corrected witnesses as deciders):
- submit=0 AND state=0x20 AND the band-block valid bytes are 0 for all 8 classes AND the user rate rows
  are 0 -> H2R-1 confirmed (the per-STA rate context is empty): next decode A43 = the 0x07D5 HT/VHT/HE
  handle block layouts from the assoc IEs + the per-band valid-entry writer.
- submit=0 AND state=0x20 AND the valid bytes are 1 for some class AND the user rows are 0 AND
  vap+0x144c is 0 -> H2R-3 (VAP rate-family state): next decode the band/vap config field that sets
  vap+0x144c (bulk-copy writer).
- submit=0 AND state=0x20 AND the group counters are >= 2 -> H2R-4 flow-control: re-run with the AC
  queues drained (no kick during the family window) before any further decode.
- submit=0 AND state=0x20 AND the user object's per-class rate sections are nonzero/garbage -> H2R-5
  (helper early-return): decode the user rate-class installer.
- submit=0 AND state==0x00000000 -> the silent gate skip (a different class path): re-read the class
  selector from CA 0x001A6C18 and the status-byte path before anything else - do not label it H2R-1.
- state & 0x4 -> builder error (re-check chip/band and FUN_000EF150); & 0x8 -> user object; & 0x2 ->
  request pool.
- submit >= 1 AND u1t0 rptr still 0 -> the wall moves to the SMAC/queue side (H5/H6 lead); no host
  shadow write.
INVALID: any standard A28/A30/A33/A35/A37/A41 gate failure; module pin/sha/params mismatch; entry
witness missing; any decisive witness SKIPPED; class-control verdict used as evidence.
STOP: unchanged from A33/A35/A37/A39/A41 (no reload; a failed table read-back closes the lane; page/mask
drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion poll per load).

---

## 8. HONEST STATUS [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| state 0x20 is written only by the CA 0x8F120 band-failure branch after the class-1 sub-builder wrote status[0]=2; the silent gate skip leaves state 0 | [V] | raw 0x8F244-0x8F288 (status==2 test, ORR #0x20 on two paths) and 0xEF43C-0xEF442 (status 2 write); overturned only by a runtime dump showing another writer at 0x8F2xx |
| a class-1-family rate walk ran and wrote its status-2 marker in the A41 fire | [V decode + I fire] | two writers of status[0]=status[1]=2 exist (0xEF440 in the CA 0xEF2A8 walk; 0xCC8BE in the sibling walk of section 2.7); the CA 0xEC8A8 class table routes selector 1 to CA 0xEF2A8 and no class-error bit exists; the A41 state is exactly 0x20 with no 0x4/0x8 |
| the walk requires FUN_000EE49C != 0 in BOTH passes; the validity byte only in pass 1; the group byte <2 in both; FUN_000EE4D4 sets req+0x22 bit 7 | [V] | raw 0xEF340-0xEF434 + the decompiled FUN_000EF2A8 (retrieved from /tmp/ghfw/dump.c) |
| the class order is {7,6,5,4,2,1,3,0} from CA 0x0010B315 | [V] | literal CA 0xEF47C = 0x0010B315 + a byte dump at that CA |
| the valid-byte/entry addresses are CA 0x001A852E+8*r / 0x001A852C+8*r for chip0/band0 | [V] | literals CA 0xEF488=0x001A8480 and 0xEE498=0x001A7D10 + the 0xAE/0x81E/0xAC/+4 address arithmetic in the code |
| the per-user rate value FUN_000EE49C reads is at chip_obj 0x00167954+0x524+0x40*user+0x20+4*r | [V offsets] | raw FUN_0008D18C (literal 0x00167954), FUN_00052DC8, FUN_000EE49C |
| vap+0x144c is read-only in the CPU0 image (no movw #0x144c store among 17 sites) | [V] | movw-immediate scan of file 0..0xD7BC4; the 17 sites are reads (0x4DBxx, 0x5A49C, 0x628B4, 0x64502/0x64564, 0x748D4, 0x92918/0x929C6/0x92A28, 0xB798C, 0xC75F0, 0xEE826, 0xEF368, 0xF9FC6) |
| the vendor sends 0x0077 right after the 0x07D5 at assoc; body = {AID, uapsd, txopps}; 4 B | [V module] | module 0x547A8-0x54810 and 0x63704-0x6374C; disassembly in section 4.1 |
| the 0x0077 firmware worker writes vap+0x3e0/+0x3e4/+0x18c and CA 0x01064260+0x50*user+8 | [V raw] | raw 0x83E70-0x83EE8 + literal 0x01064260 at CA 0x83EF0 |
| our driver never posts 0x0077 | [V] | grep of /home/shibbityshwab/stockparity/tree (0 hits); the A41 dmesg family posts are the five known keys only |
| our 0x07D5 posts the HE/VHT/HT handle blocks as zeros and 0x07D1 posts the bandwidth/protocol fields as zeros | [V] | driver hap_post_user_cfg bodies (hi5622_ap_mlme.c:585-645); vendor builder sources 0x633E8/0x634C4; firmware setters FE450/FE48C/FE504/FE4B4 |
| the A41 family + user_add + state sync all landed; the failure is deterministic 4/4 over 4.4 s | [V fire] | dmesg 54.61-55.53, 55.70-58.70; h2d notify_sent=4/handler_runs=4 |
| the handler_flag u32=1 implies the scheduler's band-failure notification path did not write state+9 | [I] | the handler stores byte 1 at state+8 only (0x8F70A); the message path writes state+9=2 (0x8F498); a runtime byte dump of 0x001675B4 (part of the P0 line) confirms it |
| the A41 fire's failing input is one of H2R-1/3/4/5 (not H3N/H12/H4b/H5) | [V/I] | section 5; the P0 witnesses and the P1 fire decide which |
| the missing host inputs are 0x0077 (never posted) and the zeroed rate bodies | [V gaps / I causal] | section 4; a fire that posts them and still sees state 0x20 refutes the causal part |
| our host TXQ row publish reaches the firmware rows FUN_000EE49C reads | [U] | the firmware rows at CA 0x00167954+0x524 are read by FUN_000EE49C/FUN_0008D338; the host writes the devVA table; the mirror question is undecoded - witness #5 settles it |
| P1 (0x0077 + 0x07D1 bw parity) flips submit to >= 1 | [U] | exactly what round295-a42 measures; if not, the P0 witnesses name the real input |
| no device contact / no write outside this report | [V] | this session ran only host-side reads and one decompile dump under /tmp |

---

## 9. REGENERATION COMMANDS (all host-only, read-only)

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
    OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump

    # builder + class table + class-1 sub-builder
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xec8a8 --stop-address=0xeca40 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xef2a8 --stop-address=0xef480 $FW
    xxd -s 0xAF47C -l 8 $FW          # 15 b3 10 00 -> class order CA 0x0010B315
    xxd -s 0xAF488 -l 8 $FW          # 80 84 1a 00 -> per-band block base 0x001A8480

    # scheduler band-failure branch
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f120 --stop-address=0x8f440 $FW
    xxd -s 0x4F520 -l 12 $FW         # 78 84 1a 00 / 00 01 03 40 -> direct flag, HW reg 0x40030100

    # handler byte store (state+8)
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f6c0 --stop-address=0x8f720 $FW

    # rate readers/setters
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d18c --stop-address=0x8d250 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x52dc8 --stop-address=0x52df8 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xee49c --stop-address=0xee8c0 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xfe412 --stop-address=0xfe600 $FW

    # user config workers 0x07D1 / 0x07D5 / 0x0077
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x87c54 --stop-address=0x87d64 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x83f4c --stop-address=0x84070 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x83e70 --stop-address=0x83ef0 $FW
    xxd -s 0x43EF0 -l 4 $FW          # 60 42 06 01 -> per-user AID row base 0x01064260

    # vendor host assoc sequence and bodies
    $OBJ -d --start-address=0x547a8 --stop-address=0x54820 $KO
    $OBJ -d --start-address=0x633e8 --stop-address=0x634c0 $KO
    $OBJ -d --start-address=0x63704 --stop-address=0x63750 $KO

    # fire pack re-read
    sed -n '95,110p' build/linux-kbuild/waves/round294-a40-run1/fire.log
    cat build/linux-kbuild/waves/round294-a40-run1/a28/{h2d_status,data_tx_status,dp_tx_status,dp_txq_table}.txt
    grep -n 'user_add|user_cfg|tx_kick|ASSOC' -E build/linux-kbuild/waves/round294-a40-run1/a28/dmesg.txt

---

## 10. EVIDENCE MAP

* Fire pack (the A41 fire): build/linux-kbuild/waves/round294-a40-run1/ (fire.log:95-110; box-out.log:
  64-75 AP-start band sequence, 502 ap-mlme wire, 504-508 verdicts; a28/h2d_status.txt tx_kick line;
  a28/data_tx_status.txt; a28/dp_tx_status.txt; a28/dp_txq_table.txt; a28/dmesg.txt:122, 131-144, 186,
  195-274, 297-298).
* Firmware: pinned FIRMWARE.bin (sha above); decompile cross-check /tmp/ghfw/dump.c (Ghidra 12.2
  headless, base 0x40000; FUN_000ef2a8 / 000ef150 / 000ee4d4 retrieved; the dump is a partial function
  set, so the scheduler/builder/worker bodies above were re-derived from binutils raw disassembly, not
  from the dump).
* Vendor module: /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko (md5 above;
  symbols hmac_process_assoc_rsp_user_sync 0x547A8, hmac_config_user_cap_syn 0x63344,
  hmac_config_user_info_syn 0x634C4, hmac_config_user_rate_info_syn 0x633E8,
  hmac_config_sta_vap_info_syn 0x63704, mac_user_get_ht/vht/he_hdl 0x29C98/0x297F0/0x29F28).
* Prior lanes this report corrects/extends: A36 (rate body layout, config-worker table), A37 (the
  corrected user_cfg bodies and the user+0x29 witness path; the bodies are still zero-handle), A38/A39
  (H2D kick and the 0x0077 residual note), A40 (builder/scheduler decode and the state-bit list), A41
  (the corrected witnesses, per-push notify, fire plan and rung).
* Driver tree: /home/shibbityshwab/stockparity/tree/h2d_send.c:77-110 (corrected witnesses),
  hi5622_ap_mlme.c:488-645 (the 0x07D7/0x07D1/0x07D5/0x07D3/0x07D4 bodies and the zero-handle 0x07D5),
  hi5622_ap_mlme.c:1422-1479 (the user+0x29 witness path / user table meta), hi5622_data_tx.c (kick
  work), hi5622_dp_txrx.c (TXQ publish).
