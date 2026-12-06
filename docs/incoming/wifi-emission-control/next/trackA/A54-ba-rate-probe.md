# A54 - the BA/rate-install PROVOCATION lever + W3b witness (rate_probe, params 107 -> 108)

STATUS: host-only Phase-A54 deliverable of lane wifi-emission-control, TrackA.  The SMAC
rate-install decode (build/audit/smac-rate-install-decode.md) showed that the firmware
rate-install byte user+0xF1 = 2 has exactly one writer (FUN_00095188) reachable only by the two
g0 direct-id BA/aggregation-lifecycle messages, that our A53 line's vendor-exact BA core was dead
code (so no 0x0A/0x0B was ever sent), and that the vendor working session itself sent neither
message - so H-FMT is demoted from leading cause to one unproven variable.  A54 wires the existing
BA core behind a NEW default-off module parameter rate_probe: at 1 it posts the two vendor-shape
direct-id frames once at the end of the association handler (after user_add + user-cfg, before the
EAPOL msg1), in vendor order, fail-closed; at the default 0 nothing is built or sent and the
accepted line is byte-identical.  A read-only W3b witness row exposes the fields the setter writes
(user+0xFF/+0x106/+0xFC/+0x104/+0x103 TID0) and ctx[0x18C].  No carrier/validator change; the only
device write path is the existing hi5622_frame_post message commit.  No device contact, no fire, no
commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire-script edit.

Pins (full detail in evidence/A54-pins.txt):
- module 2,028,704 B sha256 1fd903e471afa2afe5058025f76fbbfb74b17dbff80cadea950130b52318788d (108 params)
- strip-debug deploy 611,940 B sha256 12d30efbe9f436112a3d7be5fcfd3bce162dd753a5bc401d5107558a8dcd08fb
- patch 0029 sha256 9d4d95119420e1208ad69c70f6e265d10a42a9911e3fd528366672765d44b15e, 11,925 B, 299 lines, 13 hunks, 4 files (+181/-8)
- build.sh sha256 617c31e7e65bf3f569374bef623dc43912413b61cf29e5339cf66c3927bb9ce9 (EXPECT_PARAMS 108)
- KATs 116/116, 87/87, 85/85, 65/65, 47/47 + the new A54 KAT 40/40; host frame/gate harness 55/55

## 0. Decode context (why this lever, and the decisive negative)

1. user+0xF1 = 2 has exactly one firmware writer, FUN_00095188; exactly two host messages reach
   it, both g0 DIRECT-ID BA/aggregation lifecycle messages (not config keys, not assoc):
   - direct id 0x0A: vendor builder hmac_mgmt_rx_addba_rsp (2.5.24 CA 0x45A94), handler
     CA 0x5FF64: payload[0]=3/payload[1]=1 install writes user+0x104,
     +0x106 = max(1,BAW), +0xFC = min(existing,BAW), +0x103, +0xFF = 2 and calls the setter
     -> +0xF1 = (ctx[0x18C]&0x20 ? 1 : 2) = 2 for our context;
   - direct id 0x0B: vendor hmac_mgmt_tx_ampdu_start CA 0x4627C / _end CA 0x46444, handler
     CA 0x5E2F4: cmd0 calls the setter, cmd1 clears +0x106/+0xF1.
2. The filler gate CA 0xEE4D4 sets req+0x95 bit6 iff DAT_000EE84C[class] != 0 AND user+0xF1 == 2
   (CA 0xEE710-0xEE724), and only then installs req+0xB4 via FUN_000ED394; the literal at
   CA 0x10BB5E is 00 00 00 00 00 01 02 01 02 01 03 01 02... so classes 0-4 produce no rate word
   and only 5-12 map to HT/VHT/HE - +0xF1=2 alone is not sufficient.
3. DECISIVE NEGATIVE: both stock H2D captures contain ZERO direct-id 0x0A/0x0B frames while the
   working session completed the WPA2 4-way -> the vendor working case also ran with +0xF1 = 0 at
   msg1.  The install branch is BA-only plumbing, not an assoc requirement; H-FMT is demoted from
   leading cause to an unproven variable.
4. Our A53 line ran ba_enable=1 but the vendor-exact BA core (hi5622_ba.c, Kbuild line 49) was
   dead code (no non-ba caller) -> no 0x0A/0x0B was ever sent and the A53 W3 f1 rows were all 0.

## 1. The lever (default-off; params 107 -> 108)

