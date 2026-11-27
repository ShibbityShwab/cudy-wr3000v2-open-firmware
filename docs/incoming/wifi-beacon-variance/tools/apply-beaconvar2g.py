#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""apply-beaconvar2g.py - apply the wifi-beacon-variance 2.4 GHz extension to a
clean copy of the pinned beaconfix3 tree (the firepack _basetrees/beaconfix3-build
tree, 105 files, sha-pinned).  HOST-ONLY: writes only inside the given tree; no
device, no network.

The delta (one committed patch, see patches/0001-beaconvar-2g.patch):
  * hi5622_vap_start_g0.c  - the gated single 0x0065 becomes BAND-GENERIC (the
    0x0065 worker is band-symmetric; the band-1-only no-post left the 2.4 GHz
    AP start on the ungated legacy carrier path).  The band-1 RF prerequisites
    G9/G11 and the fresh-band gate G13 stay BAND-1 ONLY (evidence-only for
    band 0); the beacon-state identity gates G2/G3/G4/G16 stay hard both bands.
  * hi5622_band_start.c    - the 0x0242 green_ap (the stock AP-start MAC arm)
    becomes BAND-GENERIC: CA 0x4AF0C is band-symmetric and the vendor posts
    green_ap for both bands; the band-1-only no-post left the 2.4 GHz MAC arm
    to the firmware boot state machine (a boot-timing-dependent path).
  * hi5622_scan.c          - G16 pre uses the BAND-GENERIC publish word
    u32(bandobj+0x1A00) (the probe already reads it; the hardcoded band-1
    u32(0x15FF70) is only the band-1 instance) + a read-only band-arm
    evidence line after the band_start step (the 2.4 boot classifier).

Run:
    python3 apply-beaconvar2g.py <tree>
