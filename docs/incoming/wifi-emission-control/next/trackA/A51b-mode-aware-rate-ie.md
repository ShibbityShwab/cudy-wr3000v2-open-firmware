# A51b - mode-aware captured rate/PHY bodies and the uE0/uE4/uE8 witness (no new param, params stay 106)

STATUS: host-only Phase-A51b deliverable of lane wifi-emission-control, TrackA.  The A51 fire
(round300-a51) was a valid, interpretable STOP: the captured bodies were consumed exactly, but the
data-class TX completion regressed below A49 (u1t0 rptr 0 vs 3, msg1 completed 0 vs 3).  The host
analysis (build/audit/a51-fire-analysis.md) found two confirmed contradictions in the new per-user
context and named the decisive blind spot.  A51b keeps the lever message-minimal and adds no new
parameter (params stay 106): it extends ap_mlme_user_rate_ie with value 2 (mode-aware: zero the
VHT/HE blocks the derived mode does not advertise, keep the HT block), value 3 (value 2 + the
20 MHz bandwidth bytes HT[3]/HT[4]=1, isolating contradiction 2), value 4 (mode-alone control: all
blocks zero, mode 0x02), keeps value 1 as the frozen A51 verbatim body and value 0 as the accepted
A49 wire, and adds the read-only user+0xE0/+0xE4/+0xE8 witness fields to the existing h2d_status
user rows.  Only 0x07D5 body construction changed; carrier/keys/totals/pad and the H2D validator
are untouched.  No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger
untouched; no fire script edit.

Pins (full detail in evidence/A51b-pins.txt):
- module 2,005,356 B sha256 aed285993f868d0d83daaccdfa1e48147eadb24e64849375b8dc57587d78f069 (106 params, UNCHANGED)
- strip-debug deploy 603,352 B sha256 7052609b68801682cc0ab994dcf3e090ce9c5609588de9b8b293ece8bb2a58bb
- patch 0025 sha256 052ac8bcb778b3f889e63a0a46ec8710af9289e4d7d3cc8f46f8c225cee1f7fa, 13,356 B, 271 lines, 10 hunks, 4 files (+148/-39)
- KATs 116/116, 87/87, 85/85 + the extended mode/body KAT 50/50; host frame/gate harness 55/55
- build gate and KAT tool UNCHANGED: EXPECT_PARAMS 106, tools/build.sh sha 722226d1..., tools/run-kat.sh sha fb2917ae...

## 0. Why this build (A51 fire, STOP; A51b analysis)

The A51 fire consumed the captured bodies exactly as designed: user+0x20 = 0x00020202, the
user HT/VHT/HE blocks equal the captured bytes, u3b/u3c = 0x01/0x01, and no measured per-user field
changed outside the four body writes.  The class-1 request builder still passed and submitted
(state=0x00000001; submit advanced during the run) while the user-1 MSDU cell rptr stayed 0, i.e.
the refusal is after submit, in the stored per-user rate/PHY context.  The analysis decoded two
confirmed contradictions there, neither validated by the firmware:

H1 (leading) - the 0x07D5 worker CA 0x83F4C is CONTENT-BLIND.  Disassembly
(analysis/fw-83f4c-07d5-worker.dis) shows it copies the HT/VHT/HE handle blocks unconditionally
through FE450/FE48C/FE504 (plain copy setters; FE412/FE4B4 the getter counterparts - no
rate/format validation, they only log copy failures) and then derives the rate-mask words:
    u+0xE0 = uxth((1 << (user+0x53 + 13)) - 1)          ; user+0x53 = HT[3]
    u+0xE4 = (1 << (((u16@u+0x82 >> 7) & 7) + 13)) - 1  ; only if user+0x90 = VHT[20] == 1
    u+0xE8 = (1 << (16 + ((HE[5] >> 3) & 3))) - 1       ; only if user+0x94 = HE[0] == 1
  without ever reading the mode byte (user+0x20).  Under our HT-only mode 0x02, the captured
  40 MHz HE-session blocks therefore produced uE0 = 0xFFFF and uE8 = 0x7FFFF (A49's zero blocks:
  uE0 = 0x1FFF, HE branch skipped).

