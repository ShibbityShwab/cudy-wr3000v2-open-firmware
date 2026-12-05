# A47 - the A46 Stage 1 resolver-decider witness rebuild: per-band block MAC, user MACs, class cache, selector (witness-only, params stay 104)

STATUS: host-only Phase-A47 deliverable of lane wifi-emission-control, TrackA.  A witness-only
rebuild of the A45 module: it appends the three read-only decider rows the A46 decode says are
missing before any functional guess - the per-band rate-context block MAC/flag and the pass-1
validity bytes (CA 0x001A8524.. / 0x001A852C+8r), the user0/user1 MACs (+0x12..0x17, +0x18 uid),
the full class0 cache MAC (+0xF1..F6) with +0xF8, the class/interface selector bytes
(u8[0x001A6C18+4*band+0..3], selector +2) and the MAC-hash bucket/head/node.  These are the exact
inputs of FUN_001028F4: class+0xF8 is only returned when memcmp(class+0xF1, block6, 6)==0, else a
MAC-keyed hash-list lookup decides the walk uid.  No functional code changes: params stay 104,
every lever (data_tx_kick, data_tx_notify_mode, ap_mlme_user_cfg, ap_mlme_sta_vap_info 0/1/2, and
all A28/A30/A32/A34/A37/A39/A41/A43/A45 code) is untouched; only h2d_send.c changed; all additions
read-only, SKIPPED-gated and bounds-checked.  No firmware change, no new MAC register, no host
write to the firmware rate table, no H5 shadow publish, no fire script edit.  No device contact,
no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

Pins (full detail in evidence/A47-pins.txt):
- module 1,994,284 B sha256 6bc84b6c4395229d9931c07642c1a9b556ee3044e645e9cfdeb6a6aeb0a23986 (104 params, UNCHANGED)
- strip-debug deploy 599,924 B sha256 d776407f294c197073221ee5b99548cc86d034ba3ec5326b688513bc3e9feed4
- patch 0022 sha256 066fd255c917d76f869bac0e870ce1c01db070d8783616ec6bffd4ac325ccadb, 6,017 B, 144 lines, 2 hunks, 1 file (+128/-0, pure append)
- KATs 116/116, 87/87, 85/85 + the unchanged host frame/gate harness re-run 29/29 PASS
- build gate unchanged: EXPECT_PARAMS 104, tools/build.sh sha256 195222a5...

## 0. Why this build (A46 decode, A45 valid fire)

A45's valid fire (round296-a44) showed class0+0xF8 = 1 and the A45 witness printed "uid=1", but
A46 decoded FUN_001028F4 (CA 0x1028F4): for a type!=1 class (class0 is type 2) the uid is
class+0xF8 ONLY when memcmp(class+0xF1, block6, 6) == 0 (fast path); otherwise the resolver walks
the class MAC-keyed hash list (bucket = sum(block6) & 0xF, heads at class+0xFC + 8*b, node+0x12 =
MAC, node+0x18 = uid).  block6 is the per-band rate-context MAC at
CA 0x001A8480 + 0x380*chip + 0x1C0*band + 0xA4 = CA 0x001A8524 for chip0/band0.  The A45 witness
evaluated NEITHER branch: its uid=1 is the class+0xF8 cache value (written by the g0 id7 user_add
handler CA 0x9832C), not a measurement of the walk.

A46's leading hypothesis H1: the per-band block is never installed by our host - all eight
pass-1 validity bytes (CA 0x001A852E+8r) are 0, the only writer is the firmware internal handler
CA 0x66920 (event keys 0x321-0x328; no host g0-id1 key in the config table CA 0x10C23C maps to
it) - so the fast path cannot match and the hash path resolves a different (empty-row) user.  That
is consistent with the fire's state=0x20 / submit=0 (walk pass 2's FUN_000EE49C returns 0 for the
actual uid).  User 1's row is live (0x20C), user 0's row is empty, so the decider is the walk uid
itself.  A47 adds the witnesses that measure it; no functional guess is built.

## 1. A46 mapping