and then diff -u against the pristine tree to regenerate the patch.
"""
import sys
import os

def replace_once(path, old, new, label):
    with open(path, "r") as f:
        s = f.read()
    n = s.count(old)
    if n != 1:
        raise SystemExit("%s: expected exactly 1 match, found %d" % (label, n))
    s = s.replace(old, new, 1)
    with open(path, "w") as f:
        f.write(s)
    print("patched %-28s %s" % (label, os.path.basename(path)))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: %s <tree>" % sys.argv[0])
    t = sys.argv[1]
    vs = os.path.join(t, "hi5622_vap_start_g0.c")
    bs = os.path.join(t, "hi5622_band_start.c")
    sc = os.path.join(t, "hi5622_scan.c")

    # ---- A1. the plan: post the gated 0x0065 for both bands ----------------
    replace_once(vs,
        "\tout->module = (u8)(module & 0xffu);\n"
        "\t/* Band-1 AP start only: the 0x0065 worker sets the VAP start state that\n"
        "\t * the band-1 resolver CA 0x4AE7C reads; band 0 is a clean no-post. */\n"
        "\tout->post = (vap_start_g0 == HI5622_VAP_START_G0_PARM_MAX && band == 1u);\n",
        "\tout->module = (u8)(module & 0xffu);\n"
        "\t/* wifi-beacon-variance (the 2.4 GHz extension): the 0x0065 worker is\n"
        "\t * band-symmetric - it resolves the band object from u32(ctx+0x4B8) and\n"
        "\t * creates the per-link beacon state at u32(ctx+0x4B0) for band 0 and\n"
        "\t * band 1 alike.  The band-1-only restriction left the 2.4 GHz AP start\n"
        "\t * on the ungated legacy carrier path (one boot-dependent emission: the\n"
        "\t * host never verified that the beacon state existed).  Post the gated\n"
        "\t * 0x0065 for BOTH bands; the G16 pre/post checks bind it to the band. */\n"
        "\tout->post = (vap_start_g0 == HI5622_VAP_START_G0_PARM_MAX);\n",
        "A1 vap_start_g0 plan")

    # ---- A2. the precheck: band-aware gate set -----------------------------
    old_g8_block = (
        "\t/* G8: mctx[0x11] is the band; it must be 5 GHz or the later 5 GHz RF\n"
        "\t * branch CA 0x40684 skips the VAP. */\n"
        "\tif (p->band != HI5622_VAP_START_G0_BAND)\n"
        "\t\treturn -EINVAL;\n"
        "\t/* G9: mctx[0x440] is the module's RF-programme / band-config ENABLE\n"
        "\t * byte, not a busy flag.  CA 0x944DE (the gate of the 5 GHz RF\n"
        "\t * programme CA 0x40684 -> CA 0x101890) requires it == 1; the R4b\n"
        "\t * fire's programmed RF image proves 1 is the normal band-1 state\n"
        "\t * (lane wifi-vap-start-gates, task-212).  0 = the band/config apply\n"
        "\t * never ran and the RF programme is silently skipped. */\n"
        "\tif (p->b440 != HI5622_VAP_START_G0_RF_ENABLED)\n"
        "\t\treturn -EAGAIN;\n"
        "\t/* G10: CA 0x4C3FC's band-id gate (CA 0x581C8) must pass. */\n"
        "\tif (p->d6e != 0u)\n"
        "\t\treturn -EINVAL;\n"
        "\t/* G11: bandobj+0xEC8 is the band-up/enable byte; CA 0x944DE\n"
        "\t * requires it == 1 (1 = band up = normal; 0 = the RF programme and\n"
        "\t * the 0x0242 resolver's band gate would both fail closed). */\n"
        "\tif (p->ec8 != HI5622_VAP_START_G0_BAND_UP)\n"
        "\t\treturn -EAGAIN;\n"
        "\t/* G13: a fresh band run-state: no armed request, no start marker, and\n"
        "\t * state[4] still unset (0) or empty (0xFF). */\n"
        "\tif (p->state0 != 0u || p->state1 != 0u ||\n"
        "\t    (p->state4 != 0x00u && p->state4 != HI5622_VAP_START_G0_STATE_NO_VAP))\n"
        "\t\treturn -EBUSY;\n"
    )
    new_g8_block = (
        "\t/* G8: mctx[0x11] is the band; it must match the plan's band.  The\n"
        "\t * 5 GHz RF branch CA 0x40684 only exists for band 1, so the band-1\n"
        "\t * RF prerequisites G9/G11 and the fresh-band run-state G13 are\n"
        "\t * BAND-1 ONLY: for band 0 (the firmware's working 2.4 GHz band) the\n"
        "\t * RF is boot-programmed and the band state is normally already\n"
        "\t * running, so refusing on those three would refuse a healthy 2.4\n"
        "\t * start.  They stay in the dmesg as evidence.  The beacon-state\n"
        "\t * identity gates (G2/G3/G4/G16) stay HARD for both bands - they are\n"
        "\t * what the 0x0065 build actually depends on. */\n"
        "\tif (p->band > 1u)\n"
        "\t\treturn -EINVAL;\n"
        "\tif (p->band == HI5622_VAP_START_G0_BAND) {\n"
        "\t\t/* G9: mctx[0x440] is the module's RF-programme / band-config\n"
        "\t\t * ENABLE byte, not a busy flag.  CA 0x944DE (the gate of the\n"
        "\t\t * 5 GHz RF programme CA 0x40684 -> CA 0x101890) requires it\n"
        "\t\t * == 1; the R4b fire's programmed RF image proves 1 is the\n"
        "\t\t * normal band-1 state. */\n"
        "\t\tif (p->b440 != HI5622_VAP_START_G0_RF_ENABLED)\n"
        "\t\t\treturn -EAGAIN;\n"
        "\t\t/* G11: bandobj+0xEC8 is the band-up/enable byte (1 = normal). */\n"
        "\t\tif (p->ec8 != HI5622_VAP_START_G0_BAND_UP)\n"
        "\t\t\treturn -EAGAIN;\n"
        "\t\t/* G13: a fresh band run-state (no start marker, state[4]\n"
        "\t\t * unset/empty). */\n"
        "\t\tif (p->state0 != 0u || p->state1 != 0u ||\n"
        "\t\t    (p->state4 != 0x00u &&\n"
        "\t\t     p->state4 != HI5622_VAP_START_G0_STATE_NO_VAP))\n"
        "\t\t\treturn -EBUSY;\n"
        "\t}\n"
        "\t/* G10: CA 0x4C3FC's band-id gate (CA 0x581C8) must pass (both bands). */\n"
        "\tif (p->d6e != 0u)\n"
        "\t\treturn -EINVAL;\n"
    )
    replace_once(vs, old_g8_block, new_g8_block, "A2 precheck gates")

    # ---- A3. the verdict strings ------------------------------------------
    replace_once(vs,
        "\tif (p->band != HI5622_VAP_START_G0_BAND)\n"
        "\t\treturn \"G8: mctx[0x11] is not 1 (5 GHz) - no frame posted\";\n",
        "\tif (p->band > 1u)\n"
        "\t\treturn \"G8: mctx[0x11] is not a valid band (0/1) - no frame posted\";\n",
        "A3a verdict G8")
    replace_once(vs,
        "\tif (p->b440 != HI5622_VAP_START_G0_RF_ENABLED)\n"
        "\t\treturn \"G9: mctx[0x440] RF-enable flag is ZERO - the CA 0x944DE/0x101890 RF programme would be skipped (the 0x0124 ap_chan must set it); no frame posted\";\n"
        "\tif (p->d6e != 0u)\n",
        "\tif (p->band == HI5622_VAP_START_G0_BAND &&\n"
        "\t    p->b440 != HI5622_VAP_START_G0_RF_ENABLED)\n"
        "\t\treturn \"G9: mctx[0x440] RF-enable flag is ZERO (band-1 gate) - the CA 0x944DE/0x101890 RF programme would be skipped; no frame posted\";\n"
        "\tif (p->d6e != 0u)\n",
        "A3b verdict G9")
    replace_once(vs,
        "\tif (p->ec8 != HI5622_VAP_START_G0_BAND_UP)\n"
        "\t\treturn \"G11: bandobj+0xEC8 band-up flag is ZERO - the band is not up and the RF programme would be skipped; no frame posted\";\n"
        "\tif (p->state0 != 0u || p->state1 != 0u ||\n"
        "\t    (p->state4 != 0x00u && p->state4 != HI5622_VAP_START_G0_STATE_NO_VAP))\n"
        "\t\treturn \"G13: the band run-state is not fresh (state[0]/state[1] nonzero or state[4] out of {0x00,0xFF}) - no frame posted\";\n"
        "\treturn \"the G1..G13 gates are open (G9/G11 = the RF-programme enable/band-up flags, 1 = normal); G6 (helper object) and G14 (per-link branch) are non-gating observations\";\n",
        "\tif (p->band == HI5622_VAP_START_G0_BAND &&\n"
        "\t    p->ec8 != HI5622_VAP_START_G0_BAND_UP)\n"
        "\t\treturn \"G11: bandobj+0xEC8 band-up flag is ZERO (band-1 gate) - the band is not up and the RF programme would be skipped; no frame posted\";\n"
        "\tif (p->band == HI5622_VAP_START_G0_BAND &&\n"
        "\t    (p->state0 != 0u || p->state1 != 0u ||\n"
        "\t     (p->state4 != 0x00u &&\n"
        "\t      p->state4 != HI5622_VAP_START_G0_STATE_NO_VAP)))\n"
        "\t\treturn \"G13: the band run-state is not fresh (band-1 gate: state[0]/state[1] nonzero or state[4] out of {0x00,0xFF}) - no frame posted\";\n"
        "\treturn \"the band-2g/1a gates are open (G9/G11/G13 are band-1 preconditions; for band 0 they are evidence-only); G6 (helper object) and G14 (per-link branch) are non-gating observations\";\n",
        "A3c verdict G11/G13")

    # ---- B1. the 0x0242 green_ap plan: both bands --------------------------
    replace_once(bs,
        "\tout->module = (u8)(module & 0xffu);\n"
        "\t/* Band-1 AP start only: CA 0x4AF0C's band-1 branch owns the\n"
        "\t * 0x4010C220 arm bits; the band-0 branch has its own start path. */\n"
        "\tout->post = (band_start == HI5622_BAND_START_PARM_MAX && band == 1u);\n",
        "\tout->module = (u8)(module & 0xffu);\n"
        "\t/* wifi-beacon-variance (the 2.4 GHz extension): CA 0x4AF0C is\n"
        "\t * band-symmetric - it selects the band by u8(perlink+0x11D) and arms\n"
        "\t * the band-0 set (0x40110500 / 0x40108214 |= 0xF / 0x4011080C |= 1 /\n"
        "\t * 0x40101220 |= 2) or the band-1 set (0x40114500 / 0x4010C220 |=\n"
        "\t * 0x1029 / 0x4011480C |= 1 / 0x40101220 |= 1).  The stock WAL\n"
        "\t * green_ap (0x0242) is the AP-start MAC arm for BOTH bands; the\n"
        "\t * band-1-only no-post left the 2.4 GHz MAC arm to the firmware\n"
        "\t * boot state machine - a boot-timing-dependent path (the observed\n"
        "\t * 2.4 GHz beacon variance).  Post the 0x0242 for both bands. */\n"
        "\tout->post = (band_start == HI5622_BAND_START_PARM_MAX);\n",
        "B1 band_start plan")

    # ---- C1. G16 pre uses the band-generic publish word -------------------
    replace_once(sc,
        "\t\t\t\tvg16 = hi5622_vap_start_g0_g16_precheck(\n"
        "\t\t\t\t\t\tvgprobe.b4b0, vgprobe.pub1,\n"
        "\t\t\t\t\t\tvgprobe.plink6c6);\n",
        "\t\t\t\tvg16 = hi5622_vap_start_g0_g16_precheck(\n"
        "\t\t\t\t\t\tvgprobe.b4b0,\n"
        "\t\t\t\t\t\t/* band-generic publish word u32(bandobj+0x1A00):\n"
        "\t\t\t\t\t\t * band 0 = 0x15E408, band 1 = 0x15FF70. */\n"
        "\t\t\t\t\t\tvgprobe.published,\n"
        "\t\t\t\t\t\tvgprobe.plink6c6);\n",
        "C1 G16 pre band-generic")

    # ---- C2. the G16 dmesg: pub (not pub1) + the band-generic text --------
    with open(sc) as f:
        _s = f.read()
    assert _s.count("pub1=0x%08x plink6c6=%u") == 2, "C2a: expected 2 matches"
    with open(sc, "w") as f:
        f.write(_s.replace("pub1=0x%08x plink6c6=%u",
                           "pub=0x%08x plink6c6=%u"))
    print("patched C2a G16 dmesg label (both lines)")
    with open(sc) as f:
        _s = f.read()
    assert _s.count("vgprobe.b4b0, vgprobe.pub1,") == 2, "C2b: expected 2 matches"
    with open(sc, "w") as f:
        f.write(_s.replace("vgprobe.b4b0, vgprobe.pub1,",
                           "vgprobe.b4b0, vgprobe.published,"))
    print("patched C2b G16 dmesg value (both lines)")
    replace_once(sc, "equal u32(0x15FF70)",
        "equal u32(bandobj+0x1A00)", "C2c G16 refuse text")

    # ---- C3. the else-branch text (the plan step is off, not a band) ------
    replace_once(sc,
        "\t\t\t\t\t \"cfg80211: vap_start_g0: band %u is not band 1 - clean no-post (the 0x0065 step is a band-1 repair)\\n\",\n"
        "\t\t\t\t\t (unsigned)p->band);\n",
        "\t\t\t\t\t \"cfg80211: vap_start_g0: the gated 0x0065 step is OFF (vap_start_g0=0) - the legacy carrier ap_vap_start remains the single 0x0065 (no G16 verification on this boot)\\n\");\n",
        "C3 no-post text")

    # ---- C4. the band-arm evidence helper (the 2.4 boot classifier) --------
    anchor = (
        "static int hi5622_scan_fill_ap_start(struct hi5622_scan *s,\n"
        "\t\t\t\t     const struct cfg80211_ap_settings *set,\n"
        "\t\t\t\t     struct hi5622_ap_start_params *p)\n"
    )
    helper = (
        "/* wifi-beacon-variance: READ-ONLY band-arm evidence for the 2.4 GHz boot\n"
        " * classifier.  The 2.4 GHz beacon variance is a boot-state question: the\n"
        " * same plan/load line beacons on some boots and not on others.  These are\n"
        " * the per-band emission words the committed fires read (band-1) plus the\n"
        " * band-0 set no committed fire has read: the band-0 MAC enable\n"
        " * 0x40108214 (expect 0xF after CA 0x4AF0C), the band-0 MAC-start bit\n"
        " * 0x4011080C bit0, the band-0 TRX config word 0x4010820C (the PHY config\n"
        " * CA 0x9F628 writer), the reset-pulse readbacks 0x4011051C/20 (0xFF), the\n"
        " * run word 0x40101220 (bit1 = band0) and the suspend word 0x40101208.\n"
        " * All reads go through the range-checked region-3 helper; no probe, no\n"
        " * write, no frame.  Values are printed for the Lead's capture. */\n"
        "static void hi5622_scan_band_arm_evidence(struct hi5622_pci *ctx,\n"
        "\t\t\t\t\t  struct device *dev,\n"
        "\t\t\t\t\t  unsigned int band)\n"
        "{\n"
        "\tu32 b0_en, b0_start, b0_trx, b0_self, b0_pulse_lo, b0_pulse_hi;\n"
        "\tu32 b1_en, b1_mode, b1_trx, b1_start;\n"
        "\tu32 run, susp;\n"
        "\n"
        "\tif (!ctx || !dev || !ctx->windows_programmed)\n"
        "\t\treturn;\n"
        "\tb0_en = hi5622_reg_read_ca(ctx, 0x40108214u);\n"
        "\tb0_start = hi5622_reg_read_ca(ctx, 0x4011080Cu);\n"
        "\tb0_trx = hi5622_reg_read_ca(ctx, 0x4010820Cu);\n"
        "\tb0_self = hi5622_reg_read_ca(ctx, 0x40108228u);\n"
        "\tb0_pulse_lo = hi5622_reg_read_ca(ctx, 0x4011051Cu);\n"
        "\tb0_pulse_hi = hi5622_reg_read_ca(ctx, 0x40110520u);\n"
        "\tb1_en = hi5622_reg_read_ca(ctx, 0x4010C220u);\n"
        "\tb1_mode = hi5622_reg_read_ca(ctx, 0x40114548u);\n"
        "\tb1_trx = hi5622_reg_read_ca(ctx, 0x4010E150u);\n"
        "\tb1_start = hi5622_reg_read_ca(ctx, 0x4011480Cu);\n"
        "\trun = hi5622_reg_read_ca(ctx, 0x40101220u);\n"
        "\tsusp = hi5622_reg_read_ca(ctx, 0x40101208u);\n"
        "\tdev_info(dev,\n"
        "\t\t \"cfg80211: start_ap band arm evidence (band=%u): run 0x40101220=0x%08x susp 0x40101208=0x%08x | band0: en 0x40108214=0x%08x start 0x4011080C=0x%08x trx 0x4010820C=0x%08x self 0x40108228=0x%08x pulse 0x4011051C/20=0x%08x/0x%08x | band1: en 0x4010C220=0x%08x mode 0x40114548=0x%08x trx 0x4010E150=0x%08x start 0x4011480C=0x%08x (band0: en bit0-3 = the CA 0x4AF0C arm, expect 0xF; start bit0 = 1; trx word = the CA 0x9F628 PHY config; run bit1 = the band0 resume)\\n\",\n"
        "\t\t band, run, susp,\n"
        "\t\t b0_en, b0_start, b0_trx, b0_self, b0_pulse_lo, b0_pulse_hi,\n"
        "\t\t b1_en, b1_mode, b1_trx, b1_start);\n"
        "}\n"
        "\n"
    )
    replace_once(sc, anchor, helper + anchor, "C4 arm evidence helper")

    # ---- C5. call the classifier after the 0x0242 step --------------------
    call_anchor = (
        "\t\t/* R5 phase B: a carrier-owned trailing VAP-start frame (the WAL\n"
        "\t\t * g2 sequence index 3) follows the 0x0242 band start; on the g0\n"
    )
    call_new = (
        "\t\t/* wifi-beacon-variance: the 2.4 GHz boot classifier - the band-arm\n"
        "\t\t * words in the same boot as the start_ap verdict. */\n"
        "\t\thi5622_scan_band_arm_evidence(c->ctx, wdev_dev,\n"
        "\t\t\t\t\t      (unsigned int)p->band);\n"
        "\t\t/* R5 phase B: a carrier-owned trailing VAP-start frame (the WAL\n"
        "\t\t * g2 sequence index 3) follows the 0x0242 band start; on the g0\n"
    )
    replace_once(sc, call_anchor, call_new, "C5 arm evidence call")

    # ---- D1. the plan struct carries the band (the frame body byte) ------
    hs = os.path.join(t, "hi5622_vap_start_g0.h")
    replace_once(hs,
        "struct hi5622_vap_start_g0_plan {\n"
        "\tbool\tpost;\t/* true = build + post the frame */\n"
        "\tu8\tmodule;\t/* field B = the AP-start module/context index */\n"
        "};\n",
        "struct hi5622_vap_start_g0_plan {\n"
        "\tbool\tpost;\t/* true = build + post the frame */\n"
        "\tu8\tmodule;\t/* field B = the AP-start module/context index */\n"
        "\tu8\tband;\t/* body[2] = the band the 0x0065 worker writes to\n"
        "\t\t\t * mctx+0x11 (0 = 2.4 GHz, 1 = 5 GHz) */\n"
        "};\n",
        "D1 plan struct band")

    # ---- D2. the plan sets it ----------------------------------------------
    replace_once(vs,
        "\tout->module = (u8)(module & 0xffu);\n"
        "\t/* wifi-beacon-variance (the 2.4 GHz extension): the 0x0065 worker is\n",
        "\tout->module = (u8)(module & 0xffu);\n"
        "\tout->band = (u8)(band & 0xffu);\n"
        "\t/* wifi-beacon-variance (the 2.4 GHz extension): the 0x0065 worker is\n",
        "D2 plan sets band")

    # ---- D3. the builder writes the plan's band (was a fixed 1) -----------
    replace_once(vs,
        "\t/* body {00,01,01,00,00,00,00,00,00,00,00,00}: the stock emitter's\n"
        "\t * arg/state/band/field/word map (header comment). */\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 0u] = (u8)HI5622_VAP_START_G0_ARG;\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 1u] = (u8)HI5622_VAP_START_G0_STATE;\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 2u] = (u8)HI5622_VAP_START_G0_BAND;\n",
        "\t/* body {arg, state, band, field, word}: the stock emitter's\n"
        "\t * arg/state/band/field/word map (header comment).  wifi-beacon-\n"
        "\t * variance: body[2] is the PLAN'S band (the 0x0065 worker stores\n"
        "\t * it into mctx+0x11); the layout was fixed to band 1 while the step\n"
        "\t * was band-1 only, which would have clobbered mctx[0x11] on a 2.4 GHz\n"
        "\t * start. */\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 0u] = (u8)HI5622_VAP_START_G0_ARG;\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 1u] = (u8)HI5622_VAP_START_G0_STATE;\n"
        "\tb[HI5622_VAP_START_G0_BODY_OFF + 2u] = plan->band;\n",
        "D3 builder band")

    # ---- E1. the posted-frame dmesg prints the real band (body[2]) --------
    replace_once(sc,
        "\t\t\t\t\t\t \"cfg80211: start_ap beacon_static frame %u/%u 'vap_start_g0' posted (%zu B, g0 id1 key 0x0065, field B=%u, body {00,01,01,00,00,00,00,00,00,00,00,00}) - after the 0x0124 channel post (mctx[0x10..0x13] stored) and the AP config frames (R5), before the 0x0242 band start\\n\",\n"
        "\t\t\t\t\t\t posted, plan_n, len,\n"
        "\t\t\t\t\t\t (unsigned)vgp.module);\n",
        "\t\t\t\t\t\t \"cfg80211: start_ap beacon_static frame %u/%u 'vap_start_g0' posted (%zu B, g0 id1 key 0x0065, field B=%u, body {00,01,%02x,00,00,00,00,00,00,00,00,00} (body[2] = the band)) - after the 0x0124 channel post (mctx[0x10..0x13] stored) and the AP config frames (R5), before the 0x0242 band start\\n\",\n"
        "\t\t\t\t\t\t posted, plan_n, len,\n"
        "\t\t\t\t\t\t (unsigned)vgp.module, (unsigned)vgp.band);\n",
        "E1 posted-frame band text")

    # ---- F1. the header's plan contract comment (2.4 now posts) ----------
    replace_once(hs,
        "/* Fill *out with the VAP-start decision.\n"
        " *  - 0 on success.  post = true only for vap_start_g0 == 1 on a band-1 AP\n"
        " *    with the beacon_static vendor order enabled;\n",
        "/* Fill *out with the VAP-start decision.\n"
        " *  - 0 on success.  post = true for vap_start_g0 == 1 on a band-0 or\n"
        " *    band-1 AP with the beacon_static vendor order enabled (wifi-\n"
        " *    beacon-variance: the 0x0065 worker is band-symmetric; the step\n"
        " *    was band-1 only before the 2.4 GHz extension);\n",
        "F1 plan contract comment")
    replace_once(hs,
        " * band == 0 with a valid parameter is a clean no-post: the 0x0065 VAP start\n"
        " * exists only for the 5 GHz band-1 VAP this lane repairs (the 2.4 GHz path\n"
        " * does not need the 0x4AE7C resolver). */\n",
        " * The body[2] byte of the built frame is the PLAN'S band (0 = 2.4 GHz,\n"
        " * 1 = 5 GHz); the worker stores it into mctx+0x11. */\n",
        "F1b plan contract comment")

    # =====================================================================
    # H. the C2 ctx-create double-bind fix (found by the first fire block:
    #    the boot ladder's h2d_ctx_create is itself a key-0x0064 frame; with
    #    its hardcoded band selector 0 it binds/append the 2.4 GHz band VAP
    #    list, so the AP start's VAP add makes count=2 and the firmware
    #    resolver CA 0x4AE7C (count==1) + G2 refuse.  A new fail-closed
    #    parameter selects the C2 band so a 2.4 GHz fire keeps its band list
    #    empty for the single gated VAP add.
    # =====================================================================
    hs = os.path.join(t, "h2d_send_logic.h")
    hs2 = os.path.join(t, "h2d_send.h")
    sc2 = os.path.join(t, "h2d_send.c")
    lc = os.path.join(t, "h2d_send_logic.c")

    # ---- H1. the band-offset define + the setter declaration --------------
    replace_once(hs,
        "#define H2D_CTX_MAX_MODULE\t0x12u\t/* module table index bound */\n",
        "#define H2D_CTX_MAX_MODULE\t0x12u\t/* module table index bound */\n"
        "/* wifi-beacon-variance: the create-helper byte that is ALSO the band\n"
        " * selector the key-0x0064 worker feeds to CA 0xA4FC8 (band-object\n"
        " * resolve at CA 0x44B6C) before binding the module and appending it to\n"
        " * that band object's VAP list (CA 0x44BF8-0x44C32).  0 = the 2.4 GHz\n"
        " * band object, 1 = 5 GHz; values > 1 are rejected by CA 0xA4FC8. */\n"
        "#define H2D_CTX_BAND_OFF\t0x12u\n",
        "H1 ctx band offset")
    replace_once(hs,
        "int h2d_build_ctx_create(struct h2d_frame *f, u8 dst, u8 ctx_type, u8 vap,\n"
        "\t\t\t u8 user, enum h2d_err *err);\n",
        "int h2d_build_ctx_create(struct h2d_frame *f, u8 dst, u8 ctx_type, u8 vap,\n"
        "\t\t\t u8 user, enum h2d_err *err);\n"
        "\n"
        "/* wifi-beacon-variance: select the band object the C2 context-create\n"
        " * frame's key-0x0064 worker binds/appends its module to (body byte\n"
        " * 0x12 -> CA 0xA4FC8).  0 = 2.4 GHz band object (historic default),\n"
        " * 1 = 5 GHz.  The worker appends the created module index to that\n"
        " * band's VAP list; with the 2.4 GHz band the C2 is the FIRST key-0x0064\n"
        " * frame, so the AP start's single VAP add would leave count=2 - which\n"
        " * the firmware band-VAP resolver CA 0x4AE7C (count must be 1) and the\n"
        " * driver G2 gate both refuse.  Returns 0, or -EINVAL for band > 1. */\n"
        "int h2d_ctx_set_band(u8 band);\n",
        "H2 ctx setter decl")

    # ---- H2. the setter + the builder override ----------------------------
    replace_once(lc,
        " * data[0x11]/[0x12] = 0 (helper flag reads). */\n",
        " * data[0x11] = helper flag; data[0x12] = the BAND selector the\n"
        " * key-0x0064 worker feeds to CA 0xA4FC8 (overwritten per build from\n"
        " * h2d_ctx_band; 0 = the 2.4 GHz band object). */\n",
        "H3a ctx data comment")
    replace_once(lc,
        "static const u8 h2d_ctx_tail[4] = { 0xff, 0xff, 0xff, 0xff };\n",
        "/* wifi-beacon-variance: the C2 context-create's band selector (body\n"
        " * byte 0x12).  The key-0x0064 worker (CA 0x449E4) resolves the band\n"
        " * object from this byte (CA 0x44B6C -> CA 0xA4FC8), binds the created\n"
        " * module to it and APPENDS the module index to that band object's VAP\n"
        " * list (CA 0x44C24: count+1, CA 0x44C28: bandobj[count] = body[4]).\n"
        " * The bench ladder's C2 create is the first key-0x0064 frame, so with\n"
        " * band 0 it pre-populates the 2.4 GHz list (entry 4) and the AP\n"
        " * start's VAP add leaves count=2, which the firmware band-VAP resolver\n"
        " * CA 0x4AE7C (count must be exactly 1) and the driver G2 gate both\n"
        " * refuse.  Selecting band 1 keeps the 2.4 GHz list empty for the\n"
        " * gated AP start (the SAME worker still creates the C2 module context\n"
        " * and its VAP record, so the TXQ-sync precondition is unchanged). */\n"
        "static u8 h2d_ctx_band;\n"
        "\n"
        "int h2d_ctx_set_band(u8 band)\n"
        "{\n"
        "\tif (band > 1u)\n"
        "\t\treturn -EINVAL;\n"
        "\th2d_ctx_band = band;\n"
        "\treturn 0;\n"
        "}\n"
        "\n"
        "static const u8 h2d_ctx_tail[4] = { 0xff, 0xff, 0xff, 0xff };\n",
        "H3b ctx band setter")
    replace_once(lc,
        "\tmemcpy(data, h2d_ctx_data, sizeof(data));\n"
        "\tdata[0] = ctx_type;\n"
        "\tdata[1] = vap;\n"
        "\tdata[4] = user;\n",
        "\tmemcpy(data, h2d_ctx_data, sizeof(data));\n"
        "\tdata[0] = ctx_type;\n"
        "\tdata[1] = vap;\n"
        "\tdata[4] = user;\n"
        "\t/* wifi-beacon-variance: the worker's band-object resolve (CA 0x44B6C)\n"
        "\t * and VAP-list append (CA 0x44BF8-0x44C32) consume this byte. */\n"
        "\tdata[H2D_CTX_BAND_OFF] = h2d_ctx_band;\n",
        "H4 ctx builder band")

    # ---- H3. the module parameter + the store wiring ----------------------
    replace_once(sc2,
        "MODULE_PARM_DESC(h2d_send_budget,\n"
        "\t\t \"post-ready H2D frames per module load: 0=negative control, N=frames (default 4), max 8\");\n",
        "MODULE_PARM_DESC(h2d_send_budget,\n"
        "\t\t \"post-ready H2D frames per module load: 0=negative control, N=frames (default 4), max 8\");\n"
        "\n"
        "/* wifi-beacon-variance: the band object the C2 context-create frame\n"
        " * binds its module to (key-0x0064 worker CA 0x449E4 -> CA 0xA4FC8).\n"
        " * The worker appends the created module to that band object's VAP\n"
        " * list; the 2.4 GHz AP start needs the 2.4 GHz list EMPTY before its\n"
        " * single VAP add (the firmware band-VAP resolver CA 0x4AE7C requires\n"
        " * exactly one entry).  Default 0 keeps the historic behaviour (the C2\n"
        " * binds 2.4 GHz); a 2.4 GHz AP fire sets 1 so the C2 binds the 5 GHz\n"
        " * band object instead.  Values > 1 are refused before any frame. */\n"
        "unsigned int hi5622_h2d_ctx_band;\n"
        "module_param_named(ctx_create_band, hi5622_h2d_ctx_band, uint, 0444);\n"
        "MODULE_PARM_DESC(ctx_create_band,\n"
        "\t\t \"C2 context-create band selector: 0=2.4 GHz band object (historic), 1=5 GHz band object (leaves the 2.4 GHz VAP list to the gated AP start)\");\n",
        "H5 ctx_create_band param")
    replace_once(sc2,
        '\telse\n\t\treturn -EINVAL;\n\tret = h2d_post(ctx, msg, 0u, 0u, NULL, 0u);\n\treturn ret ? ret : (ssize_t)count;\n}\nstatic DEVICE_ATTR_WO(h2d_ctx_create);\n',
        '\telse\n\t\treturn -EINVAL;\n\t/* wifi-beacon-variance: select the band object the create binds\n\t * (see ctx_create_band); refuse an out-of-range setting before any\n\t * frame is built. */\n\tif (hi5622_h2d_ctx_band > 1u) {\n\t\tdev_warn(dev, "H2D ctx_create: ctx_create_band=%u is not 0/1 - no frame sent\\n",\n\t\t\t hi5622_h2d_ctx_band);\n\t\treturn -EINVAL;\n\t}\n\tif (h2d_ctx_set_band((u8)hi5622_h2d_ctx_band) != 0)\n\t\treturn -EINVAL;\n\tret = h2d_post(ctx, msg, 0u, 0u, NULL, 0u);\n\treturn ret ? ret : (ssize_t)count;\n}\nstatic DEVICE_ATTR_WO(h2d_ctx_create);\n',
        "H6 ctx store band wiring")

    print("apply-beaconvar2g: all 22 hunks applied")


if __name__ == "__main__":
    main()
