# A109 - corrected station-record witness addressing + driver peer-gate instrument (host)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read: build/audit/a109-station-record-decode.md sha a95999a0 (54 lines + extracts 01-03; verdict: per-VAP
link record created only by the g0/id1 key-0x0064 VAP-create at AP start, already present in A108 at
perlink+0x150; the old +0x190 witness read the wrong slot/object; the real wall is host-side peer-gate).
Base tree: A108 module 848b305f 2,193,776 B / 110 params, patch 0079 31cfcdf8.  Change: patch 0080 over
hi5622_data_tx.c.

## 1. Decode verdict this patch implements (a109-station-record-decode.md, [V])

- The per-station record is a per-VAP LINK record, written by exactly one instruction in the firmware
  (CA 0x44D66 inside the g0/id1 key-0x0064 VAP-create worker); no user_add/0x07D2/DP/MAC path writes it.
- A108 already has it: firing-boot console right after our key-0x0064 vap_add reads ctx=0x00119758
  perlink=0x00174bf0 bandobject=0x0015ca08, and later mctx+0x4AC (b4ac) = 0x010067a8 (nonzero => the
  insert ran).  Our create body byte 16 = 0 -> slot id 0 -> record at perlink+0x150 = 0x010067a8.
- The A104/A108 row read perlink+0x190 (the id-0x40 slot, legitimately zero) and called bandobject+0x4AC
  "vap_4ac": a decider-addressing artifact, NOT a firmware gap.  The keying family (g0/id7 + 0x07D2) can
  never create it - do NOT re-post it (this patch adds no H2D frame).
- Reader FUN_000f4b58 (CA 0xF4B58): req+0x2D = u8[*(mctx+0x4AC)+2]; valid ids 0..0x1B raw, 0x40..0x4B
  normalized -0x30; slot = perlink + 4*((b2<0x40?b2:b2-0x30)+0x54).  b5 = helper word1 byte1.
- Remaining wall is host-side: the A108 fire shows dropped(peer)=31 - pings rejected at the driver peer
  gate before any DP post; the only on-air protected data was the direct-EAPOL mirror.

## 2. A109 changes (patch 0080; line anchors are the new tree; hi5622_data_tx.c only)

A. Corrected fw-submit witness (status fw-submit row; :2608-2666)
1. The row keeps every existing field (class, vap_f1, vap_uid, S, station_rec0/1, vap_4ac, ac,
   ring_ctl4/5) and now also reads the decoded chain, fail-safe (0/0xffffffff short-circuits):
   mctx = hi5622_fw_ram_read(0x00119758) (:2616);
   helper = hi5622_fw_ram_read(mctx + 0x4AC) (:2621);
   b2 = (hi5622_reg_read_ca(helper) >> 16) & 0xff, b5 = (hi5622_reg_read_ca(helper+4) >> 8) & 0xff;
   perlink = hi5622_fw_ram_read(mctx + 0x4B0);
   off = 4*((b2<0x40 ? b2 : b2-0x30) + 0x54) and rec = hi5622_fw_ram_read(perlink+off) only for the
   decoded valid ids (0..0x1B raw, 0x40..0x4B normalized; anything else keeps off/rec 0);
   rec190 = hi5622_fw_ram_read(perlink+0x190) always when perlink is valid.
   Printed in the same row as mctx= helper= b2= b5= perlink= off= rec= rec190= (:2661).
   Next-fire PASS: helper=0x010067a8, b2=0x00, b5=0, off=0x150, rec==helper, rec190=0
   (b2>=0x40 would instead put off at 0x190).  This makes the A104 "+0x190=0" claim answerable.

B. Driver peer-gate instrument (:1349-1390; gate decision unchanged)
2. struct hi5622_data_tx gains (after dropped_unauth, :302-311): u8 peer_drop_da_last[6], u32
   peer_gate_find_ok, u32 peer_gate_find_fail, u32 peer_gate_unauth, u16 peer_gate_aid_last,
   u16 peer_gate_user_last, u8 peer_gate_bound_last.
3. In hdtx_send()'s rejected branch (both HDTX_EPEER "not found" and HDTX_EUNAUTH "found but not
   authorized") it records the DA, hsop_sta_find result (find_ok/find_fail), the unauthorized-found
   count, the AID when found, and peer_user/peer_bound at the drop, then logs the first drops with
   dev_info_ratelimited: "data_tx: peer gate drop DA %pM (%s, found=%u authorized=%u aid=%u)
   peer_bound=%u peer_user=%u" (:1370).  The drop counters and the return value are computed exactly as
   before (only reordered after the witness capture).