New module parameter rate_probe (unsigned int, 0444, default 0) in hi5622_ba.c:
  0 = no frame, no message; the association-tail call site is skipped entirely and the accepted
      line is byte-identical (the public BA builders keep their unchanged ba_enable gate);
  1 = at the end of the association handler (user_add g0 id7 and the per-user config family
      already posted, host notify fired, hostapd EAPOL msg1 not yet sent) post, once per module
      load, the two vendor-shape direct-id frames in the vendor order g0 0x0A then g0 0x0B;
  >1 invalid (EINVAL, logged, nothing sent).
The pair is fail-closed: any post error is logged and the association/EAPOL path continues; a
failed first post stops the pair.  ba_enable semantics are unchanged (0 = off, 1 = armed, >1
invalid) and the public BA builders stay gated.  No firmware RAM/register write beyond the
existing H2D message path; no carrier/validator change.

## 2. Exact frames (vendor-shape, bytes and CA provenance)

g0 direct-id 0x0A - 44 B = 12-B HCC header + 32-B payload (vendor builder
hmac_mgmt_rx_addba_rsp CA 0x45A94, install handler CA 0x5FF64):
  header: group/dst 0, alloc nibble 1 (driver), dev1/dev2/chip 0, u16 total = 44 at +4,
          u16 id = 0x0A at +6, tag 0x5a5a at +0x0A (h2d_frames.h);
  payload: [0]=03 [1]=01 subtype [2..3]=uid16 LE (our AID 1 -> 01 00) [7]=tid 0 [9]=status 0
           [0x0C..0x0D]=BAW16 LE (64 -> 40 00) [0x10..0x11]=timeout16 LE (0) [0x12]=amsdu 0
           [0x14]=dialog 0 [0x15]=policy 0; other bytes 0.
  expected payload: 03 01 01 00 00 00 00 00 00 00 00 00 40 00 00 00
                    00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
g0 direct-id 0x0B - 20 B = 12-B HCC header + 8-B payload (vendor builder
hmac_mgmt_tx_ampdu_start CA 0x4627C, handler CA 0x5E2F4):
  header id 0x0B; payload [0]=cmd 0 (start) [1]=tid 0 [2..3]=value16/seq 0 [4..5]=uid16 LE
  (01 00) [6]=flag 0.
  expected payload: 00 00 00 00 01 00 00 00
The driver callback (hi5622_ap_mlme.c) fills the transport tag/length/alloc nibble
(H2D_TAG 0x5a5a, H2D_LEN_OFF 4, H2D_ID_OFF 6, H2D_TAG_OFF 0x0A) and posts through
hi5622_frame_post - the existing validated commit path; the firmware handler table already lists
group0 id 0x0A (CA 0x5ff65) and 0x0B (CA 0x5e2f5) in h2d_catalogue.inc, so no validator change
is needed.  Values for our user: AID/firmware user 1, TID 0, BAW 64, timeout 0 (the vendor
ADDBA-response install values for the msg1 lane).

## 3. The W3b witness (read-only)

New 'tx-witness w3b' row in h2d_status (h2d_send.c), TID0:
  user+0xFF (the flag-0 store 2), +0x106 (max(1,BAW)), +0xFC (clamped), +0x104 (status/limit),
  +0x103, and ctx[0x18C] at CA 0x001198E4 (FUN_000961AE(0) = the class-0 object CA 0x00119758
  (A44 witness) + 0x18C; the setter reads bit5 for mode 1 vs 2).
The existing A53 +0xF1 rows are unchanged.  req+0x95/req+0xB4 are printed "unavailable" (the
hardware request object address is not decoded; never a guessed SKIPPED).  The row degrades to
'unavailable (user object not resolved)' / 'SKIPPED (window not ready)'.  Page budget: the A53
h2d_status text was ~3,663 B; the W3b row is ~150 B -> ~3,813 B < PAGE_SIZE (4,096).

## 4. Default-off proof

- rate_probe is a BSS-zero uint (default 0).  The association-tail call site is skipped at 0
  (built-module disassembly: movw/movt hi5622_rate_probe, ldr, cmp #0, beq skip), the probe
  function itself returns -EOPNOTSUPP when != 1, and the pair is built/posted only inside that
  gate.
- ba_enable semantics are unchanged; the public BA builders stay ba_enable-gated; the existing
  default-0 wire behavior of every A49/A51/A51b/A51c/A52/A53 path is byte-identical (all other
  tree files sha-identical to the A53 pins).
- No new parameter effect elsewhere: params 108 (build gate EXPECT_PARAMS=108); the KAT asserts
  the payloads/order/fail-closed/default-off semantics; the W3b row is read-only.

## 5. Expected fire witnesses (round307-a54-rateprobe)

- user+0xF1[TID0] = 0x02 (the provocation was consumed); user+0xFF = 0x02;
  user+0x106 = 0x0040 (BAW 64); user+0xFC <= 64 (clamped); +0x104/+0x103 set;
  ctx[0x18C] bit5 recorded (bit5=0 -> setter mode 2).
- req+0x95 bit6 / req+0xB4: unavailable in this build; D2 uses +0xF1 plus the class/rate words
  (the class table must also resolve >= 5 for req+0xB4).
- dmesg: "ap_mlme: rate_probe BA/rate-install provocation AID 1 posted (g0 0x0A ADDBA-rsp relay
  uid 1 tid 0 BAW 64, then g0 0x0B ampdu start)".
