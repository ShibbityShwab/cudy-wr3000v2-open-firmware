# A115 - OWNER-APPROVED default-off wedge-recovery experiment: ONE cfg 0x0516 flush + ONE re-probe (host)

STATUS: host-only driver change; OWNER APPROVAL recorded for this exact experiment (default OFF, attended
fire, one-shot per load, no firmware change).  Params 110 -> 111 (only the new wedge_recover).  Read:
build/audit/a115-band-teardown-decode.md sha 33d47ebd (52 lines) + extracts 01-03, and
build/audit/a112-dp-fetch-stall-decode.md sha 6fb9181e.  Base tree: A114-fix module 0d140407 2,216,076 B /
110 params, patch 0085 ebe153f9.  Change: patch 0086 over hi5622_data_tx.c/.h + h2d_frames.c/.h, plus the
build gate EXPECT_PARAMS 110->111 in the parity tooling (see sec. 6).

## 1. Owner-approved experiment (what was decoded)

- [V] The band-teardown/dfd flush IS host-triggerable: HCC group0/id2, internal type u16 0x0101, cfg body
  u16 0x0516 -> range table CA 0x106D64 -> handler CA 0x4DAC8 -> CA 0x4B5A0 -> FUN_00092d28, which frees
  the per-AC class nodes and zeroes the 2-deep dfd.  The save/flush branch (body[0xa]=1) also frees the
  per-user TX contexts (bandobj+0x150..0x190) and parks the band (band+0x146C=1); body[2]=0 selects the
  apply branch (body[2]!=0 is a GET, never flushed); the restore branch (body[0xa]!=1) reloads the PHY
  snapshot table 0x1470A8+124*band, which is zero unless this boot saved it, and must NEVER be the first
  post.  One frame is sufficient (stateless range dispatch), body min 32 B, envelope is the A48 family
  our driver already emits (12-B HCC hdr, 12-B prefix with type 0x0101/body_len, 4-B 0xFF pad).
- [I] The decode also notes a mid-run flush cannot be *proven* to un-wedge the MAC: the wedge boots
  already ran a dfd flush at AP start (key-0x0069 set_mode) and still wedged, and the flush does not reset
  the class-ring ctrl or the MAC consumer/status.  This is therefore an owner-approved OBSERVATION
  experiment (default off, one shot), not a promised cure; the firmware witness is the A112-4 proposal.

## 2. Implementation (patch 0086)

1. New module parameter wedge_recover (int, default 0, hi5622_data_tx.c:261): 0 = off and the behavior is
   byte-identical to A114-fix (only the extra read-only row fields are added); 1 = the experiment is
   armed.  Params become 111; the parity build gate EXPECT_PARAMS was updated 110->111 in
   stockparity/tools/build.sh (documented here because it is tooling, not a driver file).
2. WEDGE classification in hdtx_dp_probe_workfn (A112 fail paths): dfd already at the firmware 2-node cap
   before the probe (db >= HDTX_DP_PROBE_CAP) or a post whose rptr advanced while dfd stayed sticky / the
   status register stayed frozen ((u16)(ra-rb)>=1 and not PASS).  Other failures (snapshot/read failures,
   refused posts) are NOT treated as WEDGE.
3. One-shot recovery: when WEDGE && wedge_recover==1 && !wedge_recover_done (once per module load):
   - take the read-only restart snapshot BEFORE (band+0x146C, perlink+0x1A00, mctx bytes 0x0E/0x0F/0x11/
     0x12 via their aligned words, band+0xDB8, perlink+0x6C6);
   - build + validate + post exactly ONE cfg 0x0516 frame: new h2d_build_cfg_0516() (body 32 B:
     [0..1]=0x0516 LE, [2]=0, [0xa]=1, rest 0, 4-B 0xFF pad) and the extended h2d_check_alg_cfg()
     accept branch (g0/id2, type 0x0101, body_len 32, u16 body[0..1]==0x0516, body[2]==0, body[0xa]==1;
     the GET and restore branches, and every other id/length, remain refused before the wire).  The frame
     is posted with hi5622_frame_post("data_tx_wedge_recover 0x0516") - the h2d_frame + wire buffers are
     kmalloc'ed in the work context to stay under the kernel stack-frame warning limit.
   - record the restart snapshot AFTER, set dp_probe_reprobe=1 (state stays PENDING), store recov_started
     and schedule the SAME delayed work after HDTX_DP_PROBE_REPROBE_MS = 200 ms (no blocking beyond the
     existing waits).
4. ONE re-probe: hdtx_dp_probe_workfn detects dp_probe_reprobe, clears it, runs the normal probe flow
   once.  PASS -> state=PASSED, wedge_recovered=1, recov_ok++, reprobe_ms measured, cap removed (state
   PASSED already), data allowed.  FAIL -> state=FAILED permanently, recov_fail++, reprobe_ms measured;
   wedge_recover_done and the state machine make any further recovery impossible (no loop).  If the cfg
   0x0516 frame is refused, cfg0516_ret is recorded and the unchanged A112 fail path runs.
5. No firmware writes, no register writes, no other wire change: no cfg 0x0515, no 0x0516 restore branch,
   no second frame, no extra id22, no keying re-post.  When wedge_recover=0 no wire frame is ever built.

## 3. Deciders (read-only, gated/fail-safe; extended data-tx fw-probe row :3358)

6. New fields: wedge_recover(%d), recov_sent, recov_ok, recov_fail, recovered, reprobe_ms,
   cfg0516_ret(%d), and restart{b146c=before/after, pl1a00=before/after, m0e_0f=before->after,
   m11_12=before->after, bdb8=before/after, pl6c6=before/after}.  The existing D5 fields (rptr/dfd/prod/
   status before->after) remain: after a recovery they describe the RE-PROBE run.  All reads are
   host-readable, gated by windows_programmed/bar0 and fail-safe; the row stays within the 4096-B
   data_tx_status buffer.

