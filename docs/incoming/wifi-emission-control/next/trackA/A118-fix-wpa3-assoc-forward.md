# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (amended for round468/fix71b; module bffe25d5, params 121)

STATUS: host-only tree at fix71b (module **bffe25d5** 2,356,664 B, params 121; deploy **9fe0d0bd**
738,200 B; patch 0088 sha **0a412953**).  fix71b = audit-B1/B2 range-validation fix on the g1 item
counter reads (fail closed; no behavior change; params 121).  fix66 = READ-ONLY decode (R4 no-op, host filter lane
closed); fix67 = READ-ONLY firmware decode + FIRMWARE-PATCH PROPOSAL (CA 0x906C8 FC 0xB0 forward-flag
store; owner approval required, NOT applied); fix67b/fix68 = audit corrections + bounded READ-ONLY
class-object confirm instrumentation (`data-tx mgmt_cls:`, params 121).

## A118-fix66 - mgmt RX filter bitmap decode: 0x0B is ALREADY covered; R4 lane CLOSED

**Mapping of filt=0x3c15** (plain 802.11-subtype bitmask; driver builds bitmap = cfg80211
global_stypes | interface_stypes and posts it via himg_build_mgmt_filter as g0 id1 key 0x02EA; the
firmware host-list enqueue tests (filter >> subtype) & 1 at CA 0x918EC per A27 [V]):

| bit | mask | subtype | meaning | in 0x3c15 |
| --- | --- | --- | --- | --- |
| 0 | 0x0001 | 0x00 | Association Request | YES |
| 2 | 0x0004 | 0x02 | Reassociation Request | YES |
| 4 | 0x0010 | 0x04 | Probe Request | YES |
| 10 | 0x0400 | 0x0A | Disassociation | YES |
| **11** | **0x0800** | **0x0B** | **Authentication** | **YES** |
| 12 | 0x1000 | 0x0C | Deauthentication | YES |
| 13 | 0x2000 | 0x0D | Action | YES |

**Verdict: 0x3c15 & (1<<11) = 0x800 != 0 => subtype 0x0B (auth) is explicitly covered by the
programmed filter, and the coverage is NOT boot-state-dependent** (healthy and no-auth boots both
print filt=0x3c15 fv=1).  The driver's own dmesg decode already asserts bit 11 = auth.

**R4 (MGMT_FWD_AUTH) NOT implemented - it would be a NO-OP:** OR-ing the auth bit into 0x3c15 changes
nothing (bit already set) and cannot affect the observed failure.  The no-auth evidence is
downstream of the filter: 17 mgmt frames delivered (seen=17 ok=17 drop=0), filter valid, yet
auth=0, id13 census a30=0 (no auth-shaped frame ever reaches the host path).  Precisely which
host-side levers were exercised on the no-auth boot class: **R1 - NOT APPLICABLE** (filter valid,
healthy early-out; rearm=0/0/0/0 - the round462 evidence dir is noauth-valid-filter-r1-not-applicable;
R1 did NOT execute), **R2 - NOT IMPLEMENTED** (no code/counter/evidence), **R3 - executed exactly once**
(r3=1/1/0/1) and was insufficient (auth stayed 0) => the no-auth evidence is downstream of the filter:
firmware-side 0x0B frame-class routing/host-list handling in that boot state.

**Consequence:** the host-side filter/bitmap lane is CLOSED (proof above: R4 would be a no-op OR of
an already-set bit).  Remaining routes: (a) firmware-side 0x0B routing patch (**owner approval only**),
or (b) further read-only decode of the firmware enqueue path's state word IF the artifacts identify
its address (currently [U]).  **No further host driver lane is justified by this decode.**  params
stay 121; defaults 0 remain fix65 behavior; no driver change in this round.

## Tests / pins (unchanged module; memo-only round)

* Module 7ed2c3ee (params 121), deploy 38bf888a, patch 0088 0dee3795 - NO rebuild; last full KAT
  remains 28/28 exit 0 (A68 120/120; A60 PASS; A56 24/24; TrackA-5 87/87; harness 55/55,
  build/audit/a118fix65/fullkat.log).
* Decode memo: build/audit/a118fix66-decode.md sha
  ff925cdb200cad068d6fc0fb34fea9c062aa69dee742de5a17f70bbf7746aae4 (79 lines; fix66b correction).

## Pins

module      bffe25d549a94aaeb606b7b558c076c28935682a76ef3a8f27217640f7b06bd6 2356664 B 121 params
deploy      9fe0d0bd3ea7656cabc5770584e15106e25f03edaa960d6b7ba236e048c3fa0b  738200 B
patch 0088  0a412953a8c04411dd4969240ad0ebcc92a8c3afa11ee4860c9b8a6230fc1690 246923 B
split_confirm memo  build/audit/a118fix69-proposal2.md sha 6ab3b5964610fdb770aa727b51ca9af2dbde8a8172bb65d0770a9469c644091f
memo        build/audit/a118fix66-decode.md sha 7da436b0f3dce0dea626c552d591bd611589b82ccaeef06f807f2a2ac3410d87
KAT         last full run 28/28 exit 0 (A68 120/120; TrackA-5 87/87; harness 55/55) - unchanged by fix66.
References: A27-auth-rsp-tx-decode [V]; hi5622_mgmt_op_update_regs + himg_build_mgmt_filter;
hi5622_mgmt_logic.h section 2c; fix42 classifier; D282/D284 fire evidence; D256/D258/D259/D261/D264/
D267/D270/D283 approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b.

## A118-fix67 - READ-ONLY firmware decode + FIRMWARE-PATCH PROPOSAL (round465; NO patch applied)

