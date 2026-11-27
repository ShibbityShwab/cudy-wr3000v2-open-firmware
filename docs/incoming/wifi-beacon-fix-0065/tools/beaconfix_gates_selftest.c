/* SPDX-License-Identifier: GPL-2.0 */
/*
 * beaconfix_gates_selftest.c - lane wifi-beacon-fix-0065 host selftest for
 * the G15/G16/G17 gate DECISIONS and the single-post rule (device-free).
 *
 * ORIGINAL clean-room test code.  Compiles the REAL patched model
 * (hi5622_vap_start_g0.c of the beaconfix tree) with a plain C99 host
 * compiler - no kernel, no device, no firmware.  Every gate is asserted on
 * BOTH outcomes: the pass value and each refuse value the lane's
 * FIRE-RECIPE verdict table names (G15: 0xFFFFFFFF/0/drift; G16 pre:
 * per-link absent/publish zero/repoint/stale 6c6; G16 post: P14b field
 * misses; G17: the four 0x5F450 outcome labelings; single-post: skip only
 * when the plan step posted).  A regression block proves the extended
 * probe struct still drives the unchanged G1..G13 precheck.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_vap_start_g0.h"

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

/* ---- the gate constants must match the wifi-beacon-state-0065 TABLES -- */
static void test_constants(void)
{
	CK(HI5622_VAP_START_G0_MCTX_P4A0_OFF == 0x4a0u, "G17 offset ctx+0x4A0");
	CK(HI5622_VAP_START_G0_MCTX_P49C_OFF == 0x49cu, "G17 offset ctx+0x49C");
	CK(HI5622_VAP_START_G0_MCTX_P4A6_OFF == 0x4a6u, "G17 offset ctx+0x4A6");
	CK(HI5622_VAP_START_G0_MCTX_P4F7_OFF == 0x4f7u, "G17 offset ctx+0x4F7");
	CK(HI5622_VAP_START_G0_PERLINK_6B8_OFF == 0x6b8u, "P14b offset +0x6B8");
	CK(HI5622_VAP_START_G0_PERLINK_6C0_OFF == 0x6c0u, "P14b offset +0x6C0");
	CK(HI5622_VAP_START_G0_PERLINK_6C4_OFF == 0x6c4u, "P14b offset +0x6C4");
	CK(HI5622_VAP_START_G0_PERLINK_6C6_OFF == 0x06c6u, "P14b offset +0x6C6");
	CK(HI5622_VAP_START_G0_PERLINK_STRIDE == 0xc00u, "P14c record stride 0xC00");
	CK(HI5622_VAP_START_G0_PLINK_6C4_EXPECT == 16u, "P14b expects +0x6C4 = 16");
	CK(HI5622_VAP_START_G0_PLINK_6C6_EXPECT == 1u, "P14b expects +0x6C6 = 1");
	CK(HI5622_VAP_START_G0_G15_POLL_MS == 5u, "G15 poll stride 5 ms");
	CK(HI5622_VAP_START_G0_WAIT_MS == 300u, "G15 bounded wait 300 ms");
}

/* ---- G15: the interval-survival gate ---------------------------------- */
static void test_g15(void)
{
	CK(hi5622_vap_start_g0_g15_check(0x00000064u, 100u) == 0,
	   "G15 pass: VAP+0x10 = 100 = beacon_interval");
	CK(hi5622_vap_start_g0_g15_check(0xffffffffu, 100u) == -EIO,
	   "G15 refuse: 0xFFFFFFFF (the R5 fire's value)");
	CK(hi5622_vap_start_g0_g15_check(0u, 100u) == -EIO,
	   "G15 refuse: 0 (store never landed)");
	CK(hi5622_vap_start_g0_g15_check(0x65u, 100u) == -EIO,
	   "G15 refuse: wrong value 101");
	CK(hi5622_vap_start_g0_g15_check(0u, 0u) == -EIO,
	   "G15 refuse: zero staged interval");
	CK(hi5622_vap_start_g0_g15_check(0x64u, 300u) == -EIO,
	   "G15 refuse: interval drift (100 staged, 300 expected)");
}

/* ---- G16 pre: the 0x0065 build preconditions + the bind identity ------- */
static void test_g16_pre(void)
{
	CK(hi5622_vap_start_g0_g16_precheck(0x00175a18u, 0x00175a18u, 0u) == 0,
	   "G16 pre pass: perlink == pub1 nonzero, 6c6 fresh");
	CK(hi5622_vap_start_g0_g16_precheck(0u, 0x00175a18u, 0u) == -EIO,
	   "G16 pre refuse: u32(mctx+0x4B0) == 0 (the build-skip)");
	CK(hi5622_vap_start_g0_g16_precheck(0x00175a18u, 0u, 0u) == -EIO,
	   "G16 pre refuse: u32(0x15FF70) == 0 (the bind never ran)");
	CK(hi5622_vap_start_g0_g16_precheck(0x00175a18u, 0x00176618u, 0u) == -EIO,
	   "G16 pre refuse: perlink repointed to the +0xC00 record");
	CK(hi5622_vap_start_g0_g16_precheck(0x00175a18u, 0x00175a18u, 1u) == -EIO,
	   "G16 pre refuse: u8(perlink+0x6C6) == 1 (stale beacon state)");
}

