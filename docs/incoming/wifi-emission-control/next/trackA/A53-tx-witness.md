# A53 - the round306 data-TX witness module (W1 last-MPDU, W2 tx_ba/completion, W3 cells, W4 log-store; witness-only, params stay 107)

STATUS: host-only Phase-A53 deliverable of lane wifi-emission-control, TrackA.  This is a
WITNESS-ONLY module build for the next diagnostic fire (round306-a53-datatx): no functional
behavior change, no wire change, no new register/firmware write, no new parameter (params stay
107).  It adds four read-only witness rows to the existing sysfs read packs: W1 the first 64 bytes
of the last posted MPDU (host-memory snapshot), W2 the host tx_ba ring entries + the last g0-id0
completion payload already in the driver, W3 the user/VAP/per-TID firmware cells (user+0xF1
rate-install bytes, per-band validity bytes, the per-user rate row, VAP +0x144c/+0xd6c/+0xd6d),
and W4 a filtered in-window log-store capture for the eight filler-stage ids.  No device contact,
no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire script edit.

Pins (full detail in evidence/A53-pins.txt):
- module 2,021,964 B sha256 030ec1b9dd2ad8da820307b4b71c4e5f373073e2da22840b9df64824b926ea4f (107 params, UNCHANGED)
- strip-debug deploy 609,140 B sha256 7ab7f6a485d2e6eda434deb0c27a3e5e34a3b598f85fa83b7b782a08493b70b6
- patch 0028 sha256 57dd95377285f09fb30ce26cf34b9a54f3fbadf35544de8e1541f51944858fc9, 10,583 B, 286 lines, 10 hunks, 3 files (+201/-2)
- KATs 116/116, 87/87, 85/85, 65/65, 47/47 (all unchanged; no new vectors); host frame/gate harness 55/55
- tools/build.sh sha 9a74957c... and tools/run-kat.sh sha 64a37a87... UNCHANGED (no new parameter/KAT)

## 0. Context - why a witness-only fire (H-FMT)

The data-tx format decode (build/audit/data-tx-format-decode.md) shows the host supplies no PHY
format, bandwidth, MCS, GI, STBC or aggregation field in the data-TX path: the 8-byte ring entry
carries only {len, path-class, hdr-flag, TID, vap-type} and the 802.11 MPDU is host-built.  Format
and rate are assembled firmware-side by the class-1 builder CA 0xEC8A8 -> sub-builder 0xEF2A8 ->
filler 0xEE4D4 from firmware per-user/per-band state.

For our fixture the request is built by the pass-2 fallback for TID0 only and the per-TID
rate-install byte is unpopulated (user+0xF1 = 0x00, measured), so the filler never enters the
branch that installs the 16-bit rate/format descriptor req+0xB4 (FUN_000ED394); that branch needs
DAT_000EE84C[FUN_000E5820(uid, u8[user+0xEC+0x20*TID])] != 0 AND user+0xF1 == 2 (the req+0x95
bit6 gate at CA 0xEE694/0xEE724).  req+0xA0 (rate word) is 0 unless that CPU0-RAM class resolves
to format class 1 [U].  uE0/uE4/uE8 are A-MPDU BYTE CAPS used only by the airtime calc
FUN_000ED5C0 - they select no format.

A52b on air: zero FromDS data frames to the client and zero EAPOL-to-client; the 9 FromDS frames
are foreign BSSs.  The next fire must decide (a) never radiated vs (b) radiated-but-undecodable vs
H-40/20 vs (c) decodable-but-dropped.  The witness rows below give the box-side half of that
decision; the monitor/C0 control (owner-side) gives the on-air half.

## 1. Mapping

| A53 decode item | verdict | this patch |
| --- | --- | --- |
| host has no format field; request built firmware-side by 0xEC8A8->0xEF2A8->0xEE4D4 | [V] | no host functional change; expose the inputs |
| per-TID rate-install byte user+0xF1 != 2 -> req+0xB4 not installed (H-FMT leading) | [V field/I consequence] | W3 exposes user+0xF1 rows |
| req+0xA0 class-table value | [U] | W3 exposes the per-user/per-band rows; no writes |
| uE0/uE4/uE8 are A-MPDU caps, not format | [V] | existing uE0/E4/E8 rows unchanged |
| last MPDU never hexdumped | [U] | W1 64-byte snapshot |
| tx_ba/completion payload not read back | [U] | W2 bounded tx_ba ring + completion payload |
| log-store stage capture | [U] | W4 filtered ids |
| one lever: witness only | required | no wire/param/behavior change |