Deliverable memo: build/audit/a118fix67-proposal.md sha
70db96af46cf1ec231d5f05434d9d3f1d607990f00659feab23c68d29a870859 (129 lines).

Decoded gate (A12/A9/A14/A27 artifacts; pinned FIRMWARE.bin): the host-list append of a mgmt frame
(FUN_914CC) runs only when the management forwarder FUN_8F77C returns 0 AND the stack forward flag
is 1 (0x9195E-0x9196A). The mgmt bitmap at 0x918EC (fp+0x188) only sets the info[+5]|=0x20 marker
(0x918FA-0x91904) - it is NOT a delivery filter (confirming the R4 no-op verdict). For FC 0xB0
(unicast auth) the flag is loaded from the per-class state byte at CA 0x906C8 (flag = class_obj[0xE]);
round268 healthy pin: class00 type=2 state=1 -> forward; the no-auth boot class state differs ->
flag=0 -> append skipped -> no g1 id13 (matches id13 census a30=0).

Minimal proposal (OWNER APPROVAL REQUIRED; not applied): force the FC 0xB0 forward flag to 1 at
CA 0x906C8 (replace the load with movs r3,#1 / strb; 2-4 bytes, code cave only if in-place does not
fit; no data/calibration changes; other subtypes/the bitmap marker path untouched). Risks: possible
firmware+host auth duplication on that path (bench must show exactly one auth response per request);
PMF/robust mgmt, other subtypes and the data plane unchanged. Rollback: re-flash original image or
revert the 2-4 bytes. Test plan: no-auth boot with patch -> mgmt_del auth>=1 + a30>=1 -> A69
auth_to_client>=1 -> boot becomes msg1 -> WPA3 lane carriers apply; healthy-boot regression (auth 2-5,
no doubled auth, PMF/action/data unchanged).

Bounded read-only confirm BEFORE any patch (later audited fire; no writes): one no-auth + one healthy
boot, read the class type u32[mctx+0x04] and the class state u32[mctx+0x0E] (existing fix33 g12)
SEPARATELY (fix67b B1: u32[mctx+0x0C] covers only bytes 0x0C-0x0F and does NOT contain the type at
+4). Expect a state difference. If equal, the alternate site is the forwarder return path (0x91948
log 0x7F8) and NO patch should be attempted until further decode.

IMAGE PINS (fix67b B3, byte-verified this session): decode image = vendor stock FIRMWARE.bin sha
7fc87e20 (928,920 B; CA=offset+0x40000); accepted bench base PD4 = cfe24bfb (= stock + 59-byte PD4
patch); fired F1b = bac39a19 (= PD4 + F1b edits). The byte blocks at file 0x506C0-0x506DF (CA
0x906C0-0x906DF, the 0x906C8 store), CA 0x918E0 region and CA 0x40000 are IDENTICAL across all three
images => the decoded gate addresses and the proposed patch target are valid for the fired F1b image;
authored bytes must still be applied to F1b and re-verified/hash-pinned before any flash.

No firmware patch applied; no flash writes; module unchanged at the fix67 round (7ed2c3ee, params
121, patch 0088 0dee3795) at that time.

## A118-fix72 - KNOWN-GOOD WPA2 baseline (A111) reproduced byte-identically (round469, HOST-ONLY)

* D297/D299: the proven WPA2 configuration is the A111 era (wave round385-a111).  Memo:
  build/audit/a118fix72-baseline.md (reasoning, recipe, staging).
* CORRECTED FACT: the A111 module has **110 params** (not 111) - wave STAGE-MANIFEST, the wrapper's
  A51/A28 gates (110) and the provenance log all pin 110.
* EXACT SOURCE: state after patch 0082 (patches/0082-a111-ring-deciders.patch sha a3c58ddf...)
  reconstructed by reverse-applying 0088..0083 to the current tree (all rc=0); snapshot preserved at
  build/audit/a118fix72/tree-0082.
* REPRODUCTION (byte-identical, twice): building that source at the CANONICAL tree path
  (TREE=/home/shibbityshwab/stockparity/tree; .ko embeds comp_dir - a /tmp build gives 5f8663df...)
  reproduces exactly:
  module 20be382a7450cdf9e6fa541b84d336097f69bbbbfd7f34d6a690705f4a4c31b4 2,202,536 B 110 params;
  deploy da61e79f27af4ed4cebdb61da7785a7183bea492a55edcf7dc1703c809b20b43 673,912 B 110 params;
  patch 0082 a3c58ddf...; A111 report fbbb4a87... = the wave A111 pins (all match).
  A118 current deploy artifact untouched (module bffe25d5... still in place; canonical tree restored).
* Preserved wave needs NO edits (its pins are now reproducible/valid); stage/restore helpers:
  build/audit/a118fix72/stage-baseline-a111.sh sha 9222b762..., restore-baseline-a118.sh sha 9fbdafe3....
  Proof-era fire flags unchanged (wrapper lines 39-40: fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1 dtm=2000
  gap=20 keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1
  D2H_KICK_S=2 AP_MLME=1 AUTHGATE=0 DATA_TX_USER=1 ... AP_MLME_USER_RATE_IE=5 stock_bw20_zero=1).
  Host-only: no bench contact/fire/flash in this round.
