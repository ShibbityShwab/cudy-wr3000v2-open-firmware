/* SPDX-License-Identifier: GPL-2.0 */
/*
 * beaconvar2g_gates_selftest.c - lane wifi-beacon-variance host selftest for
 * the 2.4 GHz extension decisions (device-free).
 *
 * ORIGINAL clean-room test code.  Compiles the REAL patched models
 * (hi5622_vap_start_g0.c + hi5622_band_start.c of the beaconvar2g tree) with
 * a plain C99 host compiler - no kernel, no device, no firmware.
 *
 * Asserted here:
 *   - the plan now posts the gated 0x0065 (vap_start_g0) for BOTH bands, and
 *     the 0x0242 green_ap (band_start) for BOTH bands, while the fail-closed
 *     parameter rules (beacon_static required, >1 refused) are unchanged;
 *   - the frame body[2] carries the PLAN'S band (0 or 1), so a 2.4 GHz start
 *     never clobbers mctx[0x11] with a hardcoded band 1;
 *   - the band-0 precheck is band-1-gate tolerant (G9/G11/G13 = evidence-only
 *     for band 0) while the beacon-state identity gates (G2/G3/G4/G5/G7/G8/
 *     G10/G16) stay hard;
 *   - G16 pre compares the per-link against the BAND-GENERIC publish word
 *     u32(bandobj+0x1A00) (the two band instances 0x15E408 / 0x15FF70);
 *   - the single-post rule keeps the trailing ap_vap_start skipped whenever
 *     the plan posted the 0x0065 (both bands).
 *
 * Build/run (the KAT does this):
 *   cc -std=c99 -I<tree> beaconvar2g_gates_selftest.c \
 *      <tree>/hi5622_vap_start_g0.c <tree>/hi5622_band_start.c \
 *      <tree>/h2d_send_logic.c <tree>/h2d_frames.c -o test
 */
#include <stdio.h>
#include <string.h>

/* h2d_send_logic.h first: it pulls the portable type set (incl. s16)
 * through h2d_frames.h before the lane headers' own guard. */
#include "h2d_send_logic.h"
#include "hi5622_vap_start_g0.h"
#include "hi5622_band_start.h"

static int checks;
static int failures;

#define CK(cond, ...)							\
	do {								\
		checks++;						\
		if (!(cond)) {						\
			failures++;					\
			printf("FAIL %s:%d: ", __FILE__, __LINE__);	\
			printf(__VA_ARGS__);				\
			printf("\n");					\
		}							\
	} while (0)

/* ---- the band-0 constants the classifier reads ----------------------- */
static void test_constants(void)
{
	CK(HI5622_VAP_START_G0_BODY_OFF == 24u, "body at hdr+24");
	CK(HI5622_VAP_START_G0_WIRE_LEN == 40u, "the 0x0065 wire length 40");
	CK(HI5622_VAP_START_G0_KEY == 0x0065u, "0x0065 key");
	CK(HI5622_VAP_START_G0_STATE == 1u, "body[1] state 1");
	CK(HI5622_VAP_START_G0_FIELD == 0u, "body[3] field 0");
	CK(HI5622_VAP_START_G0_PERLINK_STRIDE == 0xc00u, "the +0xC00 record stride");
	CK(HI5622_BAND_START_KEY == 0x0242u, "0x0242 key");
	CK(HI5622_BAND_START_SUBCMD == 1u, "0x0242 subcmd 1");
	CK(HI5622_BAND_START_ARM_FLAG == 1u, "0x0242 body[2] arm flag 1");
}