## 2. The four witness rows (read-only, bounded)

W1 'tx-witness last-mpdu' (data_tx_status, hi5622_data_tx.c):
  HDTX_LAST_MPDU_SNAP = 64 B host-memory snapshot taken at hdtx_send() post time
  (last_mpdu[]/last_mpdu_snap).  Row: snap=<len> B hex=<128 hex chars>.  The posted buffer,
  MSDU ring entry and wire bytes are untouched; the snapshot is a pure memcpy of the local MPDU
  buffer.  Graceful 'unavailable (data_tx disabled)' on the disabled path.
  Expected for msg1: 131 B, hex starts with the FromDS fc 0x0208, a1=client (14:ac:60:46:83:9d),
  a2=BSSID (02:00:68:69:35:01), a3=BSSID, LLC/SNAP 0x888e, EAPOL version/type/key-info.

W2 'tx-witness txba' (dp_tx_status, hi5622_dp_txrx.c):
  the host tx_ba_info ring (dp->txba, DP_TXBA_BYTES = 0x800 = 256 x 8 B) read bounded to <=16
  dwords via the existing dptx_ba_dump_locked, plus the last g0-id0 completion payload already
  in the driver: the dp_tx_complete_poll read-back (verdict/waited_ms/pending/table[3]/txba[4])
  and the last MSDU entry/table image (last_entry, last-table wptr/rptr/word).  Pure host-DRAM
  reads; no ring movement.

W3 'tx-witness cells' (h2d_status, h2d_send.c, inside the existing resolved-user section):
  * user+0xF1 + 0x20*TID bytes r0..r7 - the per-TID rate-install byte the firmware gate reads
    (CA 0xEE724 requires ==2); expected 0x00 for our line (the H-FMT witness);
  * per-band validity bytes at CA 0x1A852C+8r byte 2 (CA 0x1A852E+8r) r0..r7 - expected 0x00
    (pass 1 structurally dead);
  * the per-user rate row CA 0x167E78 + 0x40*uid (uid from user+0x18, words +0x20+4r) - expected
    u1 cnt=3 sn=3 r=[0x189,0,...];
  * vap+0x144c (CA 0x15DE54), vap+0xd6c/+0xd6d (vap0 CA 0x15CA08 + 0xD6C word at CA 0x15D774,
    bytes 0/1) - 144c expected 0x00; d6c/d6d new.
  The full per-TID +0xEC/+0xF0/+0xF8/+0xFC rows remain the existing "bandstage user cls" row
  (obj+0xEC+0x20r: words +0,+4,+0xC,+0x10); the per-user rate row is "bandstage rows u1"; the
  per-band entries are "bandstage band".  The new row adds the missing +0xF1 bytes, the validity
  summary and the VAP width bytes; it prints 'unavailable (user object not resolved)' or
  'SKIPPED (window not ready)' gracefully.

W4 'tx-witness logstore' (h2d_status, h2d_send.c):
  filtered in-window capture for ids 0x1016/0x105a/0x1077/0x1080/0x1099/0x109d/0x10a3/0x10aa
  through the existing log-store reader (chunk pool CA 0x001180EC..0x00118600, payload pool
  CA 0x010030B0, stride 0x25C, record magic 0x017E, id at +0x0E, arg at +0x14); up to 8 records,
  bounded; prints hits=none, 0xID:0xARG pairs, or SKIPPED.  This says which filler stage failed.

## 3. Read-only / behavior-identity proof

- All four rows call only: hi5622_fw_ram_read / h2d_bs_pk_read (existing read-only firmware-RAM
  readers), local DMA/table readers (dp_txrx_le32, table_entry_*), host-memory snapshots and
  scnprintf.  The disassembly of h2d_status_show, h2d_logstore_show, hi5622_data_tx_status and
  hi5622_dp_tx_status_show contains NO hi5622_fw_ram_write / hi5622_reg_write / writel /
  hdtx_frame_write call (A53-guard-disasm.txt).
- The only functional-path edit is the post-time host-memory memcpy of the first 64 MPDU bytes
  into struct hi5622_data_tx; the hdtx_send call graph is the A52 one plus that memcpy, and the
  published ring entries/wire bytes are unchanged.