- W1 msg1 still 131 B FromDS fc=0x0208; client EAPOL-Key RX (PASS-STEP pair with msg1
  completion).

## 6. Fire plan (round307-a54-rateprobe; owner-side)

Line: the A53 line (frozen A49 lineage + stock_bw20_zero=1 + AP_MLME_USER_RATE_IE=2 + the A53
witness module) + this A54 module (params 108) + rate_probe=1.  The A51/A52/A53 package fixes are
folded in by the stager (not this driver patch): (1) the A51 pre-check accepts the legitimate
pre-association VHT word 0x04 or takes the snapshot earlier; (2) MON_VERIFIED = pin rc==0 +
readback + radiotap + freq==2437 only (fromds/bcast/eapol are separate witnesses); (3) a real
C0 broadcast-data path (IPv4 on br-lan + directed broadcast ARP, assert dtx posts>0; if the image
has no IP path, W6 SKIPPED gates only the C0 deciders D2/D4, not the run).  Carry the frozen
A52/A53 fixes: deploy-sha gate via A28_MOD_PIN; A28 duration awk validator; monitor explicit
channel+flags; W1 131 B fc=0x0802 checks; strict missing/SKIPPED -> D1.
Gates: A28 valid/windowed; client associated at poll1; params 108 + deploy sha pinned; the
provocation consumed (W3b +0xF1=2) else D4; monitor pinned+verified; UART same-pid non-empty; no
SKIPPED W1/W2/W3/W3b/W4/MON; recovery door armed, bench link PASS, one attended cold boot, one
module load, no rmmod.  PASS-STEP: client EAPOL-Key RX >= 1 AND msg1 completion >= 1; PASS-FULL:
CTRL-EVENT-CONNECTED (+ARP).
Deciders:
- D1 any gate/witness missing -> INVALID (refire once after an instrument fix).
- D2 +0xF1=2 and req (if readable) still not installed -> the gate also needs the class/table
  state; next is the class/rate-word decode (no fire); H-FMT dead.
- D3 +0xF1=2 + bit6/req+0xB4 installed + msg1 still absent/bad on air + client EAPOL 0 ->
  H-FMT refuted by the BA probe; next decode = class/rate word + SMAC request consumer; no
  further host rate lever.
- D4 +0xF1 remains 0 -> the synthetic message was not consumed (chip/uid/order/length); fix the
  bytes, no functional claim.
- D5 on-air changes but client silent -> the BA install IS a lever; hand format/width to the PPDU
  decode.
- INVALID: monitor not pinned/verified; client not associated; A28 invalid; params/deploy
  mismatch; any SKIPPED witness; UART missing; crash/reset.

## 7. Build / KAT / patch verification

- params 108; build gate CHANGED: EXPECT_PARAMS 108 (tools/build.sh sha 617c31e7...); the KAT
  tool gained the 6th block (tools/run-kat.sh sha 7fff0256...); new tracked KAT source
  next/trackA/tools/stockparity_kat_rate_probe.c (sha e36c3d3c..., 40 checks).
- Two clean builds: CC=63 warnings=0 errors=0 params=108, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85, 65/65, 47/47 unchanged plus the new A54 KAT 40/40 (the two
  payloads byte-exact, uid/BAW/timeout LE encodings, the wrapped 12-B header, rate_probe
  0/>1/1 semantics, vendor order, fail-closed pair, unchanged ba_enable gate); host frame/gate
  harness 55/55.
- Patch 0029: 11,925 B, 299 lines, 13 hunks, 4 files, +181/-8; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff
  reproduces the installed patch; git apply --check OK.
- Scope: exactly hi5622_ba.h/.c (rate_probe param, ungated payload helpers, the one-shot probe
  pair), hi5622_ap_mlme.c (association-tail hook, transport fill + frame_post callback, counters)
  and h2d_send.c (W3b row) changed; every other tree file is byte-identical to the A53 pins; the
  F1b image, tracked firmware and fire scripts are untouched.