H2 (confirmed, co-leading) - the captured HT block's own bandwidth bytes contradict our 20 MHz
fixture and overwrite the 0x07D1 correction: the 0x07D1 worker CA 0x87C54 FE412-copies the user HT
block, sets stack[3] = body[2], stack[4] = body[3] and FE450-writes it back (vendor builder
CA 0x634C4 sources body[2]/[3] from mac_user+0x53/+0x54), but the family order is 0x07D1 then
0x07D5, so the captured 44-B HT block (vendor 40 MHz values HT[3]=3/HT[4]=5) overwrites our 1/1 by
the time the fire reads it - uE0 0x1FFF -> 0xFFFF and a 40 MHz-era HT context advertised on a
20 MHz ch6 AP.

Both contradictions are unmeasurable in the A51 read pack because uE0/uE4/uE8 are not printed.
A51b removes the mode-contradictory block bytes (value 2), isolates the bandwidth bytes (value 3)
and isolates the mode byte (value 4), and makes the masks visible.

## 1. Analysis mapping

| A51b analysis item | verdict | this patch |
| --- | --- | --- |
| H1: HE/VHT blocks under HT-only mode; worker content-blind; uE0/uE8 derived without mode | [V] decode; [I] cause | value 2 zeroes HE unless mode 0x08, VHT unless mode 0x04; uE0/uE8 witness |
| H2: captured HT[3]/HT[4]=3/5 overwrite the 0x07D1 1/1 bandwidth bytes | [V] confirmed | value 3 sets HT[3]=HT[4]=1 (20 MHz) |
| mode byte / missing 0x322-0x323 rate entries ambiguity | open | value 4 = mode-alone control (blocks zero, mode 0x02) |
| frozen A51 reproducibility | required | value 1 keeps the exact A51 body (sha 6f3c2c5b...) |
| no new message family / no new param | required | params stay 106; only 0x07D5 body construction |
| the SMAC-side reject | [U] | not decoded; the fire's completion/rptr decide |

## 2. The bodies (0x07D5, 0x90 B; carrier/key/length/pad unchanged)

The captured constants are the vendor 0x07D5 body from the stock WPA2-session reference capture
(vendor_bodies.tsv ts 186616-186619; vendor_07d5_layout.txt): HE 58 B, VHT 24 B, HT 44 B, nrates
0x0c, legacy rates 02 04 0b 0c 12 16 18 24 30 48 60 6c, captured mode 0x0a, spare 00 00.  A51b
reconstructed each body directly from those capture files (not from the analysis script) and
sha256-verified it; all five shas match the analysis artifact exactly, so the verified bytes are
hardcoded in the portable builder:

| value | body (0x90 B) | sha256 |
| --- | --- | --- |
| 0 | accepted line: AID, zero HE/VHT/HT, nrates/rates, mode 0 | 7ee1ac48ff2361eb3344998b2fdf9eac65f41980db14a8949b823ffc6a25ee77 |
| 1 | frozen A51 verbatim: captured blocks, mode as derived | 6f3c2c5bdac038d797e370bfb9800dd94264f521c5ac648a2e7cd6ecdef9725c |
| 2 | mode-aware: HE zero (mode&0x08=0), VHT zero (mode&0x04=0), HT captured, mode 0x02 | 49d5fee74d4a24b85fad80812230528d93a0f442ac447828796f276855f8d89a |
| 3 | value 2 + HT[3]=HT[4]=0x01 (body[0x57]/[0x58], the mac_user+0x53/+0x54 bandwidth bytes) | 2ac73af2ca0521b0c39662a98456f60f58a12049981a5a3239dabba2fe408446 |
| 4 | mode-alone control: all three blocks zero, mode byte forced 0x02 | e8217cfa6a10a0a6c31a418abd615c737753c8e8b7241bf4d6678aa3758f0fb0 |