- No new parameter: modinfo stays 107; tools/build.sh and tools/run-kat.sh are unchanged; the
  five KATs stay 116/87/85/65/47 and the host harness 55/55.
- Every functional/wire file is byte-identical to the A52 pins: hi5622_ap_mlme.c
  ec304947..., hi5622_ap_mlme_logic.c e41751b3..., hi5622_stock_parity.c 8e32fcf1...,
  hi5622_scan.c f13a58db..., h2d_frames.c bba8472b..., hi5622_frame_post.c 7734d978...,
  hi5622_data_tx_logic.c 06e88581... (A49/A51/A51b/A51c/A52 paths untouched).
- Symbol delta vs the A52 module: one added static function symbol h2d_logstore_show (it was
  inlined before) plus string constants; .text +2,228 B, .rodata.str1.4 +652 B; no new exported
  API, no new parameter.
- Page budget: A52b h2d_status attribute ~3,293 B (3,371 B file - 78-byte banner); the A53
  additions are <= ~370 B (vap d6c/d6d ~24, cells row ~190, logstore row ~150) -> ~3,663 B <
  4,096; data_tx_status and dp_tx_status have their own PAGE_SIZE buffers.

## 4. Expected values for round306-a53-datatx

- user+0xF1 = 0x00 (the H-FMT witness: per-TID rate-install state unpopulated).
- user+0xEC..+0xFC rows: r0={0x00010000,0,0,0} (existing cls witness); the new f1 bytes all 0x00.
- per-user rate row u1: cnt=0x0003 sn=0x0003 r=[0x00000189,0,...] (3 x 131 B msg1 posts).
- per-band validity/rate entries: all-zero (pass 1 dead; only the TID0 pass-2 fallback admitted).
- vap144c = 0x00; vap d6c/d6d = current values (new; compare with the measured A52b vap d6f=0x12).
- last-mpdu: 131 B FromDS fc=0x0208 to the client with the EAPOL-Key msg1 payload.
- txba: the host tx_ba_info ring dwords as published; the completion read-back verdict/table and
  last MSDU entry as in the A52b fire.
- logstore: which of the eight filler-stage ids appear in the in-window capture.

## 5. Fire plan (round306-a53-datatx; owner-side, witness-only)

Line: the frozen round305-a52b line unchanged (A49 lineage + stock_bw20_zero=1 +
AP_MLME_USER_RATE_IE=2) + this witness-only module (params 107).  ch6 HT20 fixture, same MT7922
client.  One attended cold boot, one module load, no rmmod, recovery door armed, bench link PASS,
fail-closed UART read-only capture; W = build/linux-kbuild/waves/round306-a53-datatx.
Gates: A28 valid after the validator fix; client associated at poll1; A28 early entry_ts!=0;
cfg_posts=12, refused=0; the deploy sha MUST be this witness module (the sha changes; params stay
107 - do not reuse 2c24c779); UART non-empty same-pid; no SKIPPED witness; monitor proven (>=1
own 2437 MHz HT20 beacon in the pcap, radiotap present); mon0 explicitly pinned (iw dev mon0 set
channel 6 2437 HT20; iw dev mon0 set monitor flags fcsfail control otherbss) and >=120 s archive.
PASS-STEP = client EAPOL-Key RX >= 1 AND msg1 completion >= 1; PASS-FULL =
CTRL-EVENT-CONNECTED.
Deciders (per the data-TX decode report):
- D1 any gate/witness missing -> INVALID (refire once only after an instrument fix).
- D2 C0 data-class control on air + msg1 on air decodable + client silent -> (c)/client-side;
  hand to the client lane.
- D3 C0 on air + msg1 absent/bad-FCS -> read W3: user+0xF1 rows all 0 / no req-rate install ->
  H-FMT (no host fix; SMAC decode); msg1 present with a 40 MHz/HT40 radiotap signature ->
  H-40/20 -> F1 fire next (ap_mlme_user_rate_ie value 6, body[7]=0).
- D4 C0 not on air despite a box completion + proven monitor + W3 rate rows 0 -> the data class
  does not radiate (a)-class; no msg1-specific claim, no fix fire.
- D5 msg1 on air + client EAPOL RX -> PASS-STEP.
- INVALID: monitor not explicitly pinned / fcsfail not set; pcap without an own 2437 MHz HT20
  beacon; C0 not attempted; client not associated; any gate or SKIPPED witness; params/deploy
  mismatch; crash/reset; UART missing.

