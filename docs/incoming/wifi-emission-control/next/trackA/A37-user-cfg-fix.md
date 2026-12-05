# A37 - the per-STA TX-context fix patch: the corrected user_cfg family (0x07D7/0x07D1/0x07D5/0x07D3/0x07D4) behind the existing ap_mlme_user_cfg parameter

STATUS: host-only Phase-A37 deliverable of lane wifi-emission-control, TrackA. It is the
driver-patch lever for the A36 finding that the A35 data-class non-fetch is preceded by a
missing firmware per-STA context: the vendor installs a five-frame user_cfg family at
association (0x07D7/0x07D1/0x07D5/0x07D3/0x07D4) and our line sent none of it
(ap_mlme_user_cfg=0), so the associated firmware user's 0x07D5 nrates cell (user+0x29) was
never measured before this patch: the A35 historical rx_attrib "b29=0x00" is a different byte
(user+0x1D, decimal +29), not the nrates cell. The driver already had a placeholder
hap_post_user_cfg() with wrong bodies (AID at body[0..1] everywhere, zeros elsewhere); this
patch replaces it with the A36-decoded bodies (firmware-reader and vendor-host-builder
cross-matched), posts the family from the AP MLME work item after user_add g0 id7 + the
0x07D2 state-3 sync, makes each post fail-closed without aborting the association, and adds
two read-only witnesses (the firmware user's +0x29 nrates byte in cfg80211_status, the
per-(user,TID) TXQ count cells in dp_tx_status). No parameter is added (ap_mlme_user_cfg
already exists; param count stays 101); at the default 0 the function is never called and
the accepted line is unchanged. No firmware change, no new MAC registers, no fire-script
edit, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

REVISION R1 (2026-12-05, audit a37-verify M2): the b29 witness read offset is corrected from
user-object +0x1C (byte +0x1D - the rx_attrib decimal +29 field) to +0x28 (byte +0x29, the real
0x07D5 nrates cell written by firmware CA 0x083F84-0x083F8A). Patch 0017 was regenerated in
place (no separate 0018) and the R1 pins below supersede the R0 pins; only the witness read
offset changed - the five frame bodies, the fail-closed loop, the TXQ-count witness and the
default-off proof are otherwise unchanged. Expected nrates value after the family install for
this client = 0x0C (12 rate bytes: assoc IE id1 len 8 + IE id50 len 4). The pre-fix value of
the true +0x29 cell is [U] (never measured).

Pins (full detail in evidence/A37-pins.txt):
- module 1,958,440 B sha256 b5ab1feff6d94959455aaf143344203e4411c34cc345a1baac7a8a48f431d887 (101 params)
- strip-debug deploy 581,428 B sha256 3d9b0a6a1eb70a74fdbdd303dc0e224dc75104fb9c8f13525cb161551ccc2af5
- patch 0017 sha256 0e011304d91dd80df56f72b31023dfa5c5fb527efcc2683ce367a730af6691a0, 11,571 B, 319 lines, 7 hunks, 2 files (R1, updated in place)
- KATs 116/116, 87/87, 85/85 (unchanged host logic units)
- build gate unchanged: EXPECT_PARAMS=101, EXPECT_CC=63; tools/build.sh sha256 cae473ca...

## 0. What changed (and the parameter)

The pre-existing A29 parameter ap_mlme_user_cfg (uint, 0644, default 0) is now actually
implemented for a real install:

| value | behaviour |
| --- | --- |
| 0 (default) | accepted line exactly: hap_post_user_cfg() is never called (the call site is guarded), no per-user config frame is built or posted, param count unchanged |
| 1 | after user_add g0 id7 + the 0x07D2 state-3 sync at association, post the five vendor frames 0x07D7, 0x07D1, 0x07D5, 0x07D3, 0x07D4 with the A36-decoded bodies; each post fail-closed (counted/logged, remaining frames still attempted, association never aborted) |

