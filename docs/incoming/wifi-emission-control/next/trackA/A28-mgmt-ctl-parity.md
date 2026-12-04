# A28 - the AUTH-RESPONSE TX fix: P1 vendor TX-control parity (default off) + P3 TX-handshake readout

STATUS: host-only Phase-A28 deliverable of lane wifi-emission-control, TrackA. Implements
the two code parts of A27's minimal host-side fix for the last wall (the two round285 auth
responses never completed while probe responses did): **P1** restores the vendor 48-byte
TX-control fill (ctl[4]=0x01, ctl[5]=802.11 subtype) behind a NEW default-off module
parameter mgmt_ctl_parity, and **P3b** adds the missing class-5 TX-queue / per-class-credit
read-only row to the existing smac_gate attr. P3(a) (the tx_status_0x1f3 counter) is shown
to be already exposed in the cfg80211_status mgmt line, so no code change was needed there.
New tracked patch 0013 (4 files) on top of the accepted 0002-0012 chain; service.c (A25
W1/W2) untouched. Param count 94 -> 95 (build gate updated and documented). No device
contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; the F1b
firmware image and the tracked firmware were not touched.

## 0. What changed (short)

| part | change | default-off / safety |
| --- | --- | --- |
| **P1** | hi5622_mgmt_logic.c himg_build_hcc_mgmt_tx(): when mgmt_ctl_parity != 0, write ctl[4]=0x01 (mpdu_num:7|netbuf_num:1) and ctl[5]=(frame[0]>>4)&0x0f (the 802.11 subtype = frame class) - exactly the association-era builder's Round-60 fill | NEW param mgmt_ctl_parity (uint, 0644, default 0 = do not write ctl[4]/ctl[5]; the wire bytes are then identical to the accepted builder). Host-side wire bytes only; the frames still go through the accepted hi5622_frame_post() gate; no device register write, no new carrier, no new buffer |
| **P3a** | none needed: mgmt_state.tx_status_events is already printed as tx_status_0x1f3 in the cfg80211_status "mgmt:" line (hi5622_mgmt_status() in hi5622_mgmt.c (the tx_status_0x1f3=%u line at 577), appended to cfg80211_status by hi5622_cfg80211.c:984) | read-only; the round285 gap was the fire-side read, now in the fire plan (sec. 5) |
| **P3b** | hi5622_cfg80211.c smac_gate_show(): new compact read-only row tx-q5 for band+0xD78 (class-5 queue head), band+0xD80 (queue count), band+0xE61 (per-class credit byte for class 5) | read-only region-5 reads via the existing range-checked hi5622_fw_ram_read(); implausible band object -> SKIPPED, no read; no new param |

Pins (full detail in evidence/A28-pins.txt):
- module 1,917,024 B sha256 17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25 (95 params)
- strip-debug deploy 564,392 B sha256 6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901
- patch 0013 sha256 e9898c20e08272077c95d8de6b576f58144caa25246d412f989dd54ffd73e8ac, 5,771 B, 111 lines, 5 hunks, 4 files, additions only (66 added / 0 removed)

## 1. Why: A27's H1/H2/H3 and what P1/P3 can and cannot prove

A27 (next/trackA/A27-auth-rsp-tx-decode.md) re-derived the pinned firmware's g0-id6 mgmt-TX
path and the round285/286 fires:

* **H2 (V, real defect, not the discriminator):** the current builder leaves ctl[4]=ctl[5]=0;
the vendor-validated fill exists in build/assoc-build-tree/hi5622_mgmt_logic.c (Round 60
correction) and was dropped by the Dec-2 rewrite. With ctl[4]!=1 the firmware takes the
CA 0x60860 fallback (force class 5 -> queue manager CA 0xBFE54 -> class-5 enqueue/drain)
for BOTH probe and auth responses. Round286 proves that fallback leg delivers and completes
probe-class frames (7 posts -> 7 g1 id3 syn 0x01f3 completions), so the regression alone
cannot explain the probe/auth asymmetry; but it must be fixed for vendor parity (probe
responses should take the direct per-class dispatch at 0x60332, and auth responses should
carry the vendor class byte 0x0B into the fallback).
* **H1 (I, rank 1):** the remaining host-invisible stop points are (a) the per-class credit
byte band+class*20+0xDFD > 1 (the class-5 drain skips the queue: frames stay queued, no
submit, no completion), (b) the SMAC response handshake (per-link +0x115 window must be 0
and +0x40 staged descriptor non-zero; the CPU0 submit clears the window only on its
success path) and (c) a window left BUSY. The host cannot read these today - that is P3.
* **H3 (I/U):** the 0x01f3 report is gated on a firmware-written CB bit; a silent completion
is possible, so no-completion alone never proves no-TX (cross-check the queue/credit reads
and the client).

