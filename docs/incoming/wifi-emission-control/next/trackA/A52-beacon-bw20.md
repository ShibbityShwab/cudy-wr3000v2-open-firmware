# A52 - the AP beacon bandwidth fix: a real-20 MHz zero-code lever (stock_bw20_zero, params 106 -> 107)

STATUS: host-only Phase-A52 deliverable of lane wifi-emission-control, TrackA.  This is the new
primary lever: the beacon HT bandwidth decode (build/audit/beacon-ht-bandwidth-decode.md) proved
that the firmware-built beacon advertises HT40- because the AP-start frames feed the firmware the
captured 40 MHz-session width codes, while hostapd and the host-built assoc response are HT20.
A52 adds a default-off module parameter stock_bw20_zero (default 0 = accepted line byte-identical)
that makes the stock-parity plan use the real-20 MHz zero codes for the four AP-start wire bytes
(0x0124/0x015D/0x0069/0x0065), so the firmware beacon can advertise HT20.  Only those four bytes
change at value 1; the carriers, keys, lengths, tails and all other frames are untouched; no new
register or firmware write.  No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/
STATUS/ledger untouched; no fire-script edit.

Pins (full detail in evidence/A52-pins.txt):
- module 2,010,796 B sha256 b26a0e1deb241d265ec0056bffe53a38212c37fb3aaa4bbe2817e474e1176b67 (107 params)
- strip-debug deploy 604,948 B sha256 2c24c779bfa7ce9cceeaa7742a09f5fd0664ff00a623c0710cae47a348a00e4b
- patch 0027 sha256 1b489dfcf57caab711e665438f2e545f2452785ef0dc9c4ea9463e65008af0db, 6,245 B, 122 lines, 8 hunks, 3 files (+49/-6)
- build.sh sha256 9a74957c5a6db10a36e0fea6d00d58ed136355e0a006a6d40a601904b1f666ca (EXPECT_PARAMS 107)
- KATs 116/116, 87/87, 85/85, 65/65 + the new A52 KAT 47/47; host frame/gate harness 55/55

## 0. Root cause [V decode]

The assoc response is host-built from hostapd IEs (HT20: EID45 H=0x002C, EID61 op info 0x00), but
the beacon is firmware-built.  The firmware 0x0127 worker CA 0x84DA4 only patches the SGI bits and
the wireless-mode enum - it carries no bandwidth byte and no HT-op IE, so hostapd's HT20 can never
reach the firmware beacon.  The observed beacon is exactly the firmware default: EID45 H=0x19AF =
0x19EF with the SGI bits replaced (0x19EF & ~0x60 | 0x20 = 0x19AF; bit1 = 40 MHz is the default)
and EID61 op info 0x0F.

The width the firmware sees comes from the AP-start frames:
  0x0069 body[2] -> ctx+0x12 (worker CA 0x839B4)
  0x0124 body[1] -> ctx+0x12 (worker CA 0x841B8)
  0x015D body[0] -> ctx+0x52C (worker CA 0xB2410)
  0x0065 body[3] -> ctx+0x12 (worker CA 0x46394, the LAST writer)