/* ---- the plan: both bands post, the parameter rules stay --------------- */
static void test_plans(void)
{
	struct hi5622_vap_start_g0_plan vgp;
	struct hi5622_band_start_plan bsp;

	/* band 0 (2.4 GHz): the gated 0x0065 must now be posted */
	memset(&vgp, 0, sizeof(vgp));
	CK(hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u, &vgp) == 0,
	   "band0 plan: valid");
	CK(vgp.post == true, "band0 plan: the single gated 0x0065 IS posted");
	CK(vgp.band == 0u, "band0 plan: body[2] = 0");
	CK(vgp.module == 0u, "band0 plan: field B = 0");

	/* band 1 keeps its behaviour */
	memset(&vgp, 0, sizeof(vgp));
	CK(hi5622_vap_start_g0_plan(1u, 1u, 1u, 0u, &vgp) == 0,
	   "band1 plan: valid");
	CK(vgp.post == true && vgp.band == 1u, "band1 plan: post, body[2] = 1");

	/* the fail-closed parameter rules are unchanged */
	memset(&vgp, 0, sizeof(vgp));
	CK(hi5622_vap_start_g0_plan(0u, 1u, 0u, 0u, &vgp) == 0 && !vgp.post,
	   "vap_start_g0=0: no post");
	CK(hi5622_vap_start_g0_plan(2u, 1u, 0u, 0u, &vgp) == -EINVAL,
	   "vap_start_g0=2: refused");
	CK(hi5622_vap_start_g0_plan(1u, 0u, 0u, 0u, &vgp) == -EINVAL,
	   "vap_start_g0=1 without beacon_static: refused");
	CK(hi5622_vap_start_g0_plan(1u, 1u, 2u, 0u, &vgp) == -EINVAL,
	   "band 2: refused");

	/* the 0x0242 green_ap: both bands post */
	memset(&bsp, 0, sizeof(bsp));
	CK(hi5622_band_start_plan(1u, 0u, 1u, 0u, 0u, &bsp) == 0,
	   "band0 band_start plan: valid");
	CK(bsp.post == true, "band0 band_start plan: the 0x0242 IS posted");
	CK(bsp.fallback == false, "band0 band_start plan: no fallback");
	memset(&bsp, 0, sizeof(bsp));
	CK(hi5622_band_start_plan(1u, 0u, 1u, 1u, 0u, &bsp) == 0 &&
	   bsp.post == true, "band1 band_start plan: posted");
	CK(hi5622_band_start_plan(1u, 0u, 0u, 0u, 0u, &bsp) == -EINVAL,
	   "band_start=1 without beacon_static: refused");
	CK(hi5622_band_start_plan(0u, 1u, 1u, 0u, 0u, &bsp) == -EINVAL,
	   "fallback without band_start: refused");
}

/* ---- the built frames: the band byte and the green_ap body ------------ */
static void test_frames(void)
{
	struct hi5622_vap_start_g0_plan vgp;
	struct hi5622_band_start_plan bsp;
	u8 wire[HI5622_VAP_START_G0_WIRE_LEN];
	size_t len = 0;
	u16 key, body_len;

	/* the 2.4 GHz 0x0065: body[2] = 0, everything else unchanged */
	memset(&vgp, 0, sizeof(vgp));
	CK(hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u, &vgp) == 0, "plan ok");
	CK(hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &vgp) == 0,
	   "0x0065 build ok");
	CK(len == 40u, "0x0065 wire len 40");
	CK(wire[0] == 0x00u && wire[1] == 0x01u, "hdr group/alloc");
	key = (u16)(wire[HI5622_VAP_START_G0_KEY_OFF] |
		    (wire[HI5622_VAP_START_G0_KEY_OFF + 1u] << 8));
	body_len = (u16)(wire[HI5622_VAP_START_G0_LEN_OFF] |
			 (wire[HI5622_VAP_START_G0_LEN_OFF + 1u] << 8));
	CK(key == 0x0065u, "0x0065 key in the wire image");
	CK(body_len == HI5622_VAP_START_G0_BODY_LEN, "0x0065 body len 12");
	CK(wire[HI5622_VAP_START_G0_BODY_OFF + 1u] == HI5622_VAP_START_G0_STATE,
	   "0x0065 body[1] = state 1");
	CK(wire[HI5622_VAP_START_G0_BODY_OFF + 2u] == 0x00u,
	   "0x0065 body[2] = BAND 0 (the 2.4 GHz fix)");
	CK(wire[HI5622_VAP_START_G0_WIRE_LEN - 1u] == 0xffu,
	   "0x0065 4 x 0xFF tail");

	/* the 2.4 GHz 0x0242: the green_ap body {01,00,01,00,00} */
	memset(&bsp, 0, sizeof(bsp));
	CK(hi5622_band_start_plan(1u, 0u, 1u, 0u, 0u, &bsp) == 0, "bsp ok");
	CK(hi5622_band_start_build(wire, sizeof(wire), &len, &bsp,
				   HI5622_BAND_START_FRAME_PRIMARY) == 0,
	   "0x0242 build ok");
	key = (u16)(wire[HI5622_BAND_START_KEY_OFF] |
		    (wire[HI5622_BAND_START_KEY_OFF + 1u] << 8));
	CK(key == 0x0242u, "0x0242 key in the wire image");
	CK(wire[HI5622_BAND_START_BODY_OFF + 0u] ==
	   HI5622_BAND_START_SUBCMD, "0x0242 body[0] = subcmd 1");
	CK(wire[HI5622_BAND_START_BODY_OFF + 2u] ==
	   HI5622_BAND_START_ARM_FLAG, "0x0242 body[2] = arm flag 1");
}