/* ---- G16 post: the P14b record the 0x0065 must have written ------------ */
static void test_g16_post(void)
{
	struct hi5622_vap_start_g0_post p;

	CK(hi5622_vap_start_g0_g16_postcheck(NULL) == -EIO,
	   "G16 post refuse: NULL probe");

	memset(&p, 0, sizeof(p));
	p.perlink = 0x00175a18u;
	p.b6b8 = 0x001760d0u;
	p.b6c0 = 0x001760d8u;
	p.b6c4 = 16u;
	p.b6c6 = 1u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == 0,
	   "G16 post pass: P14b = nonzero/nonzero/16/1");

	p.perlink = 0u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: perlink re-read zero");
	p.perlink = 0x00175a18u;

	p.b6b8 = 0u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: +0x6B8 beacon buffer zero");
	p.b6b8 = 0x001760d0u;

	p.b6c0 = 0u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: +0x6C0 descriptor zero");
	p.b6c0 = 0x001760d8u;

	p.b6c4 = 15u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: +0x6C4 = 15 != 16");
	p.b6c4 = 16u;

	p.b6c6 = 0u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: +0x6C6 = 0 (state never created)");
	p.b6c6 = 2u;
	CK(hi5622_vap_start_g0_g16_postcheck(&p) == -EIO,
	   "G16 post refuse: +0x6C6 = 2 (unexpected value)");
}

/* ---- G17: the 0x5F450/0x5E95C template-slot verdict -------------------- */
static void test_g17(void)
{
	struct hi5622_vap_start_g0_post p;
	const char *v;

	CK(strcmp(hi5622_vap_start_g0_g17_verdict(NULL), "?") == 0,
	   "G17 verdict: NULL probe");

	memset(&p, 0, sizeof(p));
	v = hi5622_vap_start_g0_g17_verdict(&p);
	CK(v != NULL && strstr(v, "EMPTY") != NULL,
	   "G17 verdict: 0/0/0 -> the 100/teardown empty case");

	p.p4a0 = 0x001760d0u;
	v = hi5622_vap_start_g0_g17_verdict(&p);
	CK(v != NULL && strstr(v, "half-state") != NULL,
	   "G17 verdict: buffer without aux -> the 0x8B2D half-state");

	p.p49c = 0x00176180u;
	p.p4a6 = 0x100u;
	v = hi5622_vap_start_g0_g17_verdict(&p);
	CK(v != NULL && strstr(v, "published") != NULL,
	   "G17 verdict: both slots + len <= 0x398 -> 0x5F450 success");

	p.p4a6 = 0x400u;
	v = hi5622_vap_start_g0_g17_verdict(&p);
	CK(v != NULL && strstr(v, "exceeds 0x398") != NULL,
	   "G17 verdict: len > 0x398 -> corrupt");
}

/* ---- the single-post rule --------------------------------------------- */
static void test_single_post(void)
{
	CK(hi5622_vap_start_g0_trailing_skip(true) == true,
	   "single-post: the trailing ap_vap_start is skipped when the plan "
	   "step posted the 0x0065");
	CK(hi5622_vap_start_g0_trailing_skip(false) == false,
	   "single-post: the trailing ap_vap_start keeps its vendor-order "
	   "gate when the plan step did not post");
}

/* ---- regression: the extended probe still drives the G1..G13 gates ----- */
static void test_probe_regression(void)
{
	struct hi5622_vap_start_g0_probe p;

	memset(&p, 0, sizeof(p));
	p.mctx = 0x40000010u;
	p.type = 2u;
	p.band = 1u;
	p.field = 0u;
	p.bandobject = 0x50000020u;
	p.state0 = 0u;
	p.state1 = 0u;
	p.state4 = 0x00u;
	p.count = 1u;
	p.entry0 = 0u;
	p.published = 0x00000001u;
	p.d6e = 0u;
	p.ec8 = 1u;
	p.b190 = 0x60000030u;
	p.b440 = 1u;
	p.b4ac = 0x70000040u;
	p.b4b0 = 0x00175a18u;
	p.pub1 = 0x00175a18u;
	p.plink6c6 = 0u;
	p.expected_index = 0u;
	CK(hi5622_vap_start_g0_precheck(&p) == 0,
	   "regression: the extended probe passes G1..G13");
	CK(hi5622_vap_start_g0_g16_precheck(p.b4b0, p.pub1, p.plink6c6) == 0,
	   "regression: the same pack passes G16 pre");
	p.pub1 = 0x00176618u;
	CK(hi5622_vap_start_g0_g16_precheck(p.b4b0, p.pub1, p.plink6c6) != 0,
	   "regression: G16 pre refuses the repointed publish word");
	p.pub1 = 0x00175a18u;
	p.plink6c6 = 1u;
	CK(hi5622_vap_start_g0_precheck(&p) == 0,
	   "regression: plink6c6 stays a non-gating G14 observation for "
	   "G1..G13");
}

int main(void)
{
	test_constants();
	test_g15();
	test_g16_pre();
	test_g16_post();
	test_g17();
	test_single_post();
	test_probe_regression();
	printf("beaconfix_gates_selftest: %d checks, %d failures\n",
	       checks, failures);
	return failures ? 1 : 0;
}