* fix72b (audit hardening): stage/restore/orchestration scripts rewritten abort-safe - fatal
  sha256-verified A118 backups BEFORE the tree move, EXIT/INT/TERM auto-restore, post-stage pin
  verification before STAGED OK, restore validates backups before deleting anything (idempotent),
  and a LEAD-RUN orchestration wrapper (stage -> verify -> preserved wave with timeout 600 -> restore
  on every exit; CONFIRM_FIRE + RECOVERY_DOOR_ARMED + bench-link gates; attempt dir preserved).
  Shas: stage-baseline-a111.sh 053eab50..., restore-baseline-a118.sh b5d7fb04...,
  stage-fire-restore-a111.sh 38f78247...; sandbox evidence build/audit/a118fix72/sandbox-test-fix72b.log
  sha 9cfdeca8... (stage/restore/idempotent/abort/rollback/fail-safe/dry-run/gates/timeout all
  exercised; live A118 canonical state untouched).  Manifest erratum: lineA-box.sh is 47,011 B
  (was listed 47,010; sha 2d95b14f... unchanged) - table corrected + ERRATA note appended.
* fix72c: the LEAD-RUN orchestration wrapper now exports W as the RELATIVE literal
  'build/linux-kbuild/waves/round385-a111' (the preserved A33 gate rejects absolute paths; the old
  wrapper inherited W=$REPO/... and failed exit 16 before any capture/deploy/rung), bundles the full
  PROOF_ENV block (incl. RATE_PROBE=2 + RATE_VECTOR_CFG=1, which the gate also requires and which
  attempt 2 omitted), and runs a pre-fire gate re-implementation BEFORE staging so any mismatch aborts
  with the A118 state untouched.  New sha stage-fire-restore-a111.sh cf15242e...; sandbox evidence
  build/audit/a118fix72/sandbox-test-fix72c.log sha a5c2efa7... (stub wrapper echoed
  STUB_W=build/linux-kbuild/waves/round385-a111 + STUB_GATE=PASS; success path + fast-fail-before-stage
  + dry-run tested; live A118 untouched).  Stage/restore scripts unchanged (053eab50... / b5d7fb04...).
* fix73: W4 instrument fix + re-baselined wave build/linux-kbuild/waves/round467-a111-rebaseline
  (copy of round385-a111 + instrument diffs only; preserved wave untouched; module/deploy/patch pins
  unchanged).  The first real A111 baseline fire was INVALID (D1)/(D-PKG) only because the wrapper's
  W4 looked for a logstore witness row in a28/h2d_status.txt that the late live capture no longer
  emitted; the value survived in the rung's A43 BANDSTAGE line in box-out.log.  Wrapper now has a
  fail-closed chain (h2d_status.txt -> a51-pre snapshot -> a43 snapshot -> box-out/fire/log
  head+tail+chunk line; OK only on a real row or head+tail+chunk values, new 'A53 W4 SOURCE' row) and
  A55_LSSTATE uses the same chain; the A28 collector pulls the rung's A43 snapshot into the capture
  dir; the rung saves /root/a43-h2d_status.txt after the A43 dump.  Package shas: wrapper 8553b12d...
  (180,632 B), rung e4b91e2d... (47,221 B), launcher 70f4c352..., WAVE-DIFF-fix73.txt 49345fc4...,
  STAGE-MANIFEST.md c826f658...; selftests a55-checks 53/0, witness-rows 12/0, duration 6/0,
  beacon-gate 9/0.  W4 fallback demo against the preserved attempt box-out.log (no device):
  KIND=boxout OK=1 with head/tail/chunk values.  Orchestration default W_TARGET now the rebaseline
  wave (sha d9240437...); stub sandbox test passed.  Live A118 untouched; host-only.
* fix73b (re-freeze v2): audit residual guards 1-3 (+4/5) implemented in the amended package -
  (1) a53_logstore_row skips empty/SKIPPED witness rows and CONTINUES the chain; (2) freshness: the
  A43 snapshot/box-out fallback is consumed only with the current-run '== A43 BANDSTAGE:' marker, the
  rung pre-deletes /root/a43-h2d_status.txt and rewrites it with an A43_H2D_SNAPSHOT ts token, the
  wrapper promotion requires the marker, and the orchestration pre-clears the box file; (3) prefire_gate
  validates W_REL against the wrapper's allowed list (round385-a111 | round467-a111-rebaseline) and
  W==W_REL (bad W_TARGET fast-fails before staging); (4) stage validates the canonical tree module
  bffe25d5/121 before the tree move, restore verifies the tree-backup module, cleanup trap installed
  before the backup (orphan artifacts-a118-current removed; INT->130/TERM->143), bench-link gate is now
  mandatory; (5) attempt dir records A53 W4 SOURCE.  Re-frozen: wrapper b77bfa0e... (181,563 B), rung
  5f8e8838... (47,475 B), WAVE-DIFF 2715764f... (142 lines/7 hunks), manifest 6d238a76... (16,659 B);
  orchestration 0b6f5073..., stage 9a597559..., restore fd6fed02....  Selftests 53/0, 12/0, 6/0, 9/0;
  sandbox demos a-d pass (SKIPPED fall-through, stale-evidence refusal, bad-W_TARGET fast-fail,
  success stub path); evidence sandbox-test-fix73b.log sha 814b7995....  Preserved round385-a111
  untouched; live A118 untouched; no fire/device/flash.
* fix73c (re-freeze v3): wave-name plumbing audit + A43 no-association dump fix.  Complete
  enumeration: the ONLY wave-name allowlist is the A33 gate case list (lines 44/45), already
  containing round467-a111-rebaseline; no other wave-name check in wrapper/rung (non-comment lines
  wrapper 2, rung 0); orchestration prefire list already has both; A28 validity has NO wave-name/path
  condition (formula evaluated verbatim: tx_completions=7 -> valid=1, =0 -> valid=0).  TRUE
  second-fire cause: A28_TXCOMP=0 (zero 'mgmt TX completion' lines; first fire had 7) - a real
  device/boot witness, gate NOT weakened (refire needs a boot that logs completions).  A43 fix: the
  rung's else (no-association) branch now runs the same read-only A43 BANDSTAGE/logstore dump under
  the AP_START=OK condition and writes /root/a43-h2d_status.txt with the ts token (normal assoc-path
  dump preserved).  v3 shas: wrapper b77bfa0e... unchanged (181,563 B), rung 6ee48982... (48,393 B),
  WAVE-DIFF d8300d3e... (157 lines/7 hunks), manifest b9892944... (19,805 B); selftests 53/0, 12/0,
  6/0, 9/0; static/sandbox demos pass (A33 accept/reject 12 tokens; A28 formula 1/0 by TXCOMP; A43
  else-block executes with stubs, marker_state=else_branch, snapshot written).  Pins unchanged;
  preserved round385-a111 untouched; live A118 untouched; no fire/device/flash.