The honest bottom line (A27 sec. 4.5): no host-only change provably fixes the auth TX; P1
is the real vendor-CB restoration, P2 (existing keep-alive, rung parameters, no code) keeps
the TX-event/window hot across the client auth window, and P3 makes the next fire decisive
by reading the queue/window state after the posts.

## 2. P1: the vendor TX-control fill, gated by mgmt_ctl_parity (new param, default 0)

### 2.1 The change

hi5622_mgmt_logic.c, himg_build_hcc_mgmt_tx(), after the ctl[HIMG_CTL_COOKIE] store:

    if (hi5622_mgmt_ctl_parity) {
        ctl[HIMG_CTL_TYPE_CLASS] = 0x01u;      /* ctl[4] = mpdu_num:7|netbuf_num:1 */
        ctl[HIMG_CTL_FRAME_CLASS] =
            (himg_u8)((p->frame[0] >> 4) & 0x0fu);  /* ctl[5] = 802.11 subtype */
    }

with in hi5622_mgmt_logic.h:
    #define HIMG_CTL_TYPE_CLASS   0x04u
    #define HIMG_CTL_FRAME_CLASS  0x05u
    extern unsigned int hi5622_mgmt_ctl_parity;

and the module-parameter registration in hi5622_mgmt.c (next to mgmt_tx/mgmt_rx/mgmt_filter):
    module_param_named(mgmt_ctl_parity, hi5622_mgmt_ctl_parity, uint, 0644);
    MODULE_PARM_DESC(mgmt_ctl_parity, "mgmt TX control-block parity (A27 P1): 0=accepted
    line, ctl[4]/ctl[5] left zero (default), 1=vendor fill ctl[4]=0x01, ctl[5]=802.11 subtype");

The parameter backing variable lives in the portable logic unit (hi5622_mgmt_logic.c) so the
host selftest/KAT compilation of that file still links; the kernel half registers it.
Parameter path: /sys/module/hi5622_wifi/parameters/mgmt_ctl_parity (0644).

Why this exact fill (A27 sec. 5.2 / the historical source): the vendor 48-byte TX control
block byte +0x04 is mpdu_num:7|netbuf_num:1 = 0x01 for one netbuf (the firmware g0-id6
handler at CA 0x601FC gates on ctl[4]==1) and byte +0x05 is the frame class = the 802.11
subtype. The association-era builder build/assoc-build-tree/hi5622_mgmt_logic.c:211-212
wrote exactly these two bytes (Round 60 correction) and the rest of its builder function is
identical to the current one (diff: only those lines + their comment).

### 2.2 Default-off proof (source + built binary + host wire harness)

Source: the fill is inside `if (hi5622_mgmt_ctl_parity)`; the variable is BSS zero by
default; with the parameter at 0 the two bytes are never written and stay at the memset
zero. No other line of the builder is conditioned on the parameter.

Host wire harness (evidence/A28-wire-identity.txt): the portable builder was compiled four
ways and its full g0-id6 wire bytes dumped for a 30-B auth response (frame[0]=0xB0), a
142-B probe response and a 238-B larger probe response:
- **A == B**: pre-edit builder vs the new builder at default 0 -> byte-identical wire for all
  three frames (the param-0 path produces exactly the current wire bytes);
- **C == D**: new builder at parameter 1 vs the historical association-era builder ->
  byte-identical wire for all three frames (the fill is exactly the historical fill);
- **B vs C**: the only differing bytes are wire[16] (ctl[4]) 0x00 -> 0x01 and wire[17]
  (ctl[5]) 0x00 -> subtype (0x0B auth / 0x05 probe).

Built-module proof (objdump --disassemble=himg_build_hcc_mgmt_tx, new module):
hi5622_mgmt_ctl_parity is .bss 0x3b4 and the compiler's .LANCHOR0 for this function
resolves to the same offset; the code loads it and branches around the two stores:
  2d694/2d698: movw/movt r2, #.LANCHOR0   ; &hi5622_mgmt_ctl_parity
  2d6bc: ldr  r3, [r2]                   ; param value
  2d6c0: cmp  r3, #0
  ... independent wire stores ...
  2d704: beq  2d720                      ; param 0 -> skip the fill
  2d70c: strb r3(1), [r4,#16]            ; ctl[4]
  2d71c: strb r3(subtype), [r4,#17]      ; ctl[5]
  (the wire was memset to zero at 0x2d65c before this, so param 0 leaves both bytes 0x00)

### 2.3 Where P1 stands relative to A27's expected observables

A27 sec. 5.2 expects, with the fill: (1) probe responses still post+complete (now via the
direct class-5 dispatch 0x60332 instead of the CA 0x60860 fallback queue leg); (2) no new
first-gate/short-frame firmware logs for mgmt posts; (3) after a probe post, smac_gate
entry0+0x40 becomes non-zero (staged descriptor) and +0x115 returns to 0; (4) the
tx_status_0x1f3 counter keeps incrementing. The auth response still takes the CA 0x60860
fallback (its ctl[0]=6 <= 2 is not > 2, so the vendor class 0x0B keeps it on the fallback
with the user pre-sync no-op), i.e. P1 alone does not move the auth frame to a different
leg - which is exactly why P2/P3 stay in the fire.

## 3. P3: the readout that turns the next fire into a decisive experiment

### 3.1 P3(a) - tx_status_0x1f3: already exposed (no code change; documented)

mgmt_state.tx_status_events (hi5622_mgmt.c) is incremented by hi5622_mgmt_cfg_syn() when the
D2H g1 id3 payload carries u16[payload+8] == 0x01f3, and it is printed in the cfg80211_status
"mgmt:" line:

    mgmt: tx=... | posts=%u refused=%u errors=%u tx_status_0x1f3=%u | rx_events=...

hi5622_mgmt_status() in hi5622_mgmt.c (line 577); the line is appended by hi5622_cfg80211.c:984. The round285 fire
never captured it because its status read grepped only "ap-mlme". The fire plan therefore
captures the complete cfg80211_status line with grep -a 'mgmt:' plus a full dmesg (the
completion line is "hi5622: mgmt TX completion event observed (D2H g1 id3 syn_id 0x01f3...)").

### 3.2 P3(b) - the class-5 TX queue / per-class credit row (new, read-only)

Existing smac_gate already prints the A27 handshake words (entry0 +0x40/+0x44/+0x48/
+0x114/+0x115/+0x116 and entry1 counterparts); no change was needed for those. Patch 0013
adds one compact row to the same attribute:

    tx-q5: band+0xD78(head)=0x%08x band+0xD80(count)=%u band+0xE61(credit8/class5)=0x%02x
           (drain runs while credit<=1; count>31 = full)

Guard / read path: the band object is the same TBTT-walk object the attr already resolves
(mctx from fw_ram_read(0x171458)/fw_ram_read(0x172504) -> fw_ram_read(mctx+OFF) = bandobj).
It must be in [0x00100000, 0x0217ffff-0xE64]; otherwise the row prints
"tx-q5: SKIPPED (band object 0x%08x not plausible; no device read)". The three reads use
the existing range-checked firmware-RAM reader hi5622_fw_ram_read():
- band+0xD78: class-5 queue head/list (u32; A27 sec. 3.4 walk).
- band+0xD80: class-5 queue count (u32; the firmware compares it to 31 = full).
- (band+0xE60)>>8: the u8 per-class credit/state byte at band+class*20+0xDFD, class 5 ->
  band+0xE61 (the drain runs only while it is <= 1).
No writes, no posts, no new indirect object; the row is one ~190-B line and smac_gate stays
well below PAGE_SIZE. No new param beyond P1. Live bandobj example from the saved TBTT
lines: 0x0015ca08 -> the reads are CPU 0x0015d780 / 0x0015d788 / 0x0015d868.

### 3.3 Expected values / diagnosis (A27 sec. 3.5/3.6/6.2)

| observation after the auth window | reading |
| --- | --- |
| credit byte band+0xE61 > 1 | the class-5 drain skipped the queue: frames queued, no submit/completion = H1(a) |
| queue count band+0xD80 > 0 after the auth posts, no matching 0x01f3 | frames queued but never fetched |
| +0x115 != 0 or +0x40 == 0 after the posts | the CPU0 submit/SMAC handshake did not re-arm = H1(b)/(c) |
| credit <= 1, count 0, no completion | the g0-id6 handler/queue leg itself did not take the auth frames |
| **client past authentication (SUPERSEDED - see 5b-F4)** | PASS primary is CLIENT-side (supplicant auth response / associated / key negotiation); a 0x01f3 completion is SUPPORTING only because the 1000 ms keepalive posts are the same auth-shaped g0-id6 frames and confound completion pairing |

### 3.4 Fire-side read pack (must be saved in the wave dir; this is the P3a/P3c part)

Full dmesg (dmesg > $W/dmesg-capture.txt), the complete cfg80211_status (grep -a 'mgmt:'),
smac_gate (with the new tx-q5 row), rd_status, rd_dep, hcc_status, h2d_status, ete_dump,
plus the client/supplicant logs and the F1b image identity read (box sha).

## 4. Build, KAT and patch verification

- Driver-tree build gate updated: EXPECT_PARAMS 94 -> 95 (EXPECT_CC 63 unchanged); the new
  build.sh sha256 is 59e0e584a81917e5805509de5e3b765875065790d5a9b3262ef90f19a5ded238.
- Two clean builds: CC=63 warnings=0 errors=0 params=95, vermagic 6.18.60 SMP mod_unload
  ARMv7 p2v8, ALL GATES PASS both times; module/deploy artifacts byte-identical (cmp).
- KATs (sources unchanged): 116/116, 87/87, 85/85 PASS.
- Patch 0013: 5,771 B, 111 lines, 5 hunks, 4 files, additions only (66/0). Forward apply on
  fresh pre-edit bases reproduces the edited tree; reverse apply reproduces the bases;
  regenerating the diff reproduces the installed patch; git apply --check and patch(1) are
  both clean. Base/edited shas: evidence/A28-pins.txt.

## 5. Fire plan (one attended F1b boot; P1+P2+P3 together)

Preconditions: recovery card armed; F1b image identity (box sha bac39a19... per the A27
manifest); the new module (17ffc5ec..., 95 params) deployed; one cold boot, no retries.

Module/rung parameters: **mgmt_ctl_parity=1** (P1 on) + the A27 P2 window primer via the
existing keep-alive: keepalive_ms=1000, keepalive_shape=0 (the historic 30-B auth-shaped
frame through the same g0-id6 builder); plus the accepted rung set ap_mlme=1, mgmt_tx=1,
mgmt_rx=1, mgmt_filter=1, allow_frames=4096, d2h_kick_s=2, CLIENT=1, CLIENT_EARLY=1.
Control: the same boot class with mgmt_ctl_parity=0 is the accepted line (not needed in the
same session; the harness + binary proof cover byte identity).

**SUPERSEDED by 5b-F4 for PASS/FAIL attribution:** the PASS bullet below is kept as history; the fire PASS is CLIENT-side (client past authentication) and completions are supporting only.

- **PASS:** >= 1 "mgmt TX completion event ... syn_id 0x01f3" whose timestamp pairs the two
  ap_mlme AUTH posts (within ~1 s), AND/OR the supplicant logs the received authentication
  response / moves to association; AP remains AP-UP; all INVALID gates pass.
- **PARTIAL:** completions continue for keepalive/probe frames but not for the auth posts;
  the client still times out; the post-window tx-q5/credit and smac_gate +0x40/+0x115 reads
  then decide H1(a) vs H1(b)/(c) (sec. 3.3).
- **FAIL:** identical to round285 (2 auth posts, no matching completion, client
  AUTH_TIMED_OUT) with all INVALID gates passing and keepalive/probe completions present ->
  the wall is not window priming; next technique is firmware-side (A27 sec. 8).
- **INVALID:** AP_START != OK; golden handshake != 0x86807fef/7/2/0xabcd; page_lost > 0;
  mask != 0; H2D lane_closed or a refusal; F1b/box sha mismatch; no entry witness (lastauth
  ts == 0); no auth frame delivered to the MLME (auth_rsp_tx == 0); client off-channel;
  missing full dmesg / cfg80211_status mgmt line / smac_gate capture.
- **STOP:** any 0xFFFFFFFF firmware-RAM/reg read, PCIe AER/fatal or SError, heartbeat stop,
  panic -> capture, power-cycle, do not retry.

## 6. Regeneration commands

    # 0. pre-edit copies + base shas (the current REV2b+W1W2 tree)
    mkdir -p /tmp/a28/snapshot
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_mgmt{,_logic}.c \
          /home/shibbityshwab/stockparity/tree/hi5622_mgmt_logic.h \
          /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a28/snapshot/
    sha256sum /tmp/a28/snapshot/*   # see evidence/A28-pins.txt

    # 1. build gate: /home/shibbityshwab/stockparity/tools/build.sh EXPECT_PARAMS=95

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a28/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a28/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 17ffc5ec... / 6d0e9001... both times

    # 3. KAT
    OUT=/tmp/a28 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0013 from the pre-edit copies + the edited tree
    cd /tmp/a28
    : > 0013-mgmt-ctl-parity.patch
    for f in hi5622_mgmt.c hi5622_mgmt_logic.c hi5622_mgmt_logic.h hi5622_cfg80211.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0013-mgmt-ctl-parity.patch || true
    done
    sha256sum 0013-mgmt-ctl-parity.patch   # e9898c20...

    # 5. verify forward + reverse + regeneration identity + apply compatibility
    #    (see evidence/A28-patch-verify.txt)

    # 6. param-0/param-1 wire identity harness (see evidence/A28-wire-identity.txt)
    #    A pre-edit, B new@0, C new@1, D assoc-build-tree: A==B, C==D, B-vs-C only
    #    wire[16]=0x01 and wire[17]=subtype.

## 7. Risks / scope notes

1. P1 changes two wire metadata bytes of every g0-id6 management frame when the parameter is
   1 (probe responses, auth responses, keepalive frames). No device register write, no new
   carrier/buffer; the frames still pass the accepted hi5622_frame_post() gate. Per A27 the
   fill is the campaign's own previously validated vendor CB; risk LOW.
2. Default 0 is byte-identical to the accepted line (harness A==B + built-module branch
   proof). The fire must LOAD with mgmt_ctl_parity=1; a default load changes nothing.
3. P3 rows are read-only region-5 reads through the existing range-checked reader; an
   implausible band object prints SKIPPED and reads nothing. No persistence, no writes.
4. service.c (A25 W1/W2) is untouched; the F1b image and the tracked firmware are untouched;
   no new host memory/DMA/firmware-RAM write/mailbox write/rmmod.
5. One known non-code gap: P3(a) needed no code (already exposed); the fire plan carries it
   as a read-pack requirement (full dmesg + cfg80211_status mgmt line), because that was the
   round285 missing datum.
6. Independent verifier re-audit is expected before the fire; the patch is additions-only
   and every claim above names its file/artifact.

## 8. Evidence map

* evidence/A28-build-gates.txt, A28-build1-gates.out, A28-build2-gates.out - the two clean
  builds and their identical shas (params=94 -> 95)
* evidence/A28-build-determinism.txt - module and deploy artifacts byte-identical (cmp)
* evidence/A28-build1.log, A28-build2.log - raw build logs
* evidence/A28-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A28-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  additions-only, hunk map, git apply check, scope
* evidence/A28-wire-identity.txt - the four-way host wire harness (A==B, C==D, B-vs-C
  deltas), wire prefixes and the built-module param branch disassembly
* evidence/A28-readout.txt - P3(a) already-present proof; P3(b) row/guard/addresses/expected
  diagnosis; the fire-side read pack
* evidence/A28-pins.txt - all pins, the param/wire/readout tables and risks
* local (gitignored): build/linux-kbuild/a28/
* A27 is the decode this implements; A21/A22/A25/A26 were not edited.

**SUPERSEDED for PASS/FAIL:** the §5 PASS rule above is superseded by §5b-F4 (client-side primary, completions supporting); a fire is only valid with the §5b F1-F5 gates and capture.

## 5b. FIRE-SIDE GATES AND CAPTURE (added 2026-12-04 15:45 after the a28-verify NO-GO on §5 as written)

The driver patch was independently verified GO by a28-verify; the NO-GO was fire-side only (the wrapper
never saved dmesg, the effective-param/module identity was not gated, the entry-witness read was not in
the pack, and "completion pairs the AUTH posts" was confounded by the 1000 ms auth-shaped keepalive).
The following were added to the fire line (gitignored bench scripts; the driver tree is UNCHANGED):

* **F1 identity/effective-param gates (fail closed before any frame):** the wrapper now requires host
  module sha `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`, size 564392 B,
  95 params; the deployed box module sha must equal the same pin; the box dmesg capture path must
  return >=2 lines (aborts exit 12/13/14). The rung re-gates AFTER insmod via sysfs: box module sha,
  `/sys/module/hi5622_wifi/parameters` count == 95, and effective `mgmt_ctl_parity=1`,
  `keepalive_ms=1000`, `keepalive_shape=0`; it prints `A28_GATE=PASS ...` or `A28_GATE=FAIL ...` and
  exits 12 (a forgotten env var can no longer silently run the control line).
* **F2 capture (the round285 loss):** after the client window the wrapper saves to `$W/a28/`: full
  `dmesg` (kernel timestamps), full `cfg80211_status`, full `smac_gate`, `rd_status`, `rd_dep`,
  `hcc_status`, `h2d_status`, `rx_attrib`, and `identity.txt` (F1b image + driver-module shas + effective params).
  The rung also prints an `A28_` capture pack and saves `/root/a28-capture-dmesg.txt` box-side.
* **F3 entry witness:** band0 `lastauth` (ts/seq/SA) is read AFTER the client window, saved, and
  GATED: ts != 0 -> `entry_ok=1`; otherwise the verdict is `INVALID FOR THE A28 TX TEST` (the TX wall
  was not exercised).
* **F4 PASS attribution:** the PRIMARY pass criterion is client progress past authentication
  (supplicant `Authentication response` / `CTRL-EVENT-CONNECTED` / `Associated with` / WPA key
  negotiation, or the client log); TX completions are SUPPORTING only. The 1000 ms keepalive posts are
  the same 30-B auth-shaped g0-id6 frames, so completion pairing alone can never PASS. PARTIAL = auth
  posts + completions but no client progress; FAIL (bounded) = auth posts but no completion for >=2
  keepalive intervals and no client progress.
* **F5 extra gates:** keepalive posts > 0, probe-response posts > 0 and completion events > 0 with
  parity=1 (a P1 probe regression must not be misread as an auth result); the mgmt TX status line
  (`tx_status_0x1f3`) is captured from `cfg80211_status` + full dmesg fallback (the 4 KiB status
  assembly can truncate silently).
* Script pins for the audited fire line: rung `9f71d67a5d9605ac636e1152a10eaaf470c190a01ac514af01d8e5e3b2d5deff`,
  wrapper `8d7d046ea4c83b248999baef821c86243615b230833b23fd824b9727207d35b0` (both syntax-checked).
* SHOULD-FIX (non-blocking, pre-existing): the P3 `smac_gate` guard upper bound is
  0x0217f19b while the driver reader window is 0x0207ffff; a rogue bandobj in the gap could read BAR0
  past region 5 (read-only; all-ones -> STOP). Left as-is for this fire; noted for the next patch.

**Exact run line (M5; the wrapper defaults are NOT this line):**

```
W=<fresh wave dir> FW_ARG=FIRMWARE.F1b.bin MGMT_CTL_PARITY=1 KEEPALIVE_MS=1000 KEEPALIVE_SHAPE=0 \
CLIENT=1 CLIENT_EARLY=1 AP_MLME=1 MGMT_FILTER=1 ALLOW_FRAMES=4096 D2H_KICK_S=2 \
STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 EMISSION=1 \
bash build/assoc-final-fire-lineA.sh
```

Pre-run identity gates now include the F1b image sha (`bac39a19...`, fail-closed exit 15) in addition to
the driver module pin (`6d0e9001...`, exit 12/13), the box dmesg capture path (exit 14), and the rung
effective-param gate (exit 12). M1 (remote-command quoting), M2 (stale supplicant/client log clear),
M3 (keepalive/probe/completion/rung-gate fail-closed branches) are in wrapper `634125b2...` -> now
re-recorded with the M-series fixes; script shas are refreshed in the ledger/REPORT entry.