## 8. Regeneration commands

    # 0. pre-edit copies + base shas (current A53 tree)
    mkdir -p /tmp/a54/snapshot
    cp -p <tree>/{hi5622_ba.h,hi5622_ba.c,hi5622_ap_mlme.c,h2d_send.c} /tmp/a54/snapshot/
    sha256sum /tmp/a54/snapshot/*   # see evidence/A54-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=108

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a54/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a54/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 1fd903e4... / 12d30efb... both times, 108 params

    # 3. KATs (the 6th block is the new A54 KAT)
    OUT=/tmp/a54 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85/65/47 + 40

    # 4. host frame/gate harness (device-free; unchanged harness)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a54/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a54/host_frames_test   # 55/55

    # 5. regenerate patch 0029 from the pre-edit copies + the edited tree
    cd /tmp/a54
    : > 0029-a54-ba-rate-probe.patch
    for f in hi5622_ba.h hi5622_ba.c hi5622_ap_mlme.c h2d_send.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0029-a54-ba-rate-probe.patch || true
    done
    sha256sum 0029-a54-ba-rate-probe.patch   # 9d4d9511...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A54-patch-verify.txt)

    # 7. default-off / call-site guard binary check
    #    (see evidence/A54-guard-disasm.txt)

## 9. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| user+0xF1=2 has exactly one writer FUN_00095188, reached only by g0 ids 0x0A/0x0B | [V] | smac-rate-install-decode.md sec 1-2 (caller census, handler disasm) |
| the vendor working session sent neither message (H-FMT demoted) | [V] | stock-direct-id-census.txt (two captures, 0x0A=0, 0x0B=0) |
| the BA core was dead code, so A53 sent nothing | [V] | ba-wiring-census.txt + fire.log W3 f1=0 |
| the two frames are the vendor builder shapes byte-for-byte | [V] | vendor 2.5.24 disasm CA 0x45A94/0x4627C + the A54 KAT |
| +0xF1=2 is necessary but not sufficient (class >= 5 needed) | [V] | CA 0xEE710-0xEE724 + CA 0x10BB5E literal |
| rate_probe=0 is byte-identical to the A53 default line | [V] | call-site guard disasm + source identity + KAT + identical non-probe files |
| the provocation installs +0xF1=2 and changes the on-air behavior | [U] | exactly what round307-a54-rateprobe measures; the decode's honest expectation is no on-air change |
| the vendor ADDBA-response values (BAW 64/timeout 0) are the right install values | [I] | vendor builder semantics; the fire's +0x106/+0xFF read confirms |
| req+0x95/req+0xB4 witness | [U] | request object address not decoded; printed unavailable |

## 10. Risks

1. Honest expectation: the vendor working session sent no BA messages, so the provocation most
   likely changes no on-air behavior; it is a controlled H-FMT test (D2-D5 either way), not a
   known fix.
2. +0xF1=2 alone is not sufficient (class table CA 0x10BB5E must resolve >=5); D2 covers the
   gate-still-installed case.
3. The catalogue risk labels for 0x0A/0x0B are PTR_DEREF/BYTE_READ; the frames are the vendor
   builder shapes with value fields (uid/tid/BAW/timeout/status) and the handler reads payload
   fields, not host pointers; the unchanged validator admits them because the firmware handler
   table lists both ids.
4. ctx[0x18C] bit5 is [U]; if set the setter writes mode 1 - the W3b row records it.
5. One lever per fire: rate_probe=1 only; the rest of the line stays the frozen A53 line.

## 11. Evidence map

* evidence/A54-build-gates.txt, A54-build1-gates.out, A54-build2-gates.out - the two clean builds
  (params=108)
* evidence/A54-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A54-build1.log, A54-build2.log - raw build logs
* evidence/A54-kat.txt - full run-kat.sh output (116/87/85/65/47 + 40/40)
* evidence/A54-kat-rate-probe.log - the new A54 KAT output and coverage
* evidence/A54-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A54-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, tooling pins, default-off scope
* evidence/A54-guard-disasm.txt - the parameter BSS symbols, the association-tail call-site
  guard, the probe function's gates, the frame_post-only write path, the page budget
* evidence/A54-readout.txt - the decode context, the exact frames with CA provenance, the W3b
  rows/addresses, default-off proof, expected fire witnesses and the round307 plan/deciders
* evidence/A54-pins.txt - all pins, risks
* local (gitignored): build/linux-kbuild/a54/
* The SMAC rate-install decode is the input this implements; A28/A30/A32/A34/A37/A39/A41/A43/
  A45/A47/A49/A51/A51b/A51c/A52/A53 behavior was not edited.