* fix74: PROOF_ENV corrected to the PROVEN A111 pairing MGMT_CTL_PARITY=0 / DATA_TX_NOTIFY_MODE=2
  (decoder15 memo sha bba34bb6: the 0/2 pair is the host gate of the A60 data_eapol_direct g0-id6
  class-5 mirror, the only A111-era carrier proven to put EAPOL msg1 on air; every proven Dec-9 fire
  ran 0/2, all Dec-11 re-fires ran 1/1).  Citations: memo fire table; preserved wrapper line 111
  (MGMT_CTL_PARITY default 0 = accepted line); prior-dud/fire-attempt7-VALID-TXPLANE.log line 6 and
  prior-smoke/fire-smoke-PROV-PASS.log line 6 (ctl=0 ntm=2) + line 49 (A28_GATE=PASS ctl=0/ntm=2);
  Dec-11 identity.txt showed 1/1.  Orchestration PROOF_ENV + prefire gate now require exactly 0/2
  (wrong values fast-fail before staging); launcher reference updated.  New shas: orchestration
  75241bf3a6d0f68a390e05a7a51e963a703508bdbeac5693ff75ee0a681c0390 (was 0b6f5073...), launcher
  9173ca0d5a16b767d29185441cf4971d6bc9620e9b17f00a7f5b442f2d58caae (was 70f4c352...), v4 manifest
  4a704b745039e5d60d1a342af3e7b605af4eaa10ce46ad66de5aa0696f4cf1b4.  Wrapper/rung unchanged; pins
  unchanged; selftests 53/0, 12/0, 6/0, 9/0; sandbox stub child received STUB_CTL=0 STUB_NTM=2 +
  STUB_GATE=PASS (fire exit 0, restore OK) and wrong ctl=1/ntm=1 fast-fail before staging.  Evidence
  sandbox-test-fix74.log sha a31ee068...; no fire/device/flash; no secrets.* fix79b (re-freeze v14): DP-COMPL audit NO-GO fixes.  B1: removed the /root/a28-dpc-class.txt write
  (classification is the printed 'A28 DP-COMPL CLASS:' row only; box strictly read-only).  B2:
  DPC_PID initialized empty, sampler started only in the success branch, join guarded
  '[ -n "${DPC_PID:-}" ] && wait "$DPC_PID"' (SKIPPED-NOIF no longer waits on unrelated background
  jobs).  B3: parser fails closed - missing/non-numeric required counters => DATA_UNAVAILABLE;
  end<start for posts/completed => COUNTER_RESET; else NO_SUBMIT / SUBMITTED_NO_COMPLETION /
  COMPLETION_OK + DROPS_FULL; raw start/end counters always printed.  v14 shas: wrapper ba1ab41f...
  unchanged (184,603 B), rung 99b77a923e84fe6c5f6d0026ae9fb5396e18491265bf7a0184499815b411fc4b (64,511 B), WAVE-DIFF 995fd67c086898af0b03c11bde7dc525cebdff66e1ff32ffb7b11bc3bdd97545 (40,433 B); staged sandbox log
  sandbox-test-fix79b.log sha 184171468656b7210e1e80687f8610bd85c79a7558b78d84322ab3a10dca65f5 (normal + DATA_UNAVAILABLE + COUNTER_RESET); selftests 53/0 12/0
  6/0 9/0.  Pins/A28/A33/guards/launcher unchanged; preserved round385-a111/live A118 untouched; no
  fire.* fix79 (re-freeze v13): DP-COMPLETION sampler + classification for the GOOD-boot data-plane stall.
  REPORT 672/D330: GOOD boot completes WPA2 (msg1 on air, connected=1, A52 VALID-AP=1, A28 TXCOMP
  src=direct 6) but A96 PING 2/0, A93 3/0, A53 W7 client_to_ap=0 ap_to_client=0 and driver
  'data-tx tx: posts=16 completed=0 ... dropped(full=27 ...)' - submissions happen, completions never
  arrive.  New read-only background sampler 'A28 DP-COMPL BEGIN/row/SUMMARY/END' at the A96/A53
  data/ping phase: <=45 s ~2 Hz transition-only cap 200 SUMMARY; samples data-tx counters
  (posts/completed/protected/unprotected/dropped/full/timeouts from the same data_tx_status source),
  AC0 ctrl words, doorbell 0x40044064, status 0x4004C024, anchors 0x0015D7FC/0x0015D800, dfdW, the
  fix76-mapped SMAC rows and MAC 0x4004C008/0x4004C920; joined by 'wait' before DTX_B/DTX_A.  New
  one-line 'A28 DP-COMPL CLASS': NO_SUBMIT / SUBMITTED_NO_COMPLETION / COMPLETION_OK + DROPS_FULL
  flag with raw start/end counters.  Staged sandbox log sandbox-test-fix79.log covers NO_SUBMIT,
  SUBMITTED_NO_COMPLETION+DROPS_FULL (observed case: posts=0->16 completed=0->0 dropped=0->13
  full=0->27), COMPLETION_OK (completed 0->8 and 0->12).  v13 shas: rung debed4cad1282c7efe5fb0fa6980175cae2adc286f1f409c504f69d7b3b3f39b, WAVE-DIFF a0c4da58c0cb8d7a01cf41bad1fb35dfad8fe8335875bfa9325e51a02c19d6eb; wrapper ba1ab41f...
  unchanged; selftests 53/0 12/0 6/0 9/0.  Pins/A28/A33/guards/launcher unchanged; preserved
  round385-a111/live A118 untouched; no fire.* fix78c (re-freeze v12): first v11 classification fire showed A3 idx=/verdict= empty (v11 had
  dropped the IDX computation and _chainv definition) and band1 pairA=0x00000605/0x04030205
  unclassified.  Fixed: IDX from A1 h2 + 0..15 bounds guard (A1b row; out-of-range fail-closed);
  _chainv restored before use; A3 prints idx=<h2> and per-band verdict=NETDEV_OK|STALE_FACTORY|ZERO|
  OTHER with raw pairs; STALE_FACTORY matches word0=0x00000605 with any second word (covers 0x04030205
  and 0x04030201); ZERO only when both words zero; OTHER otherwise; NETDEV_OK only for
  0x00000200/0x68693501 both pairs.  A2b numeric guard (non-numeric/unavailable CB0/CB1 =>
  FAIL-CLOSED, no PA computed, numeric check printed before CB_OK); A2b-note prints perlink1 and
  treats a mismatch vs 0x00174BF0 as a witness, not a pack failure.  v12 shas: wrapper ba1ab41f...
  unchanged (184,603 B), rung 97585438... (60,086 B), WAVE-DIFF 81602517... (34,584 B); staged log
  sandbox-test-fix78c.log sha 8d4aca70... (band0 NETDEV_OK + band1 STALE_FACTORY, both NETDEV_OK, both
  ZERO, OTHER, idx out-of-range fail-closed, chainbase unavailable fail-closed); selftests 53/0 12/0
  6/0 9/0.  Pins/A28/A33/guards/launcher unchanged; preserved round385-a111/live A118 untouched; no
  fire.* fix78b (re-freeze v11): audit B1 - the VAP-CHAIN A3/A4 rows now consume the A2 chainbase values:
  CB0_PA=CB0+0x3B8000, CB1_PA=CB1+0x3B8000 (region-3 IO device CA -> PA = CA + 0x3B8000; 0x40042000 ->
  0x403FA000, 0x40062000 -> 0x4041A000, printed in the new A2b row).  If the A2 chainbase words are not
  the expected CAs the pack FAILS CLOSED: A3 row 'CHAINBASE_MISMATCH (... expected
  0x40042000/0x40062000) - SKIPPED, no NETDEV/STALE/ZERO/OTHER verdict claimed'; A4 row 'SKIPPED
  (CHAINBASE_MISMATCH ... fail-closed, no hard-coded-block verdict)'.  Audit B2: a real v10 sandbox
  log is staged at build/audit/a118fix72/sandbox-test-fix78.log (chain NETDEV_OK/STALE_FACTORY/ZERO/
  OTHER, chainbase-mismatch CHAINBASE_MISMATCH/SKIPPED, classifier CLIENT_AUTH_TIMEOUT/ASSOC_NO_4WAY/
  GOOD/UNKNOWN); the earlier 69783e27 file is the v9 dfd-only log.  v11 shas: wrapper ba1ab41f...
  unchanged (184,603 B), rung 64cd810d... (58,494 B), WAVE-DIFF e5a599b2... (32,973 B); selftests
  53/0 12/0 6/0 9/0.  Pins/A28/A33/guards/launcher unchanged; preserved round385-a111 and live A118
  untouched; no fire.* fix78 (re-freeze v10): decisive per-VAP MAC address-chain read pack + client-dud classifier.  v9's
  fire was a CLIENT-ASSOC DUD (client Authentication timed out; AP sees no 0x0B frames; assoc=0;
  eapol_posts=0) = the original 0x0B pre-class drop host-observable.  b1 decode (memo
  a118fix74-admission-decode.md sha 53671aa7): admission = per-VAP MAC block band0 CA 0x40042000 /
  band1 CA 0x40062000, 16 slots stride 0x80, pair A +0xEC/+0xF0, pair B +0xF4/+0xF8; dud = slot holds
  FACTORY 06:05:04:03:02:01 or zeros instead of 02:00:68:69:35:01.  New read-only rung rows
  'A28 VAP-CHAIN' A1-A5: helper word 0x407D1C04/object 0x401D8000+(v-0x01000000)+h0..h3; perlink0
  0x407D1C08 expect 0x00174BF0, chainbase0 0x4082CE90 expect 0x40042000, band1 perlink 0x4082DA18,
  chainbase1 0x4082DCB8 expect 0x40062000; chain pairs 0x403FA000/0x4041A000+0x80*idx+0xEC/0xF0/
  0xF4/0xF8 with NETDEV_OK/STALE_FACTORY/ZERO/OTHER verdict; band-bind byte 0x4082CBF1 + modes; driver
  vap_set_mac witness or NOT_PRESENT.  New wrapper row 'A28 CLIENT CLASS': CLIENT_AUTH_TIMEOUT /
  ASSOC_NO_4WAY / GOOD / UNKNOWN + counts.  Cleanup: stale dfdMISMATCH leftovers removed; v9 dfd
  sandbox log staged (sandbox-test-fix77c.log sha 69783e27...).  v10 shas: wrapper ba1ab41f...
  (184,603 B), rung f91cccdb... (57,895 B), WAVE-DIFF e1c24417... (32,367 B); selftests 53/0 12/0 6/0
  9/0; sandbox chain NETDEV_OK/STALE_FACTORY/ZERO/OTHER correct, classifier CLIENT_AUTH_TIMEOUT/
  ASSOC_NO_4WAY/GOOD correct.  Pins/A28/A33/guards/launcher unchanged; preserved round385-a111 and
  live A118 untouched; no fire.* fix77c (re-freeze v9): audit NO-GO #2 dfd fix.  A little-endian word at CA 0x0015D804 has
  byte[0x15D804] in the low byte and byte[0x15D805] in bits 8-15: dfdW=(word>>8)&0xff is THE dfd; the
  low byte is now labelled b804=(word&0xff) '(byte at CA 0x0015D804, NEIGHBOUR)' and ALL dfdM
  mismatch semantics are removed (word-only reader, no independent byte read claimed).  In-window row:
  'dfdW=$dfdW b804=$b804(neighbour_byte@CA15D804)'; end row states 'dfd = bits 8-15 of the
  little-endian word at CA 0x0015D804 = byte at CA 0x0015D805; b804 = low byte ... NEIGHBOURING'.  v9
  shas: wrapper 9d3445d3... unchanged, rung 695e10c2... (55,142 B), WAVE-DIFF 68bcf1ed... (28,503 B);
  selftests 53/0 12/0 6/0 9/0; sandbox word 0x00060505 -> dfdW=5 b804=5(neighbour), 0x00060506 ->
  dfdW=5 b804=6(neighbour) labelled NOT a mismatch.  Background sampler/stall cases unchanged; pins/
  A28/A33/guards/launcher unchanged; preserved round385-a111 and live A118 untouched; no fire.* fix77b (re-freeze v8): audit B1 dfd fix + sampler placement.  Both the in-window sampler and the
  end-of-fire DP-DECIDERS row now read w at containing word CA 0x0015D804, print dfdW=(w>>8)&0xff,
  dfdB=w&0xff (word-only reader: low byte of the containing word IS the byte at CA 0x0015D805) and an
  explicit dfdM=OK|dfdMISMATCH flag.  Sampler now runs in the BACKGROUND from the AP-up boundary
  (trigger=AP-up; after AP_START evidence, before A52 pre-fire/A37 poll) and is joined with
  'wait $A28IW_PID' before the end-of-fire deciders - covers AP-up -> client 4-way/A96/A53 window;
  bounded <=90 s, ~2 Hz, transition-only, cap 200, SUMMARY kept; end-of-fire rows remain.  v8 shas:
  wrapper 9d3445d3... unchanged (183,619 B), rung 862c74b8... (55,057 B), WAVE-DIFF 690ef57e...
  (28,418 B); selftests 53/0 12/0 6/0 9/0; sandbox dfd no-mismatch -> dfdW=5 dfdB=5 dfdM=OK,
  mismatch -> dfdW=5 dfdB=6 dfdM=dfdMISMATCH, shortened background sampler -> BEGIN + 2 transition
  rows + SUMMARY(rows=2 cap=200) + END.  Pins/A28/A33/guards/launcher unchanged; preserved
  round385-a111 and live A118 untouched; no fire.* fix77 (re-freeze v7): read-only IN-WINDOW AC0 submission sampler added to the rung (bounded <=90 s
  at ~2 Hz, transition-only compact rows, hard cap 200, 'A28 DP-INWINDOW BEGIN/row/SUMMARY/END'):
  AC0 ctrl CA 0x00175000 words, doorbell 0x40044064, status 0x4004C024, anchor CA
  0x0015D7FC/0x0015D800 (fw head/tail), dfd from CA 0x0015D805>>8, and fix76-mapped SMAC deciders
  (macblk/framectl/slot5/desccls/builder_ran/staged/submitted) + MAC 0x4004C008/0x4004C920; f3=NA
  (no verified g1 id499 CA) with the A28 0x01F3 witness kept at end-of-fire.  End-of-fire decider rows
  and A28 witness/A33 env unchanged.  v7 shas: wrapper 9d3445d3... unchanged (183,619 B), rung
  70bd04d1... (54,175 B), WAVE-DIFF 053fbccf... (27,099 B); selftests 53/0 12/0 6/0 9/0; sandbox STALL
  -> 2 transition rows + summary (db 1->2, anchor move), CONSISTENT -> 1 row + summary.  Pins/guards
  unchanged; preserved round385-a111 and live A118 untouched; no fire.* fix76 (re-freeze v6): SMAC decider CA->PA mapping corrected per REPORT 662 (v5 +0x406B8000 is the
  CPU0 fw-RAM rule, not the SMAC window).  Verified mapping (build/audit/a118fix74-smacreq-decode.md
  line 4 + transport.c region 1): SMAC DTCM local 0x10000 = CA 0x410000, window BAR0 0x1D0000 ->
  phys 0x401D0000, so PA = 0x401D0000 + (CA - 0x410000).  Rung rows use _smac() and print primary +
  legacy values with MAPPED/UNMAPPED verdicts plus a mapping self-test row; macblk (0x4004C000) and
  slot5 (local 0x0001651C) get PASS/CHECK/UNMAPPED.  v6 shas: wrapper 9d3445d3... unchanged
  (183,619 B), rung 099fec7d... (51,867 B), WAVE-DIFF a3dbe1fd... (24,776 B); selftests 53/0 12/0
  6/0 9/0; sandbox mapped -> macblk PASS/legacy UNMAPPED, slot5 PASS/legacy UNMAPPED; unmapped -> all
  UNMAPPED flagged.  Pins/A33/A28/guards/launcher unchanged; preserved round385-a111 and live A118
  untouched; no fire.