## 6. Build / KAT / patch verification

- Params stay 107; EXPECT_PARAMS 107 and EXPECT_CC 63 unchanged (tools/build.sh
  9a74957c... unchanged; tools/run-kat.sh 64a37a87... unchanged).
- Two clean builds: CC=63 warnings=0 errors=0 params=107, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85, 65/65, 47/47 all unchanged; host frame/gate harness 55/55.
- Patch 0028: 10,583 B, 286 lines, 10 hunks, 3 files, +201/-2; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff reproduces
  the installed patch; git apply --check OK.
- Scope: exactly h2d_send.c, hi5622_data_tx.c and hi5622_dp_txrx.c (status/print code + the one
  host-memory snapshot) changed; every other tree file is byte-identical to the A52 pins; the F1b
  image, tracked firmware and fire scripts are untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current A52 tree)
    mkdir -p /tmp/a53/snapshot
    cp -p <tree>/{h2d_send.c,hi5622_data_tx.c,hi5622_dp_txrx.c} /tmp/a53/snapshot/
    sha256sum /tmp/a53/snapshot/*   # see evidence/A53-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=107 (UNCHANGED)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a53/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a53/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 030ec1b9... / 7ab7f6a4... both times, 107 params

    # 3. KATs (unchanged) + host harness
    OUT=/tmp/a53 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85/65/47
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a53/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a53/host_frames_test   # 55/55

    # 4. regenerate patch 0028 from the pre-edit copies + the edited tree
    cd /tmp/a53
    : > 0028-a53-tx-witness.patch
    for f in h2d_send.c hi5622_data_tx.c hi5622_dp_txrx.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0028-a53-tx-witness.patch || true
    done
    sha256sum 0028-a53-tx-witness.patch   # 57dd9537...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A53-patch-verify.txt)

    # 6. read-only/symbol/page-budget check
    #    (see evidence/A53-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the host supplies no format/bw/MCS field; the firmware class-1 chain builds the rate/format | [V] | data-tx-format-decode.md section 1-2 |
| per-TID user+0xF1 != 2 blocks the req+0xB4 rate descriptor for our fixture | [V field]/[I consequence] | section 2 gate decode + A52b measured cells |
| uE0/uE4/uE8 are A-MPDU caps only | [V] | section 2 (airtime calc FUN_000ED5C0) |
| the four witness rows are read-only and add no parameter/wire change | [V] | source diff + disassembly call graphs + unchanged tools/KATs + identical builds |
| the last-MPDU snapshot is the host-built MPDU (not the radiated PHY) | [V] | implementation; decoded in the report |
| the tx_ba ring read shows host-published state only | [V] | implementation (host DRAM) |
| the log-store ids identify the failed filler stage | [I] | the fire's W4 output decides |
| the next fire separates (a)/(b)/(c)/H-40-20 | [U] | exactly what round306-a53-datatx measures |

## 9. Risks

1. W3/W4 need the user object and window ready; otherwise they print unavailable/SKIPPED (a
   SKIPPED decider makes the fire INVALID).  The A52b run had both, so they should print.
2. The log-store is a snapshot: the in-window capture timing still matters.
3. The tx_ba ring is host DRAM - it shows what the host published, not the firmware's internal BA
   state.
4. The last-MPDU hex proves the host MPDU bytes, not the radiated PHY format.
5. No on-air claim in this deliverable; the rows only feed D2-D5.

## 10. Evidence map

* evidence/A53-build-gates.txt, A53-build1-gates.out, A53-build2-gates.out - the two clean builds
  (params=107)
* evidence/A53-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A53-build1.log, A53-build2.log - raw build logs
* evidence/A53-kat.txt - full run-kat.sh output (116/87/85/65/47 unchanged)
* evidence/A53-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A53-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, behavior-identity scope
* evidence/A53-guard-disasm.txt - the read-only call graphs, the one host-memory memcpy, the
  symbol/size delta, the PAGE_SIZE budget
* evidence/A53-readout.txt - the H-FMT context, the four rows with addresses/offsets/provenance,
  expected values, the round306 plan and D1-D5
* evidence/A53-pins.txt - all pins, risks
* local (gitignored): build/linux-kbuild/a53/
* The data-tx format decode is the input this implements; A28/A30/A32/A34/A37/A39/A41/A43/A45/
  A47/A49/A51/A51b/A51c/A52 behavior was not edited.