| A46 item | verdict in A46 | this patch |
| --- | --- | --- |
| FUN_001028F4 type-2 uid: fast path memcmp(class+0xF1, block6) -> class+0xF8; else MAC hash list -> node+0x18 | [V] raw decode | new rows print block6 vs class+0xF1, umac0/umac1, f8, hash bucket/head/node |
| the A45 "uid=1" is the class+0xF8 cache, not the resolver output | [V] decode / [I] for that fire | A45 row kept (labelled) but the new decider rows are the measurement |
| per-band block CA 0x001A8524 (MAC) / 0x1A852A (flag) / 0x1A852C+8r (entries+validity) never installed | [V] values / [U] mechanism | new bctx/decider rows read MAC, flag, all eight validity bytes (entry words stay in the A43 band row) |
| selector u8[0x001A6C18+4*band+2] never witnessed (H5 open) | [U] | new decider2 row prints the four selector bytes |
| user MACs are the hash-match candidates (object+0x12..0x17, +0x18 uid) | [V] user_add handler 0x9832C | new decider row prints u0 and u1 MAC + uid |
| H1 (walk resolves an empty-row user, leading user 0) | [I] high | decider table in section 4 decides it on one capture |
| H2/H3/H4/H6 | refuted [V] | unchanged |
| 0x0077/svi effect | [U] (class0 3E0/3E2 = 0/0x0FFF) | kept in the line for byte identity only; not relied on |
| Stage 2 IE-parity lever (params 104 -> 105) | conditional | not built here; only after the decider confirms H1 |

## 2. The exact patch (h2d_send.c only; 128 added lines, 0 removed)

Three rows are appended inside the existing SKIPPED-gated h2d_bandstage_show() block; the
existing A43/A45 rows are unchanged.  All reads go through hi5622_fw_ram_read only (the hash
node fields are firmware RAM); no write helper call exists in the function image
(A47-guard-disasm.txt: 83 fw-RAM reads, 0 write calls).

1. "bandstage decider": block MAC CA 0x001A8524..A9 (bytes b0..b5) and block+0xAA flag
   CA 0x001A852A (byte 2 of the word at CA 0x001A8528); user0/user1 MAC at user+0x12..0x17 with
   +0x18 uid (user objects resolved through the A37 meta table CA 0x00171510; the associated
   client appears as umac1, the alternate user as umac0).
2. "bandstage decider2": full class0 cache MAC class0+0xF1..F6 (class0 resolved through the class
   table CA 0x00171458 + u16 bias CA 0x00171504 = CA 0x00119758), class0+0xF8, the selector bytes
   u8[CA 0x001A6C18 + 4*band + 0..3] (selector is byte +2, settling H5), and the eight pass-1
   validity bytes CA 0x001A852E+8r (the eight entry words remain in the A43 "band" row).
3. "bandstage bctx": hash bucket = (sum(b0..b5) & 0xF), class0+0xFC+8*bucket head CA, and the first
   node's +0x12 MAC / +0x18 uid when the head is a plausible fw-RAM object pointer (corroboration
   for the hash path; SKIPPED otherwise).

Address provenance: A46 sections 2.5-2.7 (block CA 0x1A8480 + 0x1C0*band + 0xA4; writer CA 0x66920
cases 0x321/0x322; resolver CA 0x1028F4; user_add handler CA 0x9832C); CA 0x001A6C18 selector from
A46 H5 (u8[0x001A6C18+4*band+2]); class table/user meta table as the A37/A43/A45 witnesses.

## 3. Witness-only / default-off proof

- The parameter surface is unchanged: 104 params (build gate EXPECT_PARAMS=104 unchanged, modinfo
  confirms), no parameter added or removed; every functional lever and the ap_mlme_sta_vap_info
  0/1/2 semantics are untouched.
- Exactly one tree source file changed: h2d_send.c.  hi5622_ap_mlme.c is byte-identical to the A45
  pin (sha 86001600...); h2d_send_logic.*, h2d_frames.*, hi5622_hcc.h and all data_tx/dp files are
  unchanged.  tools/build.sh is unchanged (sha 195222a5...).
- The additions are read-only: h2d_bandstage_show calls hi5622_fw_ram_read 83 times and no write
  helper (hi5622_fw_ram_write / hi5622_write32 / writel call count = 0); the outlined PKTRAM
  reader h2d_bs_pk_read calls hi5622_reg_read_ca exactly twice and range-checks
  CA 0x01000000..0x011dffff.  A47-guard-disasm.txt lists the compiled immediates for the new
  addresses (0x8524/0x8528/0x852c/0x6c18 with movt 0x1a) and the new witness label strings.
- Every new field prints SKIPPED when the window is not programmed/armed or an object cannot be
  resolved; a SKIPPED decider makes the fire INVALID, never a value.
- PAGE_SIZE budget: the A45 fire h2d_status text was 2,888 B; the three new rows add about 335 B
  normally (3,223 B) and the unlikely non-empty log-store worst case keeps it under ~3,935 B
  (< 4,096 B); scnprintf is bounded regardless.

## 4. Expected fire evidence and the decider table (round297-a46)