* fix75 (re-freeze v5): A28 validity witness fix (non-weakening) + DP AC0 read-only decider rows +
  prepared DP recovery proposal.  A28: the legacy 'mgmt TX completion' witness was ALREADY 0 in the
  preserved proof-era attempt7 (prior-dud/fire-attempt7-VALID-TXPLANE.log tx_completions=0 with
  auth_posts=48 assoc_rsp_tx=2) - historical/stale, not a regression; attempt7 did not satisfy A28.
  Wrapper now counts carrier posts (data_eapol_direct across a28 dmesg/early/box-out/fire, max) and
  selects the first witness mgmt -> direct -> assoc_rsp -> auth_posts, printing 'A28 TXCOMP SRC:'
  (src/count + component counts + the attempt7-0 note); A28_VALID requires the witness >=1 (other
  conditions unchanged; no witness => invalid).  A33 PROOF_ENV stays proven 0/2.
  B: new read-only rung 'A28 DP-DECIDERS:' rows - ac0 ctrl CA 0x00175000 words, doorbell CA
  0x40044064 / status CA 0x4004C024, anchors CA 0x0015D7FC/0x0015D800, dfd CA 0x0015D805, SMAC
  deciders CA 0x00411994 (expect 0x4004C000), 0x00411AC0, 0x00414334 (expect local 0x1651C),
  0x004119BC (class), 0x00411BAC (builder-ran), 0x004119AC (staged), 0x00411C08 (submitted), MAC
  format word CA 0x4004C008 and no-queue bit CA 0x4004C920; PA = CA + 0x406B8000 (fw-RAM; verified
  via A14 authgate) / CA + 0x3B8000 (region-3 IO).  C: RECOVER_DP default-0 proposal PREPARED ONLY
  (one bounded AC0 re-arm on the A112 wedge signature; reaper free + re-post same descriptors + one
  doorbell re-ding; risks/gating documented; NOT implemented).  v5 shas: wrapper 9d3445d3...
  (183,619 B), rung df7bb6d1... (50,430 B), WAVE-DIFF c39db2d4... (23,354 B), manifest ac23d5f2...
  (25,905 B); orchestration/launcher unchanged (75241bf3/9173ca0d); pins unchanged; selftests
  53/0 12/0 6/0 9/0; A28 witness sandbox: mgmt-only valid=1/mgmt, proven-direct valid=1/direct
  (count 47), assoc-only valid=1/assoc, auth-only valid=1/auth, no-witness valid=0/none.  Preserved
  round385-a111 untouched; live A118 untouched; no fire/device/flash.