## 4. Expected fire reads

| boot | fw-probe row |
| --- | --- |
| healthy (state=2, no wedge) | wedge_recover=1 recov_sent=0 recovered=0 - recovery never used, data path proceeds |
| WEDGE + wedge_recover=1, recovery frame accepted | after the 4/4 kick: state=3 first; then cfg0516_ret=0 recov_sent=1, restart b146c 0->1 (save branch parked the band; per-user TX contexts freed), re-probe after ~200 ms: PASS -> state=2 recovered=1 recov_ok=1 reprobe_ms>=200 and data proceeds (the peer may have been torn down by the save branch - re-association is expected); still WEDGE -> state=3 recov_fail=1, clean dud, no loop |
| WEDGE + wedge_recover=0, or frame refused | unchanged A112/A114 behavior: state=3 fail/nofetch, dp_probe_drop>0, pool intact (frame refused also sets cfg0516_ret!=0) |
| WEDGE again after recovery | state=3 recov_fail=1, permanently FAILED; no second attempt per load |

## 5. Risk (owner-approved, default off)

- The cfg 0x0516 save branch is a private/debug cfg surface never exercised by the vendor capture; body
  semantics beyond [2]/[0xa] are [U].  A real band/PHY park can deauth the associated client and stop
  beacons; hostapd STA/PTK state may go stale while the driver stays up.  Only ONE frame is ever posted,
  the restore branch is unreachable by builder+validator, and there is no loop; the fire is attended and
  the wave sets wedge_recover=1 explicitly.
- No firmware write: the command only executes existing firmware code.  No DHCP/box/firewall change.

## 6. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=111, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 034fa01fb9793e55c3a4bbd46804e2b85236bedee9ebecfe3884bc23aeea2b9c size 2225532
  deploy 6cddb600b6a22fce15a2cf9e25418d3737e942c25736b81ee6b2ecc6eb4281cd size 683088
  (strip-debug form keeps .symtab/.strtab; no .debug_*).  Params 111 = the A114-fix 110 + wedge_recover.
- Built-module checks: the new wedge_recover param, the 0x0516 builder/validator code and the fw-probe row
  fields are in the .ko; no other param changed.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 39/39 incl. the
  new A115 guard (default-off param, 0x0516 id/body-len 32, body[2]=0 and body[0xa]=1, builder call, the
  one-shot wedge_recover_done/reprobe flag flow, restart row fields and zero 0x0515/no-restore strings);
  A60 13/13; all earlier A106a/A106b/A106c/A107/A108/A109/A110/A111/A112/A112-fix/A113-1/A114/A114-fix
  guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0086 check: new file (base = A114-fix tree state), forward/reverse both reproduced
  byte-identically through git apply --check/apply/-R:
  patches/0086-a115-wedge-recovery.patch sha
  d2f0e1986d703a1bb8263aacd4489870f710dc380843d7e4bdf72853a910d4b6, 17,608 B, 396 lines,
  14 hunks, 4 files (hi5622_data_tx.c, hi5622_data_tx.h, h2d_frames.c, h2d_frames.h), diffstat +262/-20.

## 7. Scope / untouched

Only the 4 driver files above (patch 0086) plus the parity build gate EXPECT_PARAMS (stockparity/tools/
build.sh 110->111: tooling, not shipped in the patch).  Params 111 (only wedge_recover added); with
wedge_recover=0 every A106a..A114-fix semantic and every wire post is unchanged.  No firmware/device
writes, no build/linux-kbuild/waves/ change, no firewall/box change, no commit.

## 8. Pins

module 034fa01fb9793e55c3a4bbd46804e2b85236bedee9ebecfe3884bc23aeea2b9c size 2225532 params 111
deploy 6cddb600b6a22fce15a2cf9e25418d3737e942c25736b81ee6b2ecc6eb4281cd size 683088
base hi5622_data_tx.c 187ef2b40053c4f0e06164e525cd8b128b6cd07029eddf0cf6d0fd0883092993
base hi5622_data_tx.h fff9cd5753fe1f45dc5b3b5f14747314ed698852e77dbb5df5be896c4e08b762
base h2d_frames.c 51174302685e70b7c4db6cc30967bbeca3a32d45beff57cf85813124a3a103e3
base h2d_frames.h 14f7deaa5c2180b96504d54c5b05b136d145242b30d83fccbcfc5d6bc2dbb2a4
new  hi5622_data_tx.c e66cbacd46ba65ca2af21e7f69b28c81e13d2d1798eec6f1ad10dad45fa6fc80
new  hi5622_data_tx.h fdd8bf3497524cbeea3fab8ec5418e82699f4b54b956efab7d23cb6c2e68b443
new  h2d_frames.c c50800b34f452b5ad73054f7fb5cc9dfc00b11908b8e33dbff7bda3dd730fb0e
new  h2d_frames.h 306b9aebd4d07dae7bec33da27d480ebac22dc5bfa7aba6749d1108388089158
patch 0086 d2f0e1986d703a1bb8263aacd4489870f710dc380843d7e4bdf72853a910d4b6 size 17608 lines 396 hunks 14 files 4
KAT_RC=0 (28/28 blocks; A68 39/39 incl. A115 guard; tools/stockparity_kat_a68.c sha 85e9258bfed956b4350b7dbede1454e0c7346b47281a8fe65e8627e98eb7cbd8)
harness 55/55 PASS
