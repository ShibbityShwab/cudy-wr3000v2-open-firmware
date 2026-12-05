# A44 - the A43 band-stage witnesses decoded, the mid-run reboot assessed, and the next A/B

STATUS: host-only Phase-A44 deliverable of lane wifi-emission-control, TrackA. Inputs were the two
captures (\`build/linux-kbuild/waves/round295-a42-invalid1/\` = the preserved crashed fire;
\`build/linux-kbuild/waves/round295-a42/\` = the valid same-line re-fire that the bench ran while this
decode was prepared), the A42/A43 decode documents, the A37/A40 fire packs, the pinned firmware image
(FIRMWARE.bin sha256 7fc87e20...; CA = file offset + 0x40000), the pinned vendor module, and read-only
reads of the installed driver tree /home/shibbityshwab/stockparity/tree. No router/SSH/fire/device
contact; the driver tree and all fire scripts were read but not modified; no commit. This is the only
file written.

Grades as in A42: [V] re-derived here from a named file/command, [V*] a committed prior-lane datum
cited not re-derived, [I] inference, [U] needs a runtime read or a missing decode.

---

## 0. THE ANSWER (one paragraph)

The A43 witnesses do **not** say "the class-1 walk has no valid input". They say the walk's **first
pass is structurally dead twice over** (all eight per-band rate entries CA 0x001A852C+8r are zero, so
the validity byte the pass-1 test needs is 0 for every class; and vap+0x144c=0 removes the only
pass-1 fallback), so all that remains is pass 2, which requires only \`FUN_000EE49C(user,class) != 0\`
for some class. The captured per-user rows show that **user 1's class-0 row is live** (word = 0x189 /
0x20c = 131 B x the 3/4 EAPOL msg1 posts; not empty), while **user 0's row is all zero**; and the
per-class flow-control counts (0/0/0/0) already pass the <2 gate. The filler \`FUN_000EE4D4\` sets the
scheduler's req+0x22 gate bit **before** its late rate checks, and the walk only tests that gate, so
any filler call with user 1 / class 0 would have made the walk succeed (the user object exists, the
busy byte is 0, class object 0 exists with its band pointer correct) - yet the fire has submit=0 and
state=0x20. The only consistent reading is that the walk resolved a **different user** (almost
certainly user 0 / the class object's default user binding), whose firmware rate row is empty; that
is H2R-1, but with the failing row being the walk-resolved user's row, not user 1's. The group counts
and vap144c are not the cause; the band entries only kill pass 1; and the "0x0077 did not land"
reading is withdrawn: the A43 witness read the **band object** (0x0015CA08+0x3e0...) while the 0x0077
worker writes the **class/interface object** selected by the frame's hdr[3]=hap.vap_id=0
(CA 0x00119758+0x3e0...), so vap3e0=0 is the wrong address. The crash was a hard reset with no
captured panic (the run's UART capture never started); the same line re-fired clean, so the crash is
not deterministic and (b)/(c) are unsupported.

---

## 1. THE TWO CAPTURES AND WHAT THEY ARE WORTH

| pack | what it is | files/anchors |
| --- | --- | --- |
| \`round295-a42-invalid1/\` | the crashed A43 fire (preserved copy). Formal **INVALID**: the box hard-reset at ~23:55:27, the post-crash sysfs read is gone, so A28_VALID=0 and every verdict is INVALID. The A43 witness values were captured **before** the reset (box-out line 100 at box uptime ~48 s; the post-run h2d_status at lines 229-242 also pre-crash) | fire.log (A43 GATES/A38 GATES + INVALID chain), box-out.log:98-100 (A38 kick + A43 early), :229-242 (post-run h2d_status + bandstage), :320 (connection reset); a28/client-kernel.log (carrier off 23:55:28, on 23:55:39) |
| \`round295-a42/\` | the **valid** re-fire of the identical line and module (adc7786d, 104 params, svi=1), run at 23:59:16 while this decode was prepared: A28 valid, client authenticated+associated, A43 witnesses **byte-identical** to the crashed run except the post counter (rows_u1 cnt=4 r0=0x20c) | fire.log (RUN VERDICT: A28 PASS, A37 cfg_posts=12 refused=0, A38 state=0x20, A33 PARTIAL-TX), box-out.log:100/234-242, a28/dmesg.txt:10,15,23,25 (family posts incl. 0x0077), a28/data_tx_status.txt (mpdu=131 B, posts=4), a28/h2d_status.txt |

The INVALID run's values are still **readable evidence** (they were captured before the reset) and
they are independently **corroborated by the VALID re-fire**: the two runs agree on every A43 field
except the EAPOL post counter. This report grades the A43 *values* [V] on that double capture and uses
the INVALID pack only for values it contains; the run record stays INVALID.

Note on "box-out line 100": the A43 GATES line in \`invalid1/fire.log\` is parsed from the rung's own
h2d_status read at box-out line 100 (rows_u1 cnt=3), not from the later line-238 capture
(rows_u1 cnt=4); both exist in the same log and both are pre-crash. No contradiction: the row grows
with the 4th EAPOL post.

---

## 2. WITNESS-BY-WITNESS DECODE (firmware meaning / expected / captured / what it decides)

All addresses are the A43 P0 witness set (driver \`h2d_send.c:581-742\`), chip0 / band0 / AID 1.
"band obj" = CA 0x0015CA08 = \`FUN_000A4FC8(0,band)\`; "class obj 0" = CA 0x00119758 = the 19-entry
class/interface table entry 0 (\`FUN_000FE578(0,0)\`, table CA 0x00170E28+0x630).

| witness | captured (crashed / valid) | firmware meaning | expected when TX is possible | verdict |
| --- | --- | --- | --- | --- |
| \`vap144c\` (band+0x144c, CA 0x0015DE54) | 0x00 / 0x00 | the VAP/band **rate-family state**; readers require 1..3 (class-1 walk pass-1 fallback CA 0xEF368; also AP TX pump 0x92918, request retry, MAC cmd builder). No writer exists as a movw store in the CPU0 image (A42 [V]) - it is set by a bulk config/copy path | 1..3 once the band/rate-family config ran | [V] 0; it kills only the pass-1 fallback; **pass 2 never reads it** |
| \`d6f\` (band+0xd6f, word CA 0x0015D774 byte 3) | 0x12 / 0x12 | the class/interface index the **scheduler's band-failure branch** resolves via \`FUN_000961AE\` (CA 0x8F120 -> 0x8F25C). 0x12 = 18 is in the valid class range (0..0x12) | a class index whose class object is ready (type/state initialised) | [V] 0x12 is in range; the A37 authclass probe shows class 18 = obj 0x1261D8, **type 0, state 0** (never initialised) - the fallback class is not ready, which is consistent with the early band-failure branch, but d6f is not a walk input |
| \`grp\` 0..3 (band+0xdfd+0x14g; CA 0x0015D805/19/2D/41) | 0x00/0x00/0x00/0x00 / same | the **per-AC queued-request counter** (FUN_000A7044 links a request into vap+0xdf4+0x14g and increments; dequeue decrements). The walk requires **< 2** | 0 when the AC is idle, 1 when one request is linked; 2+ = flow-control block | [V] **0 passes the gate**; these zeros are the *good* state, not the cause |
| band entries r0..r7 (CA 0x001A852C+8r, {u32,u32}) | all {0,0} / same | the per-(chip,band,class) rate entry: u16 at +0, **valid byte at +2**, u8 at +3, u32 at +4; pass 1 requires valid==1 | valid==1 for at least one class the AP may TX on | [V] all eight validity bytes 0 -> **pass 1 can never pass** |
| rows u0 (CA 0x00167E78) | cnt=0 sn=0, all 8 rate words 0 / same | the firmware per-user rate/TID row that \`FUN_000EE49C(user,r)\` reads (row base + 0x20 + 4r, for user<128) | nonzero for the class(es) the user TXes | [V] **user 0's row is empty** - the exact failure signature if the walk resolves user 0 |
| rows u1 (CA 0x00167EB8) | cnt=0x0003 sn=0x0003 r0=0x00000189 / cnt=0x0004 sn=0x0004 r0=0x0000020c | same row for user 1; the word is 131 x the number of 131-B EAPOL msg1 posts (3x131=393=0x189; 4x131=524=0x20c; the valid pack's data-tx last says mpdu=131 B, eapol_msg=1) | nonzero for the TX class | [V] **user 1's class-0 input is live** -> H2R-1 as "all rows zero" is **refuted for user 1**; r1..r7 are zero |
| user aid=1 (CA 0x001270A0, resolved through the A37 witness table CA 0x00171510) | u18=0x00020001 u1c=0 u20=0 u24=0 u28=0x04020c01 u3a=0x0003 u3b/3c/3d=0 (valid run u3d=0x01 late) | \`u16+0x18\`=user id 1, \`u16+0x1a\`=2; \`u8+0x1d\`=0 = the **class/interface index** the filler resolves (u1c word is 0); +0x20 protocol byte (0=legacy); +0x28 bytes: nrates at +0x29 = 0x0C, legacy rates 0x02,0x04...; +0x3a = assoc state 3 (matches the 0x07D1 body[7] post) | user object exists, nrates>0, protocol set, peer/class pointer valid, assoc state set | [V] the user-stage checks **pass**: object exists, nrates=0x0C, busy byte u8[+0xf0]=0 (user-cls r0 word 2 = 0), class index 0 resolves class object 0 (type=2, state=1), class+0x4b8 = 0x0015CA08 (band0). These are not the cause |
| user HT block (user+0x50..0x7B, 44 B) | all zero / all zero | the 0x07D5/0x07D1 worker's HT block; the filler feeds **u8[user+0x54]** to \`FUN_000ED394\` (CA 0xEE4D4 line 101859) and reads u8[user+0x40] bit7 (line 101798). A42 decoded body[2]/[3] of 0x07D1 as cur/avail bw into this block | the vendor posts real HT/VHT/HE handles and bw bytes; our 0x07D5 handle blocks are zero by design and 0x07D1 body[2]/[3] are zero at svi=1 | [V] all-zero block; **the only host-posted user-object zero the filler consumes** - but the filler is only reached if the walk resolves a user with a live row (see 3) |
| user VHT/HE blocks (user+0x7C..0x93, +0x94..0xCB) | all zero / same | the vendor 0x07D5 HE(58 B)/VHT(24 B) handle blocks | real handles | [V] zero - a proven host gap (A42), not a band-stage read |
| user cls r0..r7 (user+0xEC/+0xF0/+0xF8/+0xFC per class) | rN={0x000100N,0,0,0} / same | per-class section: +0xEC rate index (low byte = class index N), +0xF0 the filler's busy byte (u8 at +0xf0), +0xF8/+0xFC flags/limit | busy=0, rate index valid | [V] busy byte 0 for every class; the sections are the "installer ran" shape (index N at +0xEC, 1 at +0xEE), not garbage - H2R-5 not indicated by the witness |
| \`vap3e0/3e2/3e4/18c\` (CA 0x0015CDE8/CDEC, 0x0015CB94) | 0x0000/0x0000/0x00/0x00 / same | **MISADDRESSED**: these are band-object fields. The 0x0077 worker (CA 0x083E70; dispatch table A entry 42 = key 0x0077 -> worker 0x083E71) receives the object the config-event handler (CA 0x43D58) resolves from the frame's hdr[3] via \`FUN_000FE578(0,hdr[3])\`. The driver posts hdr[3]=hap.vap_id&0xf and the AP is vap id 0 (live dmesg: "AP VAP 'wlan0' UP (slot 0, vap id 0...)"), so the worker writes **class obj 0 = CA 0x00119758**: +0x3e0=AID, +0x3e2=user id (read by the worker), +0x3e4=uapsd, +0x18c bit1=body[3] bit0, plus the AID row CA 0x01064260+0x50*user+8 bits[10:0] | class0+0x3e0 = client AID (1) after the 0x0077; +0x3e4=0; +0x18c bit1=0; AID row bits[10:0]=1 | [V correction] the four captured zeros are the **band object's** fields and say nothing about the 0x0077. The 0x0077 *frame* was posted (valid run: dmesg "frame post 'ap_mlme_sta_vap_info': g0 id1 total 32 B" at 233.038, cfg_posts=12=2 family rounds x 6, refused=0) but its firmware effect is **unmeasured**, not negative. The old "0x0077 did not land" reading is withdrawn |
| A38 witnesses (state/handler_flag) | state=0x00000020, submit=0, runs=6/7, u1t0 {ring,3/4,0} | state 0x20 = the CA 0x8F120 band-failure branch after a class-1 sub-builder wrote status[0]=status[1]=2 (A42 [V]); no 0x4/0x8 bits | submit>=1, u1t0 rptr>0 | [V] deterministic fail-state; both passes failed with gate==0 |

### 2.1 Two decode corrections that the A44 report must carry forward

1. **\`FUN_000961AE\` is the class/interface resolver, not a "peer" lookup.** \`FUN_000961AE(i) =
   FUN_000FE578(0,i)\` = \`*(u32)(chip0 0x00170E28 + 0x630 + 4i) + u16(0x00170E28+0x6DC)\`, the
   **19-entry per-class object table** (class 0..0x12), and class_obj+0x00 = class index, +0x04 =
   type, +0x0E = state, +0x4B8 = **band object** (class 0 -> 0x0015CA08). Basis: the A11 authclass
   probe implementation/comment (\`hi5622_cfg80211.c:1426-1516\`) and the config handler 0x43D58, which
   resolves exactly this table from the frame's hdr[3] and passes the result as the worker's r0; the
   0x0077 worker's first act is \`FUN_000961AE(u8[obj+0])\` = re-resolve itself via its own class
   index. Consequence: A42's wording "peer object / fallback peer lookup" is corrected to
   "class object / fallback class lookup". The filler's \`u8[user+0x1d]=0\` resolves **class object 0**
   (valid), and the scheduler's \`u8[vap+0xd6f]=0x12\` resolves class 18.
2. **The 0x0077 effect witness must be re-addressed** to class obj 0 (CA 0x00119758): +0x3e0 (u16
   AID; CA 0x00119B38), +0x3e2 (user id; CA 0x00119B3A), +0x3e4 (CA 0x00119B3C), +0x18c (CA
   0x001198E4), plus the AID row at CA 0x01064260 + 0x50*uint16[userobj+0x18] + 8. vap3e0..18c on the
   band object can never move for this frame.

---

## 3. WHICH ZEROS ACTUALLY DECIDE THE STOP

Read the walk (CA 0xEF2A8 raw 0xEF340-0xEF43A, A42 section 2.3, re-checked here) together with the
filler's early/late structure (CA 0xEE4D4 decompiled, /tmp/ghfw/dump.c:101720-101885):

* Pass 1 needs, per class: \`FUN_000EE49C != 0\` **or** \`vap+0x144c-1 < 3\`, **and** validity byte
  == 1, **and** group byte < 2, **and** the filler fills. Captured: validity bytes all 0 -> pass 1
  impossible for every class even if vap144c were 1..3 and every row were nonzero. [V]
* Pass 2 needs: \`FUN_000EE49C != 0\`, group byte < 2, then the filler. Captured: group bytes 0
  (pass), and only **user 1 class 0** has a nonzero lookup in the two captured rows.
* Filler pre-gate conditions, in order: (a) \`FUN_000D6A1E(user)\` non-null user object; (b) busy
  \`u8[user+class*0x20+0xf0]==0\`; (c) \`FUN_000961AE(u8[user+0x1d])\` non-null class object; (d) the
  class object's +0x4B8 band pointer != the 0xFFFFEBB4 sentinel. The gate bit7 is written at
  req+0x22 **immediately after (d)**; all later failures (0x1016 rate-type, 0x1077, 0x1080) leave it
  set, and the walk only re-tests the gate (0xEF3D2/0xEF434) - it does **not** branch on the filler's
  return. So a single filler call with a valid user/class object is enough for the scheduler to see a
  filled request. [V raw]
* User 1 / class 0 satisfies (a)-(d) on the captured state: user object 0x001270A0 exists; busy
  +0xf0 = 0; +0x1d = 0 -> class object 0 = 0x00119758 (type 2, state 1); +0x4B8 = 0x0015CA08. [V /
  V* authclass]
* Therefore, if the walk's resolved user were 1, the walk would have set the gate and the request
  would have been submitted. It did not (submit=0, state=0x20, both passes, 6-7 notifier runs). [V]
* The walk's user is the out16 of \`FUN_00102A0C(0, band_obj, CA 0x001A8480+0x1c0*band+0xa4,
  &u16)\`: it iterates \`u8[band+0x12]\` entries, skips when \`u8[band+i]==u8[device 0x170E28+0]\`,
  resolves class object \`FUN_000FE578(0,u8[band+i])\` and derives the user id in
  \`FUN_001028F4\` - for a class with type!=1 the id comes from **class_obj+0xf8** (or a hash-list node
  +0x10 matched against the per-band block), for type==1 from class_obj+0x3e2. Class object 0 has
  type 2, so the id comes from 0x00119758+0xF8 (or its user list). [V decode]
* No captured value names that id. The only captured empty row is **user 0's** (u0), and the class
  object's default user binding is exactly where a 0 would come from; on the A37/0x07D5 evidence the
  client's user id is 1, which is *not* consulted by the walk as decoded. [I, high confidence]

**Conclusion:** H2R-1 is confirmed, in the narrowed form "the walk-resolved user's rate row is
empty". It is not refuted by the live user-1 row because the walk does not resolve user 1. The
group counts are not the cause (0 passes), vap144c=0 is not the cause of the pass-2 failure (pass 2
never reads it; it only removes the already-dead pass-1 fallback), the band entries are the cause of
pass-1 death only, and the HT-block zero is a potential *filler* cause that can only be reached once
the user resolution points at a live row. The next decider is the walk user id itself, not another
host frame guess.

What would refute this: a corrected-witness fire reading a nonzero row for the resolved user id (or
reading class_obj+0xf8 / the list node = 1). Then the failure would be inside the filler pre-gate
(most plausibly the runtime class/band object differing from the snapshot) and the next decode would
be the filler's (a)-(d) inputs. Both outcomes are covered by the same P0 witness set (section 5).

---

## 4. THE MID-RUN REBOOT: ASSESSMENT

### 4.1 What is established [V]

| fact | evidence |
| --- | --- |
| the box **hard-reset** mid-run at ~23:55:27 (box uptime ~60 s); the wrapper lost SSH with "Read from remote host 192.168.1.1: Connection reset by peer" | invalid1/fire.log tail; invalid1/box-out.log:320; invalid1/a28/client-kernel.log (r8152 carrier off 23:55:28, back 23:55:39) |
| it was a **reboot**, not a link glitch: the post-crash capture is a normal fresh boot (no hi5622 lines in dmesg), the deployed module/firmware files are still on flash, the module is unloaded, sysfs params are gone | invalid1/a28/dmesg.txt (552 lines, 0.000 Booting Linux -> 101.5 s, no hi5622), invalid1/a28/identity.txt (files present, all params "No such file") |
| **no UART capture covers the crash.** The wrapper's capture start at 23:54:01 left a 0-byte file, because the previous fire's capture (label fire-lineA, started 23:47:24 for 420 s) was still alive and \`tools/uart-capture.sh start\` refuses a second capture with the same label (it creates the log, then exits 1); the wrapper pipes the start into \`tail -1\` and never checks the rc. The stale capture timed out at 23:54:24, i.e. 23 s after the A43 fire began waiting - nothing was reading the tty for the whole run | build/uart-logs/20261205T165401Z-uart-fire-lineA.log (0 B, 23:54:01); 20261205T164724Z-uart-fire-lineA.log (mtime 23:54:24, ends with the pre-run U-Boot POR); tools/uart-capture.sh:90-130 (pidfile refusal); build/assoc-final-fire-lineA.sh:49 (rc ignored) |
| the same line ran **clean** later the same night: A28 valid, A43 witnesses identical, 0x0077 posted, sampler to box uptime 302+ s, run verdict printed - **no reset** | round295-a42/fire.log RUN VERDICT (A28 PASS, a28_valid=1); box-out.log:234-241 + sampler tail; a28/dmesg.txt:15 (0x0077 post) |
| prior fire packs ran the same D2H kick loop + machine sampler to box uptime 195 s (a38/a40) with no reset | round293-a38/box-out.log:227-321; round294-a40-run1/box-out.log:233-321 |

### 4.2 The three hypotheses

* **(a) unrelated box instability.** No direct positive proof, but not excluded: the bench had a
  pre-run hard reset at 23:54:24 that satisfied the fresh-boot gate (the wrapper only waits for it,
  it does not reboot; the cause is not logged. The stale UART capture caught its U-Boot output and
  the last kernel line before it was a routine keepalive post - no kernel panic). The crash-time evidence is consistent with a SoC-level reset; the ~18 s
  from connection loss to the next kernel start is longer than a fast panic reboot but shorter than
  the 30 s watchdog, so the reset path is [U].
* **(b) the A43 witness reads causing a bus/PCIe abort.** Disfavoured. The reads are the same
  read-only, bounds/armed-checked \`hi5622_fw_ram_read\` path as the A40 witnesses; they executed at
  least twice in the crashed run (early line 100 and the h2d_status pack at 229-241) with valid
  values and no fault, and dozens of times in the clean re-fire. A bus abort at a read would have to
  be a delayed, racy effect; nothing in the captured run shows a first fault.
* **(c) the 0x0077 post driving the firmware into an assert.** Disfavoured. The clean re-fire posted
  the exact same 0x0077 frame (32 B, after 0x07D5, refused=0) and stayed up, and the frame's target
  object writes are ordinary class-object fields/server-call (0x0077 worker CA 0x83E70, dispatch
  table entry present). A delayed firmware assert in the crashed run cannot be excluded without the
  UART capture - which is exactly the evidence gap.

**Verdict:** the crash is [I] (a) with (b)/(c) not excluded but unsupported; it is **not
deterministic** (1 reset in 2 fires of this line). One clean re-fire does not prove the line safe
(if the true reset rate were 50 %, P(clean|2) = 0.25). Do not attribute it to either the witnesses or
the 0x0077 without a UART trace.

### 4.3 The minimal A/B (adjusted for the re-fire that already ran)

1. **A/B-1 = run the A43 line again** - DONE (round295-a42 valid re-fire): no crash. Result: crash
   not reproducible in one retry; the A/B proceeds, but a second clean replicate should be folded
   into the next fire before the line is called crash-safe.
2. **If a reset recurs: A/B-2 = the same line with \`ap_mlme_sta_vap_info=0\`** (0x0077 off; all A43
   witnesses on; everything else identical). Clean A/B-2 after a resetting A/B-1 => the 0x0077 post
   is the only functional delta and becomes the prime suspect; then the crash question is closed by
   keeping svi=0 (the witnesses are the more valuable payload).
3. **If A/B-2 also resets: A/B-3 = the same line with the A43 band-stage witness block disabled**
   (keep svi=0, data_tx_kick=1). Clean A/B-3 => the witness reads are suspect (their address set is
   the only other delta vs the A40/A41 packs); resetting A/B-3 => the D2H kick/sampler code shared
   with the prior packs, i.e. (a) again.
4. The distinguishing evidence in every arm: a **working UART capture across the reset** (panic,
   Oops, SError, firmware assert text, or a silent reset with U-Boot only). Required P0 process
   fix: stop any stale capture before starting, verify the new capture file is non-empty and owns
   the pidfile, make the wrapper fail closed if the capture did not start, and raise the capture
   timeout to cover the whole fire (>=600 s). Also prefer a genuinely cold boot (uptime < 60 s) so
   the fire boot matches the crashed run's state, and keep the "oops=panic panic=0" cmdline so a
   kernel fault reboots once and prints.

---

## 5. RECOMMENDED NEXT ACTION SEQUENCE (exact fires, params, classification)

The decode says: do **not** build a new functional guess yet. The walk-resolved user id is the one
missing input, and it is measurable with a witness-only build; the already-compiled
\`ap_mlme_sta_vap_info=2\` sub-lever (0x07D1 bw parity) is the only host-posted zero that can reach the
filler, so run it in the same boot to cover the alternative branch at zero build cost. One fire then
decides either outcome.

### Fire A - \`round296-a44\` (witness completion + the built sub-lever 2; **no new functional code**)

* Module: witness-only rebuild of adc7786d (the corrected P0 set below; **params stay 104** - no new
  parameter is needed; keep the A43 P1 code and the value-2 lever unchanged). Deploy pin and build
  gate re-derived; independent audit of the final probe before firing (process rule 3).
* Wrapper/rung staging (fire-script edits, not this report): the A33 gate must accept
  \`AP_MLME_STA_VAP_INFO\` in {1,2} (currently hard-coded to 1 at assoc-final-fire-lineA.sh:31), the W
  case list must add round296-a44 (:36), and the UART capture start must be made fail-closed and
  stale-capture-safe (:49 + section 4.3.4).
* Fire line (exact env): \`EMISSION=1 CLIENT=1 CLIENT_EARLY=1 AP_MLME=1 PAIRB=0 STOCK_PARITY=1
  VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=0 AUTHGATE=0 MGMT_FILTER=1 MGMT_CTL_PARITY=1
  AP_MLME_ASSOC_FIX=1 ASSOC_TX_AID=0 DATA_TX_AP_GATE=1 DATA_TX_RECOVER=1 AP_MLME_NOTIFY_LATE=1
  DATA_TX_TIMEOUT_MS=2000 DATA_TX_USER=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1
  AP_MLME_STA_VAP_INFO=2 KEEPALIVE_MS=1000 ALLOW_FRAMES=4096 FRAME_GAP_MS=20 VAP_FIX_AUTO=1 D2H_KICK_S=2
  FW_ARG=FIRMWARE.F1b.bin W=build/linux-kbuild/waves/round296-a44 build/assoc-final-fire-lineA.sh\`
  (one attended cold boot, one module load, no rmmod; recovery door armed, bench link PASS, UART
  capture verified by \`tools/uart-capture.sh check\` before the client is started).
* Corrected/extended P0 witness set (all read-only via hi5622_fw_ram_read, SKIPPED-gated; a SKIPPED
  decider makes the fire INVALID, never a guess):
  1. **walk-user chain**: band_obj+0 (u8, class index), band_obj+0x12 (u8 count), device 0x00170E28+0
     (u8 compare byte); class table entry \`band_obj+0\` (CA 0x00171458+4*idx): +0x00 idx, +0x04 type,
     +0x0E state, +0x3e2 u16, +0xf1..+0xf8 bytes and u16 +0xf8, +0x4B8 band ptr; and the resolved
     node u16 at +0x10 if the hash-list path is taken. This is the *decider* for section 3.
  2. **rows for the resolved user id** (CA 0x00167E78+0x40*uid, 8 words at +0x20+4r) plus rows u0/u1
     as today; user object for the resolved uid (+0x18/+0x1d/+0xf0/+0xec) and for uid 1.
  3. **corrected 0x0077 effect**: class obj 0 (CA 0x00119758) +0x3e0 (u16 AID; CA 0x00119B38), +0x3e2
     (CA 0x00119B3A), +0x3e4 (CA 0x00119B3C), +0x18c (CA 0x001198E4) and the AID row CA
     0x01064260+0x50*uid+8 bits[10:0] (uid = u16[userobj+0x18] as the worker uses it).
  4. keep all existing A43 witnesses (group counts, vap144c, d6f, band entries, rows, user object,
     blocks, class sections) - they remain the pass-1 evidence.
* Host-side (no driver code): in-window log-store capture. The firmware log store is decoded
  (A14 section 12): CA 0x117C00, transport head/tail/current-chunk at CA 0x1181B4/B8/BC, chunk
  records 0x14 B, payload records with magic 0x017E and log id at +0x0E. The rung already prints
  head/tail/chunk (lineA-box.sh:265); extend it to a short poll (>=1 Hz through the family/kick
  window) and dump+parse the current chunk payload when the list/chunk is non-empty. Log ids that
  would name the failure: filler 0x1099 (user lookup), 0x109d (busy), 0x10a3 (class lookup), 0x10aa
  (band ptr), 0x1016/0x105a (rate type), 0x1077/0x1080 (VAP/band check); scheduler 0x25d, 0x179,
  0x1135, 0x113d; 0x0077 worker 0xbce/0xbd4; config handler 0xa1e/0xa2c/0xa36/0xa3f. This is
  **additional** evidence, not a replacement for the witnesses.
* ENTRY WITNESS (mandatory): A28 valid (client authenticated+associated); A38 switch_sent=1,
  notify_sent>=2, handler_runs>=1; submit is NOT an entry gate but its value plus state must be
  reported; cfg_posts % 6 == 0 && cfg_refused==0 (svi=2 still posts six frames per assoc); one
  "frame post 'ap_mlme_sta_vap_info'" dmesg line per association (32 B); no SKIPPED decider; no read
  fault/page alarm; the UART capture file non-empty and the same pid owned the whole run.
* Classification:
  * **PASS-STEP**: submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND
    msg1 >= 1 AND the client log shows an EAPOL-Key RX line in the window.
  * **PASS-FULL**: CTRL-EVENT-CONNECTED (the WPA2 4-way completes).
  * **FAIL (interpretable)**: submit=0 and state=0x20 and all decisive witnesses captured.
    Sub-classify by the section-3 deciders: (i) resolved-user row empty / resolved user != 1 ->
    H2R-1-walk-user confirmed, next decode = the class->user binding writer (class_obj+0xf8 /
    +0x3e2 and the 0x07D7/0x07D2/user_add path) - host-only A45 decode, no fire; (ii) resolved user
    row nonzero and class_obj/band objects valid -> the filler pre-gate at runtime differs from the
    snapshot, next decode = (a)-(d); (iii) class_obj 0x3e0 == AID 1 and the walk still fails -> the
    class-1 path is not the only reader; re-read the class selector CA 0x001A6C18+4*band.
  * **PARTIAL-TX**: rptr/completed advance but no client EAPOL-Key RX -> the next wall is on-air/rate/RX
    (record, no retry in the same boot).
  * **INVALID**: any standard A28/A30/A33/A35/A37/A41/A43 gate failure; module pin/params mismatch;
    entry witness missing; SKIPPED decider; crash/reset (then switch to the crash A/B, section 4.3).
* Crash rule: if Fire A resets, do not read its functional result; run A/B-2 (\`AP_MLME_STA_VAP_INFO=0\`,
  same witnesses) as \`round296-a44b\`, then A/B-3 if needed (\`round297-a44c\`: witnesses off,
  svi=0), all with the UART capture fix.

### Fire B - conditional, after the corrected witnesses (no fire if Fire A PASSes)

* If Fire A fails through (i): build the functional lever from the class->user binding decode
  (**default-off parameter, params 104 -> 105**), stage the witness line, independent audit, then one
  attended fire \`round297-a45\`. PASS/FAIL/INVALID as Fire A.
* If Fire A fails through (ii): the P1 is the one the filler names; do not guess the HT/VHT/HE
  handle-block layouts - decode them from the assoc IEs first (A42 section 4.1 source layout) or
  verify the value-2 body landed (class_obj/user+0x53/+0x54).
* If Fire A crashes: the A/B-2/A-B-3 arms above, and no functional change until the crash is bounded.

### What not to do

* Do not fire svi=2 *alone* to "test the bw parity": the decode says the walk never reaches the
  filler while it resolves the empty user, so a bare svi=2 fire would return the same fail-state and
  burn an attended boot without the decider. Pair it with the witness completion (Fire A).
* Do not build the "minimal fix 104->105" as a band-stage guess before the corrected witnesses;
  the one-page truth's "the class-1 rate-context walk has no valid input even with 0x0077" needs the
  correction in section 3 (user 1's class-0 input IS valid; the walk resolves another user).
* Do not cite the A43 P1 result as "0x0077 insufficient": the effect witness was misaddressed, so the
  P1 outcome is unmeasured. The A42/A43 win condition remains: submit>=1 AND u1t0 rptr>0 AND
  eapol tx>=1 AND msg1>=1 AND a client EAPOL-Key RX; PASS-FULL = CTRL-EVENT-CONNECTED.

---

## 6. HONEST STATUS [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| all eight per-band validity bytes (CA 0x001A852E+8r) are 0 -> the walk's pass 1 cannot pass | [V] | invalid1/box-out.log:100/236 + round295-a42/box-out.log same lines (r0..r7 all {0,0}); refuted only by a re-read showing a nonzero byte 2 |
| vap+0x144c=0 removes only the pass-1 fallback; pass 2 does not read it | [V] | A42 section 2.3 re-checked + the two captures; the pass-2 code 0xEF3D2-0xEF434 has no 0x144c read |
| the four group counts 0 pass the <2 flow gate; they are not the cause | [V] | captures + FUN_000A7044 semantics (A42) |
| the filler sets req+0x22 bit7 before its late rate checks and the walk only tests the gate | [V] | /tmp/ghfw/dump.c:101720-101885 + raw 0xEF3CE-0xEF43A |
| user 1's rate row is live: class-0 word = 0x189/0x20c = 131 x the 3/4 131-B EAPOL posts | [V] | box-out:100/238; a28/data_tx_status.txt mpdu=131 B, posts=4; the 3x/4x match |
| user 1 / class 0 satisfies the filler's pre-gate checks on the captured state | [V] user fields / [V*] class table | user witness line + A11 authclass (class 00 obj=0x00119758 type=2 state=1 band=0x0015ca08) |
| \`FUN_000961AE\` resolves the 19-entry class/interface table (class_obj+0x4B8 = band object); A42's "peer" wording is wrong | [V] | A11 authclass implementation/comment + config handler 0x43D58 + 0x0077 worker 0x83E70 self-check; refuted by a disassembly showing another table |
| the 0x0077 worker writes class obj 0 (CA 0x00119758)+0x3e0..., not band obj 0x0015CA08 | [V] decode | 0x43D58 -> FUN_000FE578(0,hdr[3]=vap_id=0) -> 0x83E70 writes +0x3e0/+0x3e2/+0x3e4/+0x18c; live dmesg vap id 0; the A43 P0 reads the band object so vap3e0=0 is uninterpretable for P1 |
| the 0x0077 frame was posted (valid re-fire): 32 B after 0x07D5, cfg_posts=12, refused=0 | [V] | round295-a42/a28/dmesg.txt:15; fire.log A37 cfg_posts=12 refused=0 |
| the 0x0077 firmware effect landed | [U] | the rewritten witness (Fire A item 3) decides; class_obj+0x3e0 == 1 and the AID row bits[10:0]==1 would confirm |
| the walk resolved a user other than 1, whose rate row is empty (leading: user 0 / the class object's default binding) | [I] high | section 3 chain; settled by the Fire A walk-user witnesses |
| group counts / vap144c are not the stop; band entries explain only pass 1; the failing input is the walk's user resolution | [I] verdict | section 3; refuted by Fire A reading a nonzero row for the resolved user while the class/band objects remain valid |
| the HT/VHT/HE user block is all zero and the filler consumes user+0x54 | [V] zero / [I] causal | captures + dump.c line 101859; only reachable if the walk resolves a live-row user |
| the crashed run's A43 values are real pre-crash values, corroborated by the valid re-fire | [V] | both packs, section 1 |
| the crashed run's reset was a hard reset; it was not deterministic (1/2 fires); the crash boot's UART/panic evidence is missing | [V] facts | section 4.1 evidence; the missing UART capture is a proven process defect (0-byte capture, stale-label refusal, wrapper rc ignored) |
| the reset cause is (a) unrelated instability, (b) witness reads, or (c) the 0x0077 assert | [U] / [I] (a) most likely, (b)(c) unsupported | the same line re-fired clean with the same 0x0077 and the same reads; the A/B in section 4.3 plus a working UART capture decides |
| no device contact / no driver or fire-script writes / only this report / no commit | [V] | this session read host files and the pinned firmware only |

---

## 7. EVIDENCE MAP AND REGENERATION COMMANDS

Fire packs:
* \`build/linux-kbuild/waves/round295-a42-invalid1/{fire.log,box-out.log,a28/client-kernel.log,a28/dmesg.txt,a28/identity.txt}\`
  - crashed A43 run (INVALID); A43 values at box-out:100 and :229-242; reset at :320.
* \`build/linux-kbuild/waves/round295-a42/{fire.log,box-out.log,a28/dmesg.txt,a28/data_tx_status.txt,a28/h2d_status.txt}\`
  - the valid same-line re-fire: A28 PASS, A43 witnesses, 0x0077 post at a28/dmesg.txt:15, cfg_posts=12.
* prior controls: \`round294-a40-run1/\`, \`round293-a38/\` box-out.log lines cited in 4.1.
* UART: \`build/uart-logs/20261205T165401Z-uart-fire-lineA.log\` (0 B, the failed start),
  \`20261205T164724Z-uart-fire-lineA.log\` (pre-run reset + U-Boot), tool source
  \`tools/uart-capture.sh:90-130\`.

Driver tree (read-only):
* \`/home/shibbityshwab/stockparity/tree/h2d_send.c:581-742\` - the A43 witness addresses/fields.
* \`.../hi5622_ap_mlme.c:505-695\` - family bodies; \`:538\` b[3] = vap_id&0xf; \`:673-693\` the 0x0077
  body {AID,0,0}; \`:1369-1444\` AP-up with vap_id.
* \`.../hi5622_cfg80211.c:1387-1519\` - the authclass 19-entry class table, class_obj+0x4B8 = band
  object, chip 0x170E28/+0x630/+0x6DC.

Firmware (pinned FIRMWARE.bin sha256 7fc87e20...; CA = file + 0x40000; OBJ =
build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump):

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x43d58  --stop-address=0x43e40 $FW  # g0 id1 config handler: key=u16[hdr+0x14], obj=FUN_FE578(0,hdr[3]), body=hdr+0x18
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x83e70  --stop-address=0x83ef0 $FW  # 0x0077 worker: writes class_obj+0x3e0/+0x3e2/+0x3e4/+0x18c + AID row 0x01064260
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xef2a8  --stop-address=0xef480 $FW  # class-1 walk (both passes + status[0]=2 at 0xEF440)
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xee4d4  --stop-address=0xee8c0 $FW  # filler: gate bit7 at +0x22 before the late checks
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x102a0c --stop-address=0x102b00 $FW # walk user resolver
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xfe578 --stop-address=0xfe5c0 $FW  # class/interface resolver (19-entry table)
    xxd -s 0x3EF0 -l 8 $FW    # 0x01064260 AID-row literal at CA 0x83EF0
    # decompiler cross-check (same image, base 0x40000):
    sed -n '/FUN_000ee4d4 @/,/FUN_000ee854 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_00102a0c @/,/FUN_00102a74 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_001028f4 @/,/FUN_00102a0c @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_000fe578 @/,/FUN_000fe5c0 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_000ee49c @/,/FUN_000ee4d4 @/p' /tmp/ghfw/dump.c

Log-store / UART:
* \`opensource/docs/incoming/wifi-emission-control/next/trackA/A14-intake-to-dispatch-gap.md\` section 12
  (store CA 0x117C00, list head/tail/chunk CA 0x1181B4/B8/BC, record magic 0x017E / log id +0x0E,
  parse recipe, filter-gate bytes 0x407C40F0 + 0x4082A000/1 + 0x4082A03B).
* A42 section 6 P0 list (the witness design this report corrects), A37 (user object / 0x07D5),
  A36 (family bodies/workers), A11/A9 (class table probe).

Fire-preparation anchors for the next stage: \`build/assoc-final-fire-lineA.sh:20-38\` (the A33 gate
must accept SVI 1/2 and the new W), \`:49\` (UART capture rc not checked), \`:285,317\` (A28_SVI
expectation), \`:435\` (identity read); \`build/lineA-box.sh:72,74\` (the SVI pass-through to insmod),
\`:265\` (log-store head/tail/chunk print).

---

## 8. ONE-PAGE SUMMARY

* Pass 1 of the class-1 walk is dead: 8/8 band validity bytes zero, and vap+0x144c=0 kills the only
  fallback. The group counts are 0 (fine, <2) and are not the cause.
* Pass 2 can only succeed through a nonzero per-user lookup. user 1 / class 0 is live (0x189/0x20c =
  131 B x 3/4 EAPOL posts); user 0's row is empty. The walk resolved a user that is not the client
  (leading: user 0 via class_obj+0xf8 / the class->user binding) - that empty row is the stop.
* The 0x0077 did land or not land on the **class object**, not on the band object; the A43
  vap3e0/3e2/3e4/18c witness read the wrong object, so the P1 effect is unmeasured, not refuted.
  The frame itself was posted in the valid run.
* The reboot was a hard, non-deterministic reset with no captured panic; the run's UART capture never
  started (stale-label refusal + wrapper ignored the failure). The witness reads and the 0x0077 are
  not supported as causes; keep the crash A/B ready (svi=0, then witnesses off) and fix the UART
  capture before the next fire.
* Next fire = round296-a44: witness-corrected module (params 104, no new functional guess) +
  \`ap_mlme_sta_vap_info=2\` (the already-built bw sub-lever) + a verified UART capture; PASS-STEP =
  submit>=1 and u1t0 rptr>0 and eapol msg1 and a client EAPOL-Key RX.