Values >4 behave as value 2 (documented).  The 0x07D1/0x07D3/0x07D7 bodies are the A51 content for
every nonzero value (0x07D1 01000101020202030101000100000000, 0x07D3 01000500, 0x07D7
02144000000000000000000001000000); 0x07D4/0x0077 unchanged.  Derived firmware state the worker
will build: v2 uE0=0xFFFF, uE4 not written (VHT[20]=0), uE8 not 0x7FFFF (HE branch skipped);
v3 uE0=0x3FFF; v4 uE0=0x1FFF.

## 3. The new read-only witness

The existing h2d_status rows now print user+0xE0/+0xE4/+0xE8 alongside the current fields:
"bandstage user aid=1: ... u18=... u20=... u28=... u3a=... u3b=... u3c=... u3d=... uE0=0x...
uE4=0x... uE8=0x..." and the "walkrow uid=..." obj fields for the resolved uid.  Same read pack,
read-only, no wire change; inert at default 0 (the fields already exist in the user object).

## 4. Default-off proof

- No new parameter: modinfo stays 106; the build gate EXPECT_PARAMS=106 is unchanged
  (tools/build.sh sha 722226d1... unchanged this round).
- Value 0: the 0x07D5 case never calls the builder (built-module guard: hap_post_user_cfg
  36b78 ldr [hap+0x478], cmp 0, beq legacy path) and every body path is the accepted line; the
  builder's value-0 output equals the A49 body sha 7ee1ac48..., so the value-0 wire is
  byte-identical by construction and by the guard.
- Value 1: the builder reproduces the frozen A51 body sha 6f3c2c5b... exactly, so A51 value-1
  behavior is untouched (no re-fire needed to trust it).
- Only the 0x07D5 body construction differs for values 2/3/4; h2d_frames.c and
  hi5622_frame_post.c are byte-identical to the A51 pins (no validator/carrier/total/pad change).
- The new witness fields are read-only; h2d_bandstage_show has 89 hi5622_fw_ram_read calls and
  0 write calls (A51b-guard-disasm.txt).

## 5. Expected fire witnesses (round301-a51b, value 2)

| witness | expected |
| --- | --- |
| user aid=1 | u20=0x00020202 (0x07D1 writes it), u3b/u3c=0x01/0x01, HT block = captured 44 B, VHT block all zero, HE block all zero |
| uE0 / uE4 / uE8 | uE0=0x0000FFFF, uE4 unchanged (VHT[20]=0 -> not written), uE8 != 0x0007FFFF (HE branch skipped; compare pre/post - the A51 0x7FFFF must be gone) |
| pre snapshot | the A51 run's uE0/uE8 values captured before the load (documented A49/A51 baseline) |
| A38 | submit >= 1, runs >= 1, state=0x1; u1t0 rptr > 0 target (A49: 3-4) |
| A33/data_tx | eapol_posts=4, completed >= 1, eapol tx >= 1, msg1 >= 1 (a34 err=-16 may persist - valid A49 had it, not a gate) |
| client | EAPOL-Key RX lines |
value 3 (only if value 2 fails): same but uE0=0x00003FFF and the user HT block's bytes 0x53/0x54
= 1/1; expected completion restoration if H2 is the cause.  Value 4 (only if 2 and 3 fail): uE0 =
0x1FFF, all blocks zero, mode byte 0x02.

## 6. Fire plan (round301-a51b; owner-side)