Our stock-parity rung fed them the stock capture values 2/2/1/1, but the stock session was 2.4 GHz
HE40 / 5 GHz HE160 (stock UART: hostapd_setup channel=6 htmode=HE40; channel=36 htmode=HE160).  The
channel-enum samples fit "20 MHz subchannels - 1" (40->1, 160->7), so 1 is the 40 MHz code and the
parity lane's "=20 MHz" label is unsupported [I, 2 points].  The firmware is therefore told 40 MHz
while hostapd/assoc are 20; the client follows the beacon to 2427/40-below ("changed bandwidth in
beacon ... width 2 (2427.000/0 MHz)") and stops decoding our 20 MHz PPDUs.

## 1. Mapping

| A52 decode item | verdict | this patch |
| --- | --- | --- |
| firmware beacon builder has no width source; only SGI/mode patch | [V] | host AP-start width fixed instead |
| the observed beacon H=0x19AF is the firmware default 0x19EF + SGI patch | [V] | expected H=0x19AD at value 1 [I] |
| stock capture width 2/2/1/1 is the 40 MHz HE session | [I, 2 points] | zero codes at value 1; default keeps the captured pair |
| the four AP-start writers (0x0069/0x0124/0x015D/0x0065) | [V] decode | exactly those body bytes change |
| one lever, no user-rate mixing | required | A52 module keeps values 0-5; the fire line keeps AP_MLME_USER_RATE_IE=2 |

## 2. The lever (default-off, host messages only)

New module parameter stock_bw20_zero (unsigned int, 0644, default 0) in hi5622_scan.c:
  0 = accepted line byte-identical: the plan's 20 MHz branch keeps the captured pair
      (mode_bw=2, chan_bw=1) and the 80 MHz branch 7/7; builders and every wire byte unchanged;
  1 = the plan's NL80211_CHAN_WIDTH_20 branch uses the zero codes (mode_bw=0, chan_bw=0 = the HAL
      channel-assemble 20M index / the 0x015D clear path); all other widths unchanged;
      unobserved widths still return -EOPNOTSUPP; values > 1 are refused (-EINVAL).
The two stock-parity builders (hi5622_stock_parity_40m_build / _bandcfg_build) accept 0 as a
validated code (accepted set {0,1,7}); only the plan can produce it and other callers keep the
stock constants.  The parameter is read once and passed to the single
hi5622_stock_parity_plan() call inside the stock-parity start_ap path; the plan is pure (no
external calls) and no new register/firmware write exists.

## 3. Exact wire deltas (20 MHz fixture; all else byte-identical)

| frame | accepted line | A52 value 1 |
| --- | --- | --- |
| 0x0124 (early + late re-post) | body {00,01,06,00} | {00,00,06,00} |
| 0x015D (40 M-intolerance sync) | body {01,00,00,00} | {00,00,00,00} |
| 0x0069 (set mode, HE=10) | body {0A,00,02,00} | {0A,00,00,00} |
| 0x0065 (VAP start, state 5) | body {00,05,00,02,..} | {00,05,00,00,..} |
The KAT asserts each delta on the built wire frame (lengths, keys, tags and the 0xFF tails are
unchanged).

Expected beacon (AP-side, [I]):
- EID45 before [V]: 2d 1a af 19 03 ff ff ... (H=0x19AF); after [I]: 2d 1a ad 19 03 ff ff ...
  (H=0x19AD = 0x19EF with bit1 cleared and the SGI patch applied);
- EID61 before [V]: 3d 16 06 0f 00 ...; after [I]: 3d 16 06 00 00 ...;
- assoc response unchanged [V]: 2c 00 03 ff ... (H=0x002C) and 06 00 ...
Gate on "EID45 bit1 == 0 AND EID61 op info == 0x00", NOT on the literal 0x002C (that is the host
IE; the firmware beacon template cannot produce it).

## 4. Default-off proof

- stock_bw20_zero=0: the plan stores the same 0x0102/0x0707 words (mode_bw/chan_bw 2/1 and 7/7),
  the builders and every wire byte are unchanged, and the parameter's plan branch is not taken.
  The default path is byte-identical to the frozen A49 accepted line - asserted both by the KAT
  frame vectors and by the plan identity checks.
- The zero-code path is a no-store path over the zeroed plan struct (built-module disasm shows only
  the FSM-state store on that branch), and the parameter is read once at the single plan call site.
- The plan has zero external calls (pure); the builders only gained 0 in their validator; no new
  register/firmware write.  All other parameters keep their default-0 behavior; A49/A51/A51b/A51c
  value paths are untouched.

## 5. New KAT vectors (47 checks; run-kat.sh 5th block)

- plan identity: value 0 -> mode_bw=2/chan_bw=1 (width 20), 7/7 (width 80), FSM states early=3 /
  late=1; value 1 -> 0/0 on width 20, 7/7 on width 80; stock_parity=0 -> disabled all-zero plan for
  every width (the accepted-line identity).
- fail-closed: unobserved widths (0,2,4,5,6,7) -> -EOPNOTSUPP; stock_bw20_zero=2 -> -EINVAL;
  NULL out -> -EINVAL.