4. data-tx a34 row appends (:2553): peer_gate{find_ok=%u find_fail=%u unauth=%u aid=%u bound=%u user=%u
   lastda=%pM}.  Read-only, fail-safe; no gate/behavior change in this patch.

## 3. Deciders for the next fire

| decider | source row | A109 pass | if it fails |
| --- | --- | --- | --- |
| station record | data-tx fw-submit | helper=0x010067a8 b2=0x00 off=0x150 rec==helper, rec190=0x0 | addressing/firmware inconsistency - re-read decode |
| record slot encoding | same row | b2=0x00 (stock first 2.4 GHz AP slot 0) | non-stock create body/bitmap state |
| peer-gate reason | data-tx a34 peer_gate{} | find_fail>0 with lastda = the client DA (and/or find_ok+unauth>0) | if find_ok+unauth, check authorization ordering |
| peer-gate AID/table | a34 peer_gate{} + peer_user/peer_bound | aid printed when found; bound=1 user=1 expected after keying | binding not armed (A34 peer_set) |
| peer drop dmesg | dmesg | "data_tx: peer gate drop DA <client> (not-found, found=0 authorized=0 ...)" lines | instrument not firing |
| dropped(peer) | data-tx tx row | explainable by the peer_gate census (same DA) | new drop path |
| A108 keying deciders | ap-mlme wire row | unchanged (auth_repost mask=0x7, no duplicate) | A108 regression |

Expected next fire: fw-submit helper=0x010067a8 b2=0 off=0x150 rec=helper, rec190=0; peer_gate shows WHY
dropped(peer) fires (find_fail vs unauth vs AID), then A110 targets the peer gate - or, if the record and
binding pass and the fw-decide shows a different drop, the submit path.

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module bab2a8bd2c25b7b5403a855936a194c91e385ab849aefc9df891d6ecd66b5c75 size 2196316
  deploy bf4aec004880b6fc8e93324fe1eca93b5094e8134d970a0752503e3f723bdbe9 size 670496
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the new fw-submit format string, the peer_gate a34 field and the peer-gate drop
  log string are in the .ko; 110 params, no new param.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 33/33 incl. the
  new A109 guard (helper read at mctx+0x4AC, off formula, rec190 read, fw-submit format fields,
  peer_drop_da_last, find_ok/find_fail/unauth counters, a34 peer_gate format, drop log).  A106a /
  A106c / B1 / A106c-ii / A107 / A108 guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0080 check: new file (base = A108 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0080-a109-record-witness-peer-gate.patch sha
  2505c57525b7d8c3fec4c48e61d17041643c7a6020a1df2f6f0a339626eba643, 6,242 B, 140 lines,
  6 hunks, 1 file (hi5622_data_tx.c), diffstat +90/-5.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit, no new H2D frame, no user_add/0x07D2 re-post.  cfg posts, DP payload/rings, notify cadence,
mirror wire content, protect/peer decision logic and A106a/b/c/A107/A108 behavior are unchanged; the
peer gate decision itself is NOT changed (instrument only).  Only hi5622_data_tx.c changed (patch 0080);
KAT test source tools/stockparity_kat_a68.c gained the A109 guard; evidence pin in evidence/A109-pins.txt.

## 6. Pins

module bab2a8bd2c25b7b5403a855936a194c91e385ab849aefc9df891d6ecd66b5c75 size 2196316 params 110
deploy bf4aec004880b6fc8e93324fe1eca93b5094e8134d970a0752503e3f723bdbe9 size 670496
base hi5622_data_tx.c 8e5dcadae64c5f72a023759bf0a0f1b79533a4d2a63f080e50ad6a6cca87f23f
new  hi5622_data_tx.c 07424d652ddb057c491a2805929b1f23efd7c54e1aec8d8ece9479ca9cc6294d
patch 0080 2505c57525b7d8c3fec4c48e61d17041643c7a6020a1df2f6f0a339626eba643 size 6242 lines 140 hunks 6 files 1
KAT_RC=0 (28/28 blocks; A68 33/33 incl. A109 guard; tools/stockparity_kat_a68.c sha 415018cb30b566ad60c0353f55ab13f41ac126399645565b051aa2a45c4c969f)
harness 55/55 PASS