Line: the same A49 line as round300-a51 (same wrapper/rung/scripts, ch6 HT20 fixture, client
MT7922, A49 band_ctx, data_tx/kick/notify params) + the A51b module (params 106) +
AP_MLME_USER_RATE_IE=2 first; value 3 only after a value-2 FAIL; value 4 only after both fail.
One attended cold boot, one module load, no rmmod; recovery door armed, bench link PASS, verified
UART capture; W = build/linux-kbuild/waves/round301-a51b.
RUNG: the A28 gate must expect AP_MLME_USER_RATE_IE=2 (currently 1/1) and the A51 GATES row must
print effective=2/2, params=106; otherwise INVALID.
ENTRY GATES: A28 valid (client authenticated+associated); switch_sent=1; handler_runs>=1;
submit>=1; cfg_posts % 6 == 0 && cfg_refused == 0; the pre snapshot (or documented A49/A51
baseline) captures uE0/uE4/uE8; no SKIPPED decider; modinfo 106 params; working UART capture.
PASS-STEP: msg1 TX completion >= 1 AND client EAPOL-Key RX >= 1 (the pair is the target -
completion alone already happened in A49).
PASS-FULL: CTRL-EVENT-CONNECTED (+ ARP).
DECIDERS:
- PARTIAL / H1-confirmed: rptr>0 and completion>=1 but client still silent -> the HE/VHT
  contradiction caused the completion regression; the HT20 rate content is still wrong -> next
  value 3 (H2) and/or the FE450/FE48C/FE504 IE->handle decode (no fire).
- FAIL / H1-refuted: rptr=0 and completion=0 again -> value 3; if value 3 fails too -> value 4
  (mode-alone), then the (c) IE->handle decode.
- INVALID: module/params/effective-value mismatch; cfg_refused != 0; any standard
  A28/A37/A38/A43/A45/A49 gate failure; a SKIPPED decider; bodies not consumed (u20 low byte !=
  0x02, HT block zero, u3b/u3c != 0x01/0x01); no working UART capture.
- STOP (unchanged A51 rules): no reload; panic/SError/page alarm; H2D refusals beyond the
  liveness stub.
If value 2 PASSes, values 3/4 are not fired.

## 7. Build / KAT / patch verification

- Params stay 106; build gate unchanged (EXPECT_CC 63, EXPECT_PARAMS 106); tools/build.sh and
  tools/run-kat.sh shas unchanged.
- Two clean builds: CC=63 warnings=0 errors=0 params=106, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS plus the extended A51b mode/body KAT 50/50 (27 A51 mode-bit
  checks + 23 body-construction checks: exact sha and bytes for values 0..4, HE/VHT mode gating at
  modes 0x06/0x0a/0x0e, v3 HT[3]/[4], v4 forced mode byte and zero blocks, unknown-value
  fallback, AID/nrates/rates written in every value).
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness; no validator/carrier change).
- Patch 0025: 13,356 B, 271 lines, 10 hunks, 4 files, +148/-39; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff reproduces
  the installed patch; git apply --check OK.
- Scope: exactly hi5622_ap_mlme_logic.h/.c (captured block constants + the host-KATed body
  builder), hi5622_ap_mlme.c (0x07D5 case calls the builder; docs) and h2d_send.c (witness fields)
  changed; h2d_frames.*, hi5622_frame_post.c, the A49 band_ctx code, build scripts and all other
  files unchanged; the F1b image / tracked firmware / fire scripts untouched.
- Independent body verification: reconstructed from the raw capture files (layout hex runs equal to
  the 0x07D5 wire body in vendor_bodies.tsv) and sha-computed with an independent tool; all five
  shas match analysis/a51b-bodies.txt - no divergence, the verified bytes are hardcoded.