- the four wire deltas on the built frames (0x0124/0x015D/0x0069/0x0065) with the carriers
  unchanged; the 0 code accepted by both builders, 80 MHz stays 7/7, unobserved codes 2/3 refused.
- the tracked stock-parity KAT was updated only for the plan's new argument (bw20_zero=0 keeps its
  116 checks and the accepted-line identity).

## 6. Fire plan (round303-a52-beacon; owner-side)

Line: the A49 fire line (round298/300/301/302 lineage) + the A52 module (params 107) +
stock_bw20_zero=1; keep AP_MLME_USER_RATE_IE=2 explicitly (the accepted-line value - do NOT mix the
A51c user-rate value 5 into this beacon fire; one lever).
W = build/linux-kbuild/waves/round303-a52-beacon.  One attended cold boot, one module load, no
rmmod; recovery door armed; bench link PASS; read-only UART capture; A28 valid.
RUNG: the GATES row must show effective stock_bw20_zero=1 and params=107; otherwise INVALID.
ON-AIR GATES (all must hold):
1. own-BSSID beacon: EID45 H bit1 == 0 AND EID61 op info == 0x00 (primary ch 6); record the literal
   H word for the ledger.
2. a28/client-kernel.log: NO "changed bandwidth in beacon" line (the assoc-response width-1 line
   may remain); the assoc response stays H=0x002C / op info 0x00.
3. PASS-STEP = client EAPOL-Key RX >= 1 AND msg1 TX completion >= 1; PASS-FULL =
   CTRL-EVENT-CONNECTED (+ARP).
4. A50 monitor with the caveats fixed: monitor flags fcsfail control otherbss; pin 2437 MHz /
   20 MHz (do not inherit the post-beacon 40-below context); capture >= 10 s; parse ap_beacons (not
   the colliding total); record fromds/to_client/eapol_to_client/msg1_131.
DECIDERS (per the decode report):
- beacon HT20 + client EAPOL RX >= 1 -> the format/bandwidth wall was real; continue to PASS-FULL.
- beacon HT20 + client silent (no bandwidth-change line) -> the beacon width was not the wall;
  stop beacon fires; next is the TX rate/format context (fcsfail/PLCP counters, second sniffer,
  box-side SMAC TX status).
- beacon still HT40- -> the beacon builder does not consume ctx+0x12/ctx+0x52C; next no-fire decode
  is the beacon-build function/table; fallback lever = default-off mode change (0x0127 +0x8E
  legacy/HT-only), not this fire.
- beacon HT20 + A50 sees the 131 B FromDS msg1 but the client does not -> radiated but undecodable
  (client RX width/format), not a beacon problem.
- INVALID: effective stock_bw20_zero != 1; params != 107; ap_cfg not posted; no own-BSSID beacons
  (<20); UART missing; A28/A33/A38/A43/A45/A49 gate failure; non-stock width refused.

## 7. Build / KAT / patch verification

- params 107; build gate CHANGED: EXPECT_PARAMS 107 (tools/build.sh sha 9a74957c...).
- Two clean builds: CC=63 warnings=0 errors=0 params=107, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116 (stock parity, updated only for the plan argument), 87/87, 85/85, 65/65 (A51/A51b/
  A51c), plus the new A52 KAT 47/47; host frame/gate harness 55/55.
- Patch 0027: 6,245 B, 122 lines, 8 hunks, 3 files, +49/-6; forward apply on fresh pre-edit bases
  reproduces the edited tree; reverse reproduces the bases; regenerating the diff reproduces the
  installed patch; git apply --check OK.
- Scope: exactly hi5622_stock_parity.h/.c (zero-code constants, plan branch, builder validators)
  and hi5622_scan.c (param + single call site) changed; every other tree file is byte-identical to
  the A51c pins (including the A51c value-5 code and all h2d/AP-MLME code); the F1b image, tracked
  firmware and fire scripts are untouched.