| row | expected / meaning |
| --- | --- |
| decider bmac | the live per-band block MAC (compare with umac0/umac1) |
| decider flag | block+0xAA flag (0 is the current uninstalled signature) |
| decider umac0/umac1 | user0/user1 MAC + uid: the hash-match candidates (client = u1) |
| decider2 cf1/f8 | class0 cache MAC and uid cache (fast path only if cf1 == bmac) |
| decider2 sel | selector bytes; +2 must be 1 for the CA 0xEF2A8 walk |
| decider2 val | eight pass-1 validity bytes (all 0 today; 1 would re-open pass 1) |
| bctx hash/head/node | hash bucket/head and first node - corroborates the hash path |
| existing rows | A43/A45 values unchanged (vap, d6f, grp, band entries, rows u0/u1, user aid=1, svi, walkuser/walkrow, logstore) |
| tx_kick/sched | switch_sent=1, notify_sent>=2, handler_runs>=1, submit, state=0x20 |

Decider table (one capture):
- bmac == umac1 (client MAC) OR (cf1 == bmac AND f8 == 1): H1 FALSIFIED - the fast path would
  have returned class+0xF8 = 1 and the walk would have set the gate; the defect is in the walk
  execution (stack out-param / selector).  Do not fire a functional lever; re-decode
  CA 0xEF2A0-0xEF340 with the observed block bytes.
- bmac == umac0, or bmac matches no user object while cf1 != bmac: H1 CONFIRMED (hash path; a
  no-match would have errored with 0x4, so it matched an existing user, most plausibly user 0).
  Go to A46 Stage 2: the default-off IE-parity lever (params 104 -> 105: 0x07D1 protocol/bw and
  0x07D5 protocol-mode/handle fields from the assoc IEs) plus the class user-id writer decode.
- bmac all zero / stale AND cf1 != bmac: H1 CONFIRMED (fast path cannot match); go to Stage 2.
- selector byte (CA 0x001A6C18+4*band+2) != 1: H5 - the failing walk is not CA 0xEF2A8; stop and
  re-decode the selector path before any further functional work.
- class0+0x3E0/0x3E2 stay 0/0x0FFF: the 0x0077 effect remains unmeasured (do not use it as a fix
  or a conclusion).

## 5. Fire plan (round297-a46; owner-side)

Line: the A45 line exactly (F1b image, round296 lineage) + this witness-only module (params 104) +
AP_MLME_STA_VAP_INFO=2 kept only to keep the line byte-identical (A46: its effect is [U]/inert -
do not rely on it) + h2d_send_budget=8.  One attended cold boot, one module load, no rmmod;
recovery door armed, bench link PASS; verified UART capture (fail-closed, stale-safe, >= 600 s,
same pid throughout) - do not read the functional result of a run whose capture did not start;
W = build/linux-kbuild/waves/round297-a46.
ENTRY WITNESS (mandatory): A28 valid (client authenticated+associated); switch_sent=1;
notify_sent>=2; handler_runs>=1; cfg_posts % 6 == 0 && cfg_refused == 0; one
"frame post 'ap_mlme_sta_vap_info'" dmesg line (32 B) per association; no SKIPPED decider; no read
fault/page alarm; working UART capture.
PASS-STEP: submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND
msg1 >= 1 AND the client shows an EAPOL-Key RX witness.
PASS-FULL: CTRL-EVENT-CONNECTED.
PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> next wall on-air/rate/RX (record,
no retry in the same boot).
FAIL classification: as the decider table above.  Also: state == 0 -> silent gate skip; state &
0x4 -> builder/pre-builder error; & 0x8 -> user object; & 0x2 -> request pool.
INVALID: any standard A28/A30/A33/A35/A37/A41/A43/A45 gate failure; module pin/sha/params
mismatch (params must be 104); entry witness missing; any decisive witness SKIPPED; a run without
a working UART capture.
STOP: unchanged from A33/A35/A37/A39/A41/A43/A45 (no reload; failed table read-back closes the
lane; page/mask drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion
poll per load).
Crash/reset rule: the functional result is unreadable; run the A44 section 4.3 A/B arms with the
fixed UART capture before any further decode.
Stage 2 is conditional and NOT part of this deliverable: only a confirmed H1 authorises the
functional lever (new default-off param, params 104 -> 105; host-side IE parsing only, no host
write to the firmware rate table).

## 6. Build / KAT / patch verification

- Build gate UNCHANGED: EXPECT_CC=63, EXPECT_PARAMS=104 (witness-only); tools/build.sh sha
  195222a5...
- Two clean builds: CC=63 warnings=0 errors=0 params=104, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Host frame/gate harness: re-run unchanged (no h2d message/param change) - 29/29 PASS.
- Patch 0022: 6,017 B, 144 lines, 2 hunks, 1 file, +128/-0 (pure append inside h2d_send.c);
  forward apply on the fresh pre-edit copy reproduces the edited tree; reverse reproduces the
  base; regenerating the diff reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_send.c changed; hi5622_ap_mlme.c, data_tx/dp files, h2d logic/frames files,
  hi5622_hcc.h and tools/build.sh are byte-identical to the A45 pins; the F1b image / tracked
  firmware / fire scripts untouched.