/* ---- the precheck: band-0 tolerant, identity gates hard ---------------- */
static struct hi5622_vap_start_g0_probe good_probe(void)
{
	struct hi5622_vap_start_g0_probe p;

	memset(&p, 0, sizeof(p));
	p.mctx = 0x00119758u;
	p.type = 2u;
	p.band = 0u;
	p.bandobject = 0x0015ca08u;
	p.state0 = 0u;
	p.state1 = 0u;
	p.state4 = 0xffu;
	p.count = 1u;
	p.entry0 = 0u;
	p.expected_index = 0u;
	p.published = 0x00174bf0u;
	p.d6e = 0u;
	p.ec8 = 1u;
	p.b190 = 0x01010f18u;
	p.b440 = 1u;
	p.b4ac = 0x010067a8u;
	p.b4b0 = 0x00174bf0u;
	p.pub1 = 0x00174bf0u;
	p.plink6c6 = 0u;
	return p;
}

static void test_precheck(void)
{
	struct hi5622_vap_start_g0_probe p = good_probe();

	/* band 0 with the band-1 RF prerequisites absent: still accepted */
	p.b440 = 0u;
	p.ec8 = 0u;
	p.state0 = 0x01u;
	p.state1 = 3u;		/* the working 2.4 band is normally running */
	CK(hi5622_vap_start_g0_precheck(&p) == 0,
	   "band0 precheck: G9/G11/G13 are evidence-only for band 0");

	/* the hard gates still refuse */
	p = good_probe();
	p.b190 = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EFAULT, "G5 zero VAP faults");
	p = good_probe();
	p.published = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EAGAIN,
	   "G4 zero publish word refuses the bind");
	p = good_probe();
	p.count = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == -ENOENT, "G2 count != 1 refuses");
	p = good_probe();
	p.entry0 = 1u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EEXIST, "G3 index drift refuses");
	p = good_probe();
	p.type = 1u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EPROTO, "G7 non-AP type refuses");
	p = good_probe();
	p.band = 2u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EINVAL, "G8 bad band refuses");
	p = good_probe();
	p.d6e = 1u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EINVAL, "G10 d6e refuses");

	/* band 1: the RF prerequisites stay hard */
	p = good_probe();
	p.band = 1u;
	p.bandobject = 0x0015e570u;
	p.published = 0x00175a18u;
	p.b4b0 = 0x00175a18u;
	p.ec8 = 1u;
	p.b440 = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EAGAIN,
	   "band1 G9 (RF enable) still hard");
	p = good_probe();
	p.band = 1u;
	p.bandobject = 0x0015e570u;
	p.published = 0x00175a18u;
	p.b4b0 = 0x00175a18u;
	p.ec8 = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EAGAIN,
	   "band1 G11 (band up) still hard");
	p = good_probe();
	p.band = 1u;
	p.bandobject = 0x0015e570u;
	p.published = 0x00175a18u;
	p.b4b0 = 0x00175a18u;
	p.state1 = 2u;
	CK(hi5622_vap_start_g0_precheck(&p) == -EBUSY,
	   "band1 G13 (fresh run-state) still hard");
	p = good_probe();
	p.band = 1u;
	p.bandobject = 0x0015e570u;
	p.published = 0x00175a18u;
	p.b4b0 = 0x00175a18u;
	CK(hi5622_vap_start_g0_precheck(&p) == 0, "band1 fresh probe passes");
}

/* ---- G16 pre on the band-generic publish word ------------------------- */
static void test_g16(void)
{
	/* band 0 instance: per-link == u32(bandobj+0x1A00) = 0x174BF0 */
	CK(hi5622_vap_start_g0_g16_precheck(0x00174bf0u, 0x00174bf0u, 0u) == 0,
	   "G16 pass: band0 per-link == published, fresh 6C6");
	/* band 1 instance: 0x175A18 */
	CK(hi5622_vap_start_g0_g16_precheck(0x00175a18u, 0x00175a18u, 0u) == 0,
	   "G16 pass: band1 per-link == published");
	CK(hi5622_vap_start_g0_g16_precheck(0u, 0x00174bf0u, 0u) == -EIO,
	   "G16 refuse: per-link absent");
	CK(hi5622_vap_start_g0_g16_precheck(0x00174bf0u, 0u, 0u) == -EIO,
	   "G16 refuse: publish word zero (the boot bind did not run)");
	CK(hi5622_vap_start_g0_g16_precheck(0x00174bf0u, 0x00175a18u, 0u) == -EIO,
	   "G16 refuse: repoint (the two bands' publish words differ)");
	CK(hi5622_vap_start_g0_g16_precheck(0x00174bf0u, 0x00174bf0u, 1u) == -EIO,
	   "G16 refuse: stale beacon state 6C6=1");
}