## A118-fix71 - g1 item[20]/[21] decode + READ-ONLY instrumentation (round468)

* Static decode (A12 sections 2/4-5, A13 G2/I1, A14 section 5.2): the group1 HCC item array is
  **0x001191B8** (static template, also reachable live via group array: gbase = u32[0x00171FC4],
  item_array = u32[gbase+0x10]); item layout is 16 B, the per-item post-stats counter is the u32 at
  **item_array + id*16 + 8** (A12: g1 id13 stats = +13*16+8; A13 I1) => **item[20] (g1/id0x14
  firmware-local report) counter CA 0x00119300, item[21] (g1/id0x15) counter CA 0x00119310**, 32-bit
  little-endian.  The driver reads the pointer chain (u32[0x00171FC4] -> +0x10) and validates the
  result is in the fw-RAM CA range before reading the two counters - bounded, read-only.
* `data-tx split_confirm:` now exposes (format updated, same single once-per-status-read sample):

      data-tx split_confirm: chip501=0x%02x la=0x%08x/0x%08x/0x%08x vlist=%u cc=0x%02x/0x%02x/0x%02x/0x%02x g1=0x%08x i20=0x%08x i21=0x%08x n=%u

  where g1 = the live item_array pointer (expect 0x001191B8), i20/item21 = the raw 32-bit counters.
  Nothing else changes (chip501 CA 0x00171329; la = band0 lastauth band+0x1AC4..; vlist u8[0x15CA1A];
  cc = band0 RXCTX block CA 0x001758B0 fields).  Strictly read-only, one bounded sample per status
  read, no writes/loops; params 121; defaults byte-identical.