## 7. Regeneration commands

    # 0. pre-edit copy + base sha (current A45 tree)
    mkdir -p /tmp/a47/snapshot
    cp -p <tree>/h2d_send.c /tmp/a47/snapshot/
    sha256sum /tmp/a47/snapshot/*   # see evidence/A47-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=104 (UNCHANGED)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a47/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a47/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 6bc84b6c... / d776407f... both times

    # 3. KAT
    OUT=/tmp/a47 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0022 from the pre-edit copy + the edited tree
    cd /tmp/a47
    : > 0022-a46-walk-uid-deciders.patch
    diff -u --label a/h2d_send.c --label b/h2d_send.c snapshot/h2d_send.c /home/shibbityshwab/stockparity/tree/h2d_send.c >> 0022-a46-walk-uid-deciders.patch || true
    sha256sum 0022-a46-walk-uid-deciders.patch   # 066fd255...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A47-patch-verify.txt)

    # 6. read-only / compiled-address binary check
    #    (see evidence/A47-guard-disasm.txt)

    # 7. host frame/gate harness (device-free regression)
    #    (see evidence/A47-host-frames.log)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| FUN_001028F4 type-2 uid: fast path only when memcmp(class+0xF1, block6, 6)==0, else MAC hash list -> node+0x18 | [V] | A46 raw decode CA 0x102856-0x102A06 |
| the A45 "uid=1" is the class+0xF8 cache value, not the resolver output | [V] decode / [I] for that fire | A46 + A45 h2d_send.c witness code |
| block6 = CA 0x001A8524 (chip0/band0); its only writer is CA 0x66920; no host key maps to it | [V] | A46 capstone literal scan + raw 0x66972-0x66A42 + config table CA 0x10C23C |
| all eight pass-1 validity bytes are 0 and pass 1 is dead | [V] | A43/A45 captures + raw 0xEF368-0xEF38A |
| user 1 class-0 row live (0x20C), user 0 row empty | [V] | A45 fire rows u0/u1 |
| H1 (walk resolves an empty-row user, leading user 0) | [I] high | forced by submit=0 + live u1 row; the new decider rows decide it |
| the new rows measure the resolver inputs and are read-only | [V] | source + disassembly (83 fw-RAM reads, 0 write calls) + strings |
| params stay 104 and every functional lever is untouched | [V] | build gate unchanged, modinfo 104, only h2d_send.c changed, ap_mlme sha unchanged, identical two-build artifacts |
| the decider table will classify H1 on one capture | [I] | requires bmac/umac0/umac1/cf1/selector not SKIPPED; a SKIPPED decider is INVALID |
| the Stage 2 IE-parity lever fixes the walk | [U] | exactly what round297-a46 (plus Stage 2) measures; not built here |
| the 0x0077/svi effect is unmeasured (class0 3E0/3E2=0/0x0FFF) | [U] | A46 section 2.8; the A47 rows keep it unrelied-upon |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX witness |

## 9. Risks (A46 section 7/8 + patch-specific)

1. The block MAC is measured, not written: a stale/zero value maps to "H1 confirmed -> Stage 2",
   but a mid-run artifact cannot be excluded from one snapshot; the fire should read h2d_status in
   the family window and after the client window and compare the two.
2. The user MAC rows depend on the A37 user-meta resolution; an unresolved user prints SKIPPED and
   makes that decider INVALID.
3. The hash-head row prints only the first node; the resolver can match a later node, so bctx is
   corroboration and the primary deciders remain bmac vs umac0/umac1 and cf1 vs bmac.
4. The class user-id writer (class+0x3E2 binding) is still undecoded; the 0x0077/svi lever must not
   be used as a fix or a conclusion while class0+0x3E2=0x0FFF and its effect is [U].
5. The rung must keep the A45 staging (AP_MLME_STA_VAP_INFO=2 accepted, fail-closed UART capture);
   this patch does not edit fire scripts.
6. No on-air capture: PASS-STEP uses the client own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A47-build-gates.txt, A47-build1-gates.out, A47-build2-gates.out - the two clean builds
  (params=104, build gate unchanged)
* evidence/A47-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A47-build1.log, A47-build2.log - raw build logs
* evidence/A47-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A47-host-frames.log - the device-free harness regression run (29/29)
* evidence/A47-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, witness-only scope
* evidence/A47-guard-disasm.txt - read-only call counts, compiled immediates for the new
  addresses, witness strings, PAGE_SIZE budget
* evidence/A47-readout.txt - the A46 framing, the three witness rows with provenance, the decider
  table, expected fire evidence and the fire plan
* evidence/A47-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a47/
* A46 is the decode this implements; A25/A28/A30/A32/A34/A37/A39/A41/A43/A45 were not edited.