## 8. Regeneration commands

    # 0. pre-edit copies + base shas (current A51c tree)
    mkdir -p /tmp/a52/snapshot
    cp -p <tree>/{hi5622_stock_parity.h,hi5622_stock_parity.c,hi5622_scan.c} /tmp/a52/snapshot/
    sha256sum /tmp/a52/snapshot/*   # see evidence/A52-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=107

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a52/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a52/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect b26a0e1d... / 2c24c779... both times, 107 params

    # 3. KATs (the 5th block is the new A52 KAT)
    OUT=/tmp/a52 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85/65 + 47

    # 4. host frame/gate harness (device-free; unchanged harness)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a52/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a52/host_frames_test   # 55/55

    # 5. regenerate patch 0027 from the pre-edit copies + the edited tree
    cd /tmp/a52
    : > 0027-a52-beacon-bw20.patch
    for f in hi5622_stock_parity.h hi5622_stock_parity.c hi5622_scan.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0027-a52-beacon-bw20.patch || true
    done
    sha256sum 0027-a52-beacon-bw20.patch   # 1b489dfc...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A52-patch-verify.txt)

    # 7. default-off / zero-code branch binary check
    #    (see evidence/A52-guard-disasm.txt)

## 9. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the firmware beacon has no host width source; only SGI/mode are patched | [V] | beacon-ht-bandwidth-decode.md section 2 (CA 0x84DA4 decode + on-air H=0x19AF) |
| the observed H=0x19AF = firmware default 0x19EF with the SGI patch | [V] | report section 1 arithmetic + round300/301/302 pcaps |
| the stock capture's 2/2/1/1 is the 40 MHz HE session | [I] | 2 samples fitting "subchannels - 1"; the fire's on-air gate decides |
| the four AP-start body bytes carry the width to the firmware | [V] decode | report section 3 (workers CA 0x839B4/0x841B8/0xB2410/0x46394) |
| value 0 is the accepted line byte-identical; value 1 changes only the four bytes | [V] | KAT frame vectors + plan identity + builders' validators + built module |
| expected beacon H=0x19AD / EID61 info 0x00 at value 1 | [I] | report section 5; the on-air gate checks bit1 and info, not the literal |
| value 1 makes the client decode / connect | [U] | exactly what round303-a52-beacon measures |
| no on-air capture in this deliverable | [U] limit | PASS-STEP relies on the client EAPOL-Key RX |

## 10. Risks

1. The expected beacon H=0x19AD is [I]: the decode proves the default 0x19EF and the SGI/mode patch;
   the AP-side gate is bit1==0 + EID61 info 0x00, not the literal word.
2. The width interpretation rests on 2 channel-enum samples [I]; a wrong zero code is caught by the
   same on-air gate (beacon stays HT40- => next no-fire decode).
3. Keep one lever per fire: do not mix the A51c user-rate value 5 into the beacon fire (keep
   AP_MLME_USER_RATE_IE=2 explicitly); the A52 module still carries values 0-5.
4. A zero A50 count on the single MT7922 phy is not proof of no radiation (the monitor inherits the
   client's channel context); use the fcsfail/PLCP counters and a second sniffer if available.
5. stock_bw20_zero only acts when stock_parity=1; it is inert on other rungs.

## 11. Evidence map

* evidence/A52-build-gates.txt, A52-build1-gates.out, A52-build2-gates.out - the two clean builds
  (params=107)
* evidence/A52-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A52-build1.log, A52-build2.log - raw build logs
* evidence/A52-kat.txt - full run-kat.sh output (116/87/85/65 + 47/47)
* evidence/A52-kat-bw20-zero.log - the new A52 KAT output and coverage
* evidence/A52-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A52-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, tooling pins, default-off scope
* evidence/A52-guard-disasm.txt - the plan's zero-code/default branches and -EINVAL/-EOPNOTSUPP
  paths, the builders' {0,1,7} validator, purity (no device access), single call site
* evidence/A52-readout.txt - the root cause, the lever, the exact wire deltas, expected beacon
  bytes, default-off proof, fire plan round303-a52-beacon and deciders
* evidence/A52-pins.txt - all pins, risks
* local (gitignored): build/linux-kbuild/a52/
* The beacon-HTBW decode is the input this implements; A28/A30/A32/A34/A37/A39/A41/A43/A45/A47/
  A49/A51/A51b/A51c behavior was not edited.