* **fix71b (audit B1/B2) range validation:** gbase must satisfy the driver's fw-RAM CA window AND
  the full accessed span: `gbase >= 0x00100000u && gbase <= 0x0217FFECu` (the +0x10 word touches
  gbase+0x10..+0x13; 0x02180000 - 0x14) before reading gbase+0x10; iarr must satisfy
  `iarr >= 0x00100000u && iarr <= 0x0217FEA4u` (counters at iarr+0x148 and iarr+0x158..+0x15B;
  0x02180000 - 0x15C) before the two counter reads.  Any failure fails CLOSED: iarr/counters stay 0
  (`g1=0x00000000 i20=0x00000000 i21=0x00000000` on the line) - no speculative CA read.  Line format
  unchanged.  Build pins now module bffe25d5 (2,356,664 B), deploy 9fe0d0bd (738,200 B), patch 0088
  0a412953 (246,923 B / 5761 lines / 107 hunks / 20 files); KAT 28/28 exit 0 (A68 122/122; TrackA-5
  87/87; harness 55/55); fwd/rev identical (build/audit/a118fix71b/).
* Expected first-fire reads (GENUINE NO-AUTH boot, after the client auth burst): `chip501=0x02`;
  `la=0/0/0`; `g1=0x001191b8`; **i20/i21 delta across the auth burst is the decisive field**: delta>0
  => the firmware-LOCAL g1 id0x14/0x15 report path ran => **SPLIT confirmed** (scoped CA
  0xB9D16-0xB9D20 patch candidate; OWNER APPROVAL required); delta=0 => the frame never reached the
  local-report path either => pre-class/log-free drop => **NOT addressable read-only => STOP** and
  record the firmware-side consequence.  (cc counters static 0 would support the latter.)