## 8. Regeneration commands

    # 0. pre-edit copies + base shas (current A51 tree)
    mkdir -p /tmp/a51b/snapshot
    cp -p <tree>/{hi5622_ap_mlme_logic.h,hi5622_ap_mlme_logic.c,hi5622_ap_mlme.c,h2d_send.c} /tmp/a51b/snapshot/
    cp -p <lane>/tools/stockparity_kat_user_rate_ie.c /tmp/a51b/snapshot/
    sha256sum /tmp/a51b/snapshot/*   # see evidence/A51b-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=106 (UNCHANGED)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51b/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51b/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect aed28599... / 7052609b... both times, 106 params

    # 3. KATs (the 4th block now runs 50 checks)
    OUT=/tmp/a51b bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85 + 50

    # 4. host frame/gate harness (device-free; unchanged harness)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a51b/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a51b/host_frames_test   # 55/55

    # 5. regenerate patch 0025 from the pre-edit copies + the edited tree
    cd /tmp/a51b
    : > 0025-a51b-mode-aware.patch
    for f in hi5622_ap_mlme_logic.h hi5622_ap_mlme_logic.c hi5622_ap_mlme.c h2d_send.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0025-a51b-mode-aware.patch || true
    done
    sha256sum 0025-a51b-mode-aware.patch   # 052ac8bc...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A51b-patch-verify.txt)

    # 7. default-off / builder / witness binary check
    #    (see evidence/A51b-guard-disasm.txt)

## 9. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| A51 was a valid lever-CONSUMED regression (bodies consumed, submit advanced, rptr 0) | [V] | round300-a51 witness diff (analysis/witness-diff-A49-A51.txt) |
| the 0x07D5 worker is content-blind; FE450/FE48C/FE504 raw copies; uE0/uE4/uE8 derived from block bytes without mode | [V] | analysis/fw-83f4c-07d5-worker.dis + FE* decode |
| H1 (HE/VHT blocks under HT-only mode) is the leading cause | [I] | mechanism confirmed; the SMAC reject is undecoded |
| H2 (HT[3]/HT[4]=3/5 overwrites our 0x07D1 1/1) is a confirmed second contradiction | [V] | 0x07D1 worker CA 0x87C54 + vendor 0x634C4 + family order |
| values 0/1 reproduce the A49/A51 bodies byte-for-byte | [V] | KAT sha 7ee1ac48.../6f3c2c5b... |
| values 2/3/4 build the intended mode-aware/bw/control bodies | [V] | KAT sha+bytes; independent reconstruction from the capture |
| the new witness fields are read-only and inert at 0 | [V] | disassembly (89 reads/0 writes) + same read pack |
| value 2 restores the TX completion / fixes the 4-way | [U] | exactly what round301-a51b measures |
| value 3 isolates H2; value 4 isolates the mode byte | [U] | conditional fires after value-2 FAIL |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX |

## 10. Risks (A51 fire analysis section 3 + patch-specific)

1. The SMAC-side reject is undecoded [U]; value 2 removes both confirmed contradictions but is not
   a proven cause.
2. The captured blocks are the same MT7922 client's 40 MHz HE session; value 2 keeps the HT block,
   so H2 (bandwidth bytes) is only isolated by value 3 - do not combine values in one fire.
3. uE4 is expected unchanged in every A51b value because VHT[20]=0; a written uE4 means the VHT
   path woke up - record it.
4. uE8's pre-load value is not in the A49 baseline; the decider is "value-2 post-run uE8 !=
   0x7FFFF" (HE branch skipped), not a specific number.
5. a34 kick err=-16 is present in the valid A49 run too and is not a gate.
6. One fire per value; value 3 only after a value-2 FAIL, value 4 only after both.

## 11. Evidence map

* evidence/A51b-build-gates.txt, A51b-build1-gates.out, A51b-build2-gates.out - the two clean
  builds (params=106)
* evidence/A51b-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A51b-build1.log, A51b-build2.log - raw build logs
* evidence/A51b-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85 + 50/50)
* evidence/A51b-kat-user-rate-ie.log - the extended mode/body KAT output and coverage
* evidence/A51b-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A51b-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, independent body-sha verification
* evidence/A51b-guard-disasm.txt - the five default-off guards, the builder value/mode gating,
  the read-only witness reads, the page budget, the unchanged-image proof
* evidence/A51b-readout.txt - the A51 STOP framing, the H1/H2 firmware citations, the bodies per
  value with shas, the witness, expected fire witnesses and the round301-a51b plan/deciders
* evidence/A51b-pins.txt - all pins, verified body shas, risks
* local (gitignored): build/linux-kbuild/a51b/
* A51 fire analysis / A51 / A49 are the decodes this implements; A28/A30/A32/A34/A37/A39/A41/A43/
  A45/A47/A49 and A51 value-1 were not edited.