Bodies (AID = the user_add g0 id7 user id; STA MAC = the associating station; rates from the
association request's Supported/Extended Supported Rates IEs):

| frame | len | body |
| --- | --- | --- |
| 0x07D7 user_cap_syn | 16 B | [0..11] 12-byte cap blob (zeros for this ht_mode=0/vht_cap=0 fixture); [12..13] AID; [14..15] 0 |
| 0x07D1 user_info_syn | 16 B | [0..1] AID; [2] cur bw 0 (20 MHz); [3] avail bw; [4..6] protocol modes (legacy=0); [7] assoc state 3; [10] PMF 0; [11]/[12] 0 |
| 0x07D5 user_rate_info_syn | 0x90 B | [0..1] AID; HE/VHT/HT handles 0; [0x80] nrates; [0x81..0x8C] legacy rate bytes; [0x8D] protocol mode 0 (legacy) |
| 0x07D3 user_mpdu_info_depth | 4 B | [0..1] AID; [2] depth 0 (first run) |
| 0x07D4 init_user_security_port | 8 B | [0..5] STA MAC; [6..7] 0 |

## 1. A36 H2/H3 mapping

| A36 item | verdict in A36 | this patch |
| --- | --- | --- |
| H2 missing per-STA TX/rate/security context family (leading) | [I cause / V gap]: vendor sends 0x07D1/3/4/5/7 at assoc; our line sends only user_add + 0x07D2; the A35 "b29=0x00" is the user+0x1D byte (decimal +29), NOT the +0x29 nrates cell; the true cell was never measured pre-fix [U] | implemented: corrected family posted after user_add + state-3 with the per-frame bodies above; the R1 read-only witness reads the true +0x29 cell (expected 0x0C for this client) so the family install is directly visible in cfg80211_status, and the per-(user,TID) TXQ count cells are visible in dp_tx_status |
| H1 queue-key mismatch (A34 leading) | REFUTED as the whole answer (A35: user-1 cell bound wptr=4, rptr=0) | unchanged; data_tx_user=1 stays in the fire line |
| H3 data-class entry encoding/header-info (second) | OPEN, second: the pump does not inspect the ring ctl bits; a class gate would sit in the SMAC/HAL after the request | not patched (one idea per fire); the corrected same-boot class control (type-1 then type-4 on user 0, AFTER association) rides along in the fire plan and its rptr delta decides H3 |
| H4 pump not triggered | OPEN, lower: needs the firmware OAM log | not patched; read pack unchanged |
| H5 TXQ 0x524 vs 0x564 SMAC bind offset | OPEN [V offsets / U meaning] | not patched; the txq-count witness prints the user-0 and peer-user words so the read pack can see the candidate blocks |
| H6/H7/H8/H9/H10/H11 | refuted / instrument-invalid in A36 | untouched |

The fire reads three new observables: (a) the five frame-post lines named
"ap_mlme_user_cfg" with keys 0x07D7/0x07D1/0x07D5/0x07D3/0x07D4 and no refused lines; (b) the
R1 nrates witness reading the true user+0x29 cell (expected 0x0C = 12 rate bytes after the
0x07D5 post; 0x00 would mean the worker did not apply the body); (c) the per-(user,TID) TXQ
count cells and the existing u1t0 ring-cell rptr.

## 2. The exact patch (2 files)

**hi5622_ap_mlme.c**
- hap struct: new u32 assoc_user_cfg_refused next to assoc_user_cfg.
- hap_collect_rates(): walks the association request IEs and collects the Supported Rates
  (id 1) and Extended Supported Rates (id 50) bytes in IE order into a 12-byte array (the
  A36 body window), preserving the bytes exactly as sent.
- hap_post_user_cfg(aid, sta, ies, ies_len): rewritten. Same g0 id1 config-event carrier
  and the same wire layout as before (hdr[12] token[8] key[2] len[2] body[len] pad[4],
  hi5622_frame_post(..., "ap_mlme_user_cfg")); the body is now built per key with the A36
  layouts above. Each refused post increments assoc_user_cfg_refused, logs
  "user_cfg key 0x%04x AID %u NOT posted (%d) - continuing (assoc not aborted)" and the loop
  continues; success increments assoc_user_cfg. Returns the first error (caller logs, assoc
  continues).
- Call site (in hap_handle_assoc, after the 0x07D2 state-3 post and before the station
  notify): passes aid, req.sa, req.ies, req.ies_len; still inside
  "if (hi5622_ap_mlme_user_cfg)".
- New read-only hap_user_rate_witness(): resolves the associated firmware user object like
  the rx_attrib authuser probe (fw-cpu table 0x171510: count@+0, stride@+4, object base@+0x14
  = 0x171524; allocator bitmap pointer @ 0x171520), bounds-checks the table/object, and
  reads the aligned word at user-object +0x28 and takes byte 1 (the true user+0x29 nrates
  cell the 0x07D5 worker writes) through hi5622_fw_ram_read only (no writes, no /dev/mem, no
  lock); the R1 .text sequence is add r1,#40 (0x28) / bl hi5622_fw_ram_read / ubfx r0,r0,#8,#8
  at 0x3598c (evidence/A37-guard-disasm.txt).  Returns SKIPPED instead of a value if the
  window/table/bit is not valid.
- hi5622_ap_mlme_status_line(): appends the compact witness line
  "ap-mlme user_cfg w: param=%u aid=%u nrates=0x%02x fw|SKIPPED-... cfg_posts=%u
  cfg_refused=%u (fw user+0x29, A36 b29)" (the payload of cfg80211_status).

**hi5622_dp_txrx.c**
- dp_tx_status A34 block: adds the read-only per-(user,TID) host TXQ count cells
  (u0t0 and the bound peer user, typically 1) read from the local host-DRAM txq_table at
  0x524 + 0x40*user + 2*tid - the exact words the firmware AP TX pump reads through
  FUN_0008d338. No device access, no write; SKIPPED when the table is absent.

No other file changed; no parameter added/removed; the accepted line at
ap_mlme_user_cfg=0 is untouched.

## 3. Default-off proof

Source: hap_post_user_cfg() is reached only from the single call site inside
"if (hi5622_ap_mlme_user_cfg)", and the function contains all new framing/body logic; at 0
no per-user config frame is built or posted. The two new witnesses are read-only status
paths (firmware RAM read via hi5622_fw_ram_read / local host-DRAM read).

Built module (evidence/A37-guard-disasm.txt): the parameter is .bss 0xcd4; the compiler
anchors the guard as .LANCHOR1 = 0x40c (hap base) with [r5 + 0x8c8] = 0xcd4, so the
hap_work disassembly shows:
  348dc: ldr r3, [r5, #2248]  ; 0x8c8 -> hi5622_ap_mlme_user_cfg
  348e0: cmp r3, #0
  348e4: bne 34b80            ; parameter != 0 -> post the family
  348e8: (parameter == 0 -> falls through to the notify path; no call)
  34b8c: bl 335b0 <hap_post_user_cfg>
The call appears exactly once in the module; the only way to reach it is the parameter!=0
branch. Params=101 (unchanged) in both builds; the two clean builds produce identical
module and deploy bytes.

## 4. Expected fire evidence (A36 section 6.3)

| instrument | A35 fire (before) | expected with the corrected family |
| --- | --- | --- |
| cfg80211 "user_cfg w" nrates (true +0x29 cell) | [U] (the A35 rx_attrib b29=0x00 is the wrong byte, +0x1D) | 0x0C expected after the 0x07D5 post (12 rate bytes; direct H2 witness) |
| dmesg | no user_cfg posts (param 0) | five ap_mlme_user_cfg frame-post lines (keys 0x07D7,0x07D1,0x07D5,0x07D3,0x07D4); no "NOT posted" lines |
| data_tx_status | posts=4 completed=0 eapol tx=0 msg1=0; u1t0 wptr=4 rptr=0 | completed>=1, eapol tx>=1, msg1>=1; u1t0 rptr>0 |
| dp_tx_status | u1t0 {0x84007000,4,0} | u1t0 {ring,4,>0}; "A34 txq counts" u0t0/u1t0 rows readable |
| class control (corrected) | A35 run invalid (pre-assoc, one class) | after assoc type-1 then type-4 on user 0: final u0t0 rptr == wptr0+2 -> class not the gate (H2 lead); +1 -> mgmt fetched, data not (H3 leads); +0 -> neither (H2/H4/H5) |
| client | associated, 4-way timeout, zero EAPOL-Key lines | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |

## 5. Fire plan (A36 section 6; one attended ENTRY-WITNESS F1b fire)

Line: the A35 line (wrapper/param lineage; A35 deploy d4db5479... replaced by the new
build) + data_tx_user=1 + ap_mlme_user_cfg=1; one cold boot, one module load, no rmmod;
recovery door armed, bench link PASS, UART read-only. Keep the A28/A30/A33/A35 gates and
verdict blocks unchanged. Module params:
    data_tx=1 data_tx_peer=1 data_tx_protect=0
    data_tx_timeout_ms=2000 data_tx_ap_gate=1 data_tx_recover=1
    ap_mlme=1 ap_mlme_assoc_fix=1 ap_mlme_notify_late=1 assoc_tx_aid=0
    data_tx_user=1
    ap_mlme_user_cfg=1        (A36 lever; expected param count still 101)
Rung additions (owner-side; this patch edits no fire script):
- add ap_mlme_user_cfg=1 to the intent/param gate (params still 101);
- move the class-control block to AFTER the STA association and the first EAPOL posts
  (A36 section 2.6): read dp_tx_status u0t0 baseline -> echo 1 > dp_tx_frame (mgmt class)
  -> >=200 ms -> echo 4 > dp_tx_frame (data class) -> one echo 1 > dp_tx_complete_poll
  -> final dp_tx_status/dp_rings u0t0;
- sample the H2 witness at least twice (right after the association, where the family posts
  already happened inside the assoc handler, and again after the client window):
  cfg80211_status "ap-mlme user_cfg w" nrates (the true +0x29 cell, expected 0x0C); note the
  rx_attrib "b29" number is the +0x1D byte and must not be used as the nrates baseline;
- capture after the client window: data_tx_status, dp_tx_status (u0t0 AND u1t0 + the txq
  counts), dp_txq_table, dp_rings, dp_mac_ext, full dmesg, windowed client
  kernel/supplicant.

- ENTRY WITNESS (mandatory for a valid read): user-1 cell at CA 0x010608B0 with ring != 0
  and wptr >= 1; the five ap_mlme_user_cfg posts visible; and the config witness nrates ==
  0x0C after the family posts (the true user+0x29 cell; 0x00 means the 0x07D5 worker did not
  apply the body). No entry witness or no family posts -> INVALID.
- PASS-STEP: data_tx_status completed>=1 AND eapol tx>=1 AND msg1>=1, AND the client
  supplicant/kernel log shows an EAPOL-Key RX witness in the same windowed log.
- PASS-FULL: CTRL-EVENT-CONNECTED (4-way completes; implies msg1/msg3 completed and the RX
  side delivered msg2/msg4).
- PARTIAL-TX: user-1 cell rptr advances / completed>=1 but the client still shows no
  EAPOL-Key RX -> next wall is on-air/rate/RX, not the fetch (record, no retry in the same
  boot).
- FAIL: user-1 rptr still 0 and no client EAPOL-Key line -> H2 refuted; use the same fire's
  class-control rptr delta to pick H3 (rptr advanced by exactly the type-1 entry) or H4/H5
  (rptr unchanged), then next decode.
- INVALID: any standard A28/A30/A33/A35 gate failure (module sha/size/params, F1b identity,
  page golden 0x86807fef/7/2/0xabcd, mask CA 0x400008=0, staging 0), AP_START absent,
  assoc/entry witness missing, class control not executed/recorded or still
  pre-association, non-empty post-run data_tx_status absent.
- STOP rules: unchanged from A33/A35: no reload/reset in the session; a failed table
  read-back closes the lane; page/mask drift -> stop; H2D refusals beyond the liveness stub,
  heartbeat stop, SError/panic -> stop; one completion poll per load.

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS stays 101, EXPECT_CC 63 (no parameter added); tools/build.sh
  sha256 cae473ca... unchanged since A35.
- Two clean builds: CC=63 warnings=0 errors=0 params=101, vermagic 6.18.60 SMP mod_unload
  ARMv7 p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Patch 0017 (R1, updated in place): 11,571 B, 319 lines, 7 hunks, 2 files, +224/-20; forward apply on fresh
  pre-edit bases reproduces the edited tree; reverse reproduces the bases; regenerating the
  diff reproduces the installed patch; git apply --check OK.  R1 differs from the superseded R0
  patch only in the witness offset line (0x1C -> 0x28) and its comment.
- Scope: exactly hi5622_ap_mlme.c and hi5622_dp_txrx.c changed; service.c (A25),
  hi5622_scan.c (A32), hi5622_dp.c/hi5622_data_tx.c/.h/hi5622_dp_txrx.h (A34/A35), the F1b
  image, the tracked firmware and every fire script untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28+A30+A32+A35 tree)
    mkdir -p /tmp/a37/snapshot
    cp -p <tree>/hi5622_ap_mlme.c <tree>/hi5622_dp_txrx.c /tmp/a37/snapshot/
    sha256sum /tmp/a37/snapshot/*   # see evidence/A37-pins.txt

    # 1. build gate: unchanged (EXPECT_PARAMS=101)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a37/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a37/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect b5ab1fef... / 3d9b0a6a... both times

    # 3. KAT
    OUT=/tmp/a37 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0017 from the pre-edit copies + the edited tree
    cd /tmp/a37
    : > 0017-user-cfg-fix.patch
    for f in hi5622_ap_mlme.c hi5622_dp_txrx.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0017-user-cfg-fix.patch || true
    done
    sha256sum 0017-user-cfg-fix.patch   # 0e011304...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A37-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A37-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the vendor sends the five-key user_cfg family at association with the layouts used | [V host module] / [V firmware readers] | A36 section 3.5: vendor builders CA 0x63344/0x633E8/0x634C4/0x635CC/0x6387C and firmware readers 0x083EF5/0x087C55/0x083F4D/0x082F51/0x0A15A9; cross-matched byte for byte |
| our line sent none of it at ap_mlme_user_cfg=0 | [V] | A35 intent + assoc dmesg (only user_add + 0x07D2); source guard |
| the value of the true 0x07D5 nrates cell (user+0x29) before this patch | [U] | never measured: the A35 rx_attrib "b29=0x00" is the user+0x1D byte (decimal +29), a different field; the R1 witness measures +0x29 |
| at ap_mlme_user_cfg=0 the accepted line is unchanged and no frame is posted | [V] | source guard + built-module guard branch + identical-build determinism; param count stays 101 |
| at 1 the five frames are posted after user_add + state-3 with the decoded bodies | [V] | source: post order and bodies; the fire sees the five frame-post lines |
| the 0x07D5 worker will accept the body and set user+0x29 to 0x0C | [I] | depends on the firmware's rate-table validator (zero HE/VHT/HT handles); the fire's R1 witness decides |
| the family install makes the data-class fetch work (H2 as cause) | [I] | A36's leading hypothesis; PASS-STEP/PARTIAL-TX/FAIL branches decide |
| H3 class/header-info gate | [U] | corrected same-boot type-1/type-4 class control after association decides |
| H4 pump trigger / H5 0x524-vs-0x564 meaning | [U] | OAM-log read / txq-count witness + next decode; not patched |
| no on-air capture | [U] limit | PASS-STEP relies on the client's own EAPOL-Key RX witness |

## 9. Risks (A36 section 7 + patch-specific)

1. H2 is [I] as the cause even though the gap is [V]: the HAL request builder behind the
   firmware gate was not decompiled; the fire is the discriminator.
2. Zero/partial bodies may not be a valid install. 0x07D5 is the critical frame: nrates and
   the legacy rate bytes are deterministic from the assoc IEs, but the HE/VHT/HT handles stay
   0 for this ht_mode=0/vht_cap=0 line. If the firmware's rate-table validator rejects the
   body, the nrates witness stays 0x00 and the family is not applied - that is the first thing
   the fire reads (expected 0x0C = 12 rate bytes).
3. 0x07D3/0x07D7 payload values are unknown (vendor user-object fields +0x7BC/+0x44); they
   are posted with the decoded layout and zero payload for the first run.
4. AID == firmware user id is [I] for the body user fields; the builder and authuser ids 0/1
   support it, the fire's witness/fetch decide.
5. The rate bytes are posted as sent (802.11 rate codes, basic bit preserved); the
   firmware's expected bit meaning is [U]. If the client omits rate IEs, nrates is 0.
6. The class-control timing in the fire must be after association; if the owner cannot move
   it, the class answer stays [U] (and the family result is the primary read).
7. H5 (0x524 vs 0x564 SMAC bind) is not fixed in this fire (one idea per fire); the txq-count
   witness lets the read pack see the candidate blocks.
8. The b29 witness adds a read-only firmware-RAM read to cfg80211_status: it is bounds-gated
   and SKIPPED when the window/table is not ready; no write path exists in the file (grep
   count 0 for both write helpers).
9. No on-air capture: PASS-STEP uses the client's own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A37-build-gates.txt, A37-build1-gates.out, A37-build2-gates.out - the two clean
  builds (params=101 unchanged)
* evidence/A37-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A37-build1.log, A37-build2.log - raw build logs
* evidence/A37-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A37-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, scope
* evidence/A37-guard-disasm.txt - built-module default-off guard evidence (parameter anchor,
  guarded single call site, read-only witness paths)
* evidence/A37-readout.txt - the corrected family bodies with provenance, the carrier and
  fail-closed semantics, the witness rows, the expected fire observables and the fire plan
* evidence/A37-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a37/
* A36 is the decode this implements; A25/A28/A30/A32/A34/A35 were not edited.

## 11. Revision history

- **R0 (2026-12-05)**: first A37 patch/report (module 9eab0a29..., deploy 7095056e..., patch
  0017 sha 089be780..., 11,210 B).  Cited the A35 rx_attrib "b29=0x00" as the nrates cell.
- **R1 (2026-12-05, audit build/audit/a37-verify.md M2)**: the witness read the word at
  user-object +0x1C and shifted to byte +0x1D - the rx_attrib decimal +29 field - not the
  0x07D5 nrates cell (user+0x29, written by firmware CA 0x083F84-0x083F8A; vendor builder
  0x633E8; expected 0x0C for this client).  Code fixed to read the word at +0x28 and take byte
  1; patch 0017 regenerated in place (no separate 0018); evidence records and the A36
  historical note corrected; module b5ab1fef..., deploy 3d9b0a6a..., patch 0017 sha
  0e011304....  All R1 builds/tests repeated (2x clean build identical, KATs 116/87/85, patch
  forward/reverse/regen identical).