* Build pins: module d8f3c407 (2,356,644 B, params 121), deploy dc271791 (738,184 B), patch 0088
  77b26f6e (246,246 B / 5751 lines / 107 hunks / 20 files); two clean byte-identical builds (CC=64,
  warnings=0, ALL GATES PASS); FULL KAT 28/28 exit 0 (A68 122/122; TrackA-5 87/87; harness 55/55);
  fwd/rev identical (build/audit/a118fix71/).

## A118-fix70 - bounded READ-ONLY SPLIT-route confirm instrumentation (round467)

* Follow-through of fix69 memo (sha 6ab3b596): NO firmware patch; bounded read-only confirm first.
  New compact READ-ONLY line emitted once per status read at the same instrumentation point as
  mgmt_cls:

      data-tx split_confirm: chip501=0x%02x la=0x%08x/0x%08x/0x%08x vlist=%u cc=0x%02x/0x%02x/0x%02x/0x%02x g1=NA/NA n=%u

  Address provenance (all from verified decode/read sets; g1 item array NOT read - base [U]):
  chip501 = CA 0x00171329 (authgate mirror; A14 audit section 11.1; expect 0x02);
  la = band+0x1AC4/+0x1AC8/+0x1ACC (band0 lastauth ts/seq/SA; band = u32[mctx+0x4B8], A12/A14;
  expect 0 on a no-auth boot); vlist = u8[0x0015CA1A] (band-VAP list count, A14 EV-456);
  cc = band0 RXCTX block CA 0x001758B0 (band0 dev object CA 0x00174BF0 + 0xCC0; A12 O6 / A13 B0 /
  A16 pins - fix70b audit B1 correction): fields +0xCC5/+0xCCC/+0xCCD/+0xCCE = CAs 0x001758B5 /
  0x001758BC / 0x001758BD / 0x001758BE (crx-builder G8 drop / post-failure family). NOT bandobj+0xCC5.
  g1 item[20]/[21] (item_array+0x148/+0x158 in the fix69 spec): **FLAGGED [U]** - the item-array base
  is not in a verified read set, so it is NOT read; the line shows `g1=NA/NA` so a fire cannot
  mistake zeros for real counters.  Strictly read-only, one bounded sample per status read, no
  writes/loops/new addresses beyond the verified ones; params 121 unchanged; defaults byte-identical.
* Expected first-fire reads (NO-AUTH boot): `chip501=0x02`; `la=0x00000000/...` (no auth-block entry);
  `vlist`/`cc` showing the band decoded the burst; **the decisive field is the g1 item delta, which is
  NOT yet available** - until the item-array base is audited, the SPLIT hypothesis cannot be closed:
  delta>0 on item20/21 during the auth burst (once instrumented) => SPLIT confirmed; delta=0 (or no
  local-report activity) => pre-class/log-free drop => NOT addressable read-only => STOP.
  If `la` is non-zero on the no-auth boot, the auth block DID run (contradicts the fires' baseline) -
  re-open the forwarder analysis.
* Build pins: module fd46c6d3 (2,356,088 B, params 121), deploy fbade500 (737,984 B), patch 0088
  c9c92c27 (244,524 B / 5711 lines / 107 hunks / 20 files); two clean byte-identical builds (CC=64,
  warnings=0, ALL GATES PASS); FULL KAT 28/28 exit 0 (A68 122/122; TrackA-5 87/87; harness 55/55);
  fwd/rev identical (build/audit/a118fix70/).

## A118-fix68 - bounded READ-ONLY class-object confirm instrumentation (round465 fix67b/68)

* Audit B1/B2/B3 corrections applied to the fix67 proposal memo, this report and the pins (see the
  image-pins paragraph above and the fix67 memo: confirm read set = u32[mctx+0x04] TYPE and
  u32[mctx+0x0E] STATE read SEPARATELY - u32[mctx+0x0C] does not contain the type; R1 NOT APPLICABLE /
  R2 NOT IMPLEMENTED / R3 executed once-and-insufficient; image pins stock 7fc87e20 -> PD4 cfe24bfb ->
  F1b bac39a19 with byte-identical gate/patch sites).
* NEW small READ-ONLY instrumentation, params 121 UNCHANGED: `hdtx_mgmt_cls_sample()` reads the
  existing verified mctx words once per status read - class-object pointer mctx, the class TYPE word
  **u32[mctx+0x04]**, the class STATE word **u32[mctx+0x0E]** (the fix67 FC 0xB0 forward-flag
  source) - and emits a compact first line:

      data-tx mgmt_cls: p=0x%08x w04=0x%08x w0e=0x%08x n=%u

  Strictly read-only, one bounded read set, no writes/loops/new register addresses; no behavior
  change; defaults unchanged (params 121).
* Expected first-fire reads (bounded read-only confirm): on a NO-AUTH boot vs a HEALTHY msg1 boot the
  class type/state words should DIFFER (healthy pin: type=2, state=1); if the state word equals 1 on
  the no-auth boot too, the 0x906C8 flag-source hypothesis is refuted and the alternate site is the
  forwarder return path (CA 0x91948, log 0x7F8) - NO firmware patch should be attempted until further
  decode.
* Build pins: module ec102abd (2,354,524 B, params 121), deploy d02cb5a8 (737,288 B), patch 0088
  d0a8e17c (241,487 B / 5652 lines / 107 hunks / 20 files, +4628/-122); two clean byte-identical
  builds (CC=64, warnings=0, ALL GATES PASS); FULL KAT 28/28 exit 0, A68 121/121, TrackA-5 87/87,
  harness 55/55; fwd/rev identical (evidence build/audit/a118fix68/).