/* ---- G16 post + G17: the 2.4 beacon-state identity --------------------- */
static void test_g16_post(void)
{
	struct hi5622_vap_start_g0_post p;

	memset(&p, 0, sizeof(p));
	p.perlink = 0x00174bf0u;
	p.b6b8 = 0x001752a8u;
	p.b6c0 = 0x00177770u;
	p.b6c4 = 16u;
	p.b6c6 = 1u;
	p.p4a0 = 0x0104fd90u;
	p.p49c = 0x0104fea8u;
	p.p4a6 = 0x163u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == 0,
	   "G16 post pass: the beacon state landed at the band-0 record");
	CK(strstr(hi5622_vap_start_g0_g17_verdict(&p), "published") != NULL,
	   "G17: the template is published");
	p.b6c6 = 0u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: no beacon state");
}

/* ---- the C2 context-create frame: the band selector (the first-fire fix) -
 * The boot ladder's h2d_ctx_create is itself a key-0x0064 frame; its band
 * byte (body[0x12]) makes the worker bind/append the created module to that
 * band object's VAP list.  The fire fix selects band 1 for a 2.4 GHz start so
 * the 2.4 GHz list is left to the AP start's single VAP add. */
static void test_c2_frame(void)
{
	struct h2d_frame f;
	u8 wire[96], ref[96];
	u32 total = 0u;
	enum h2d_err err = H2D_OK;
	int i;

	CK(h2d_ctx_set_band(2u) == -EINVAL, "C2 band > 1 refused");
	CK(h2d_ctx_set_band(0u) == 0, "C2 band 0 selected");
	CK(h2d_msg_build(H2D_MSG_CTX_CREATE_T1, 0u, 0u, NULL, &f, wire,
			 sizeof(wire), &total, &err) == 0, "C2 T1 wire build");
	CK(total == H2D_CTX_TOTAL, "C2 wire total 0x30");
	CK(wire[20] == 0x64u && wire[21] == 0x00u, "C2 key 0x0064");
	CK(wire[24] == 1u, "C2 data[0] = the ladder's type 1");
	CK(wire[24 + 1] == 4u, "C2 data[1] = vap 4");
	CK(wire[24 + 4] == 4u, "C2 data[4] = user/module 4");
	CK(wire[24 + H2D_CTX_BAND_OFF] == 0x00u,
	   "C2 historical band: data[0x12] = 0 (2.4 GHz band object)");
	memcpy(ref, wire, sizeof(ref));
	CK(h2d_ctx_set_band(1u) == 0, "C2 band 1 selected");
	CK(h2d_msg_build(H2D_MSG_CTX_CREATE_T1, 0u, 0u, NULL, &f, wire,
			 sizeof(wire), &total, &err) == 0, "C2 T1 wire build (band 1)");
	CK(wire[24 + H2D_CTX_BAND_OFF] == 0x01u,
	   "C2 fire fix: data[0x12] = 1 (5 GHz band object; the 2.4 list stays empty)");
	for (i = 0; i < (int)total; i++)
		if (i != 24 + (int)H2D_CTX_BAND_OFF && ref[i] != wire[i])
			break;
	CK(i == (int)total, "C2 band select changes ONLY the data[0x12] byte");
	CK(h2d_ctx_set_band(0u) == 0, "C2 band restored to 0");
}

/* ---- the single-post rule --------------------------------------------- */
static void test_single_post(void)
{
	CK(hi5622_vap_start_g0_trailing_skip(true) == true,
	   "single-post: the trailing ap_vap_start is skipped when the plan posted");
	CK(hi5622_vap_start_g0_trailing_skip(false) == false,
	   "single-post: the trailing carrier posts when the plan did not");
}

int main(void)
{
	test_constants();
	test_plans();
	test_frames();
	test_precheck();
	test_g16();
	test_g16_post();
	test_c2_frame();
	test_single_post();
	printf("beaconvar2g gates selftest: %d checks, %d failures\n",
	       checks, failures);
	return failures ? 1 : 0;
}
