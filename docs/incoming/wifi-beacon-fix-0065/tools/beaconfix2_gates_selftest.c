/* SPDX-License-Identifier: GPL-2.0 */
/*
 * beaconfix2_gates_selftest.c - lane wifi-beacon-fix-0065 host selftest for
 * the wifi-0127-interval-store fix (G18/G19/G15-self-heal), device-free.
 *
 * ORIGINAL clean-room test code.  Compiles the REAL patched model
 * (hi5622_vap_start_g0.c of the beaconfix2 tree) with a plain C99 host
 * compiler - no kernel, no device, no firmware.  Every outcome of the three
 * new decisions is asserted:
 *
 *   G18       the D2H response-id predicate (0x0152 = the ap_cfg's table-A
 *             chain "next", TABLES T1 [I]);
 *   G19       the 28-byte key-0x0006 bcn_interval wire frame, byte-by-byte
 *             against the independent re-derivation of the g0-id1 carrier
 *             (12-B hdr | 8-B token | key 0x0006 | len 4 | body {interval
 *             LE} | 4 x FF) + every builder refusal;
 *   G19 read  the band+0xDB8 / VAP+0x10 post-read check (pass, each miss,
 *             zero interval, drift);
 *   G15 heal  the repair decision: direct pass, repaired pass, still-wrong
 *             refuse, zero interval, direct pass regardless of re-poll.
 *
 * The lane facts come from ../wifi-0127-interval-store/ TABLES T1/T8
 * (55/55 selftest lane); no vendor byte appears here.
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

/* ---- the fix constants must match the intervalstore TABLES ------------ */
static void test_constants(void)
{
	CK(HI5622_VAP_START_G0_D2H_RESP_ID_0127 == 0x0152u,
	   "G18: the 0x0127's chain response id is 0x0152 (TABLES T1)");
	CK(HI5622_VAP_START_G0_KEY_BCN_INTERVAL == 0x0006u,
	   "G19: the interval message key is 0x0006 (TABLES T1 row 48)");
	CK(HI5622_VAP_START_G0_BCN_INTERVAL_BODY_LEN == 4u,
	   "G19: body length 4 {interval LE}");
	CK(HI5622_VAP_START_G0_BCN_INTERVAL_WIRE_LEN == 32u,
	   "G19: wire length 32 = 12+8+2+2+4+4 (pad-inclusive family rule)");
	CK(HI5622_VAP_START_G0_BCN_INTERVAL_TOTAL_FIELD == 0x0020u,
	   "G19: total field 0x0020");
	CK(HI5622_VAP_START_G0_BANDOBJ_DB8_OFF == 0x0db8u,
	   "G19: the band mirror offset is +0xDB8 (TABLES T8)");
}

/* ---- G18: the D2H response-id predicate --------------------------------- */
static void test_g18(void)
{
	CK(hi5622_vap_start_g0_g18_resp_id(0x0152u) == true,
	   "G18: id 0x0152 is the ap_cfg's chained response");
	CK(hi5622_vap_start_g0_g18_resp_id(0x0127u) == false,
	   "G18: the request id 0x0127 is not the response");
	CK(hi5622_vap_start_g0_g18_resp_id(0x0129u) == false,
	   "G18: the chain tail 0x0129 is not the response");
	CK(hi5622_vap_start_g0_g18_resp_id(0x0000u) == false,
	   "G18: id 0 is not the response");
	CK(hi5622_vap_start_g0_g18_resp_id(0x0153u) == false,
	   "G18: a neighbouring id is not the response");
}

/* ---- G19: the 28-byte key-0x0006 wire frame, byte-by-byte ---------------- */
static void test_g19_frame(void)
{
	/* Independent re-derivation of the g0-id1 config-event carrier (the
	 * ap_cfg family's carrier, hi5622_vap_start_g0.h geometry): group 0,
	 * alloc 1 / dst 0, fa 0, field B = module, total 32, id 1, fc/dst 0,
	 * tag 0x5a5a, token[8] with payload word +4 = 1, key 0x0006, len 4,
	 * body {100 LE}, 4 x 0xFF pad (pad-inclusive, the family rule). */
	static const u8 kat_m0[32] = {
		0x00, 0x01, 0x00, 0x00, 0x20, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a, 0x00, 0x00, 0x00, 0x00,
		0x01, 0x00, 0x00, 0x00, 0x06, 0x00, 0x04, 0x00,
		0x64, 0x00, 0x00, 0x00, 0xff, 0xff, 0xff, 0xff,
	};
	u8 wire[64];
	size_t len = 0;
	int rc;

	rc = hi5622_vap_start_g0_bcn_interval_build(wire, sizeof(wire),
						    &len, 0u, 100u);
	CK(rc == 0, "G19 builder accepts module 0, interval 100");
	CK(len == 32u, "G19 frame length = 32 B");
	CK(memcmp(wire, kat_m0, 32) == 0,
	   "G19 frame bytes == the independent derivation (module 0)");

	rc = hi5622_vap_start_g0_bcn_interval_build(wire, sizeof(wire),
						    &len, 4u, 100u);
	CK(rc == 0 && len == 32u && wire[3] == 0x04u,
	   "G19 field B = module 4 at hdr[3]");

	rc = hi5622_vap_start_g0_bcn_interval_build(wire, sizeof(wire),
						    &len, 0u, 300u);
	CK(rc == 0 && wire[24] == 0x2cu && wire[25] == 0x01u &&
	   wire[26] == 0x00u && wire[27] == 0x00u,
	   "G19 body carries interval 300 LE at hdr+24");
	CK(wire[28] == 0xffu && wire[29] == 0xffu &&
	   wire[30] == 0xffu && wire[31] == 0xffu,
	   "G19 frame carries the inherited 4-byte 0xFF pad at hdr+28");

	CK(hi5622_vap_start_g0_bcn_interval_build(NULL, 32, &len, 0, 100) ==
	   -EINVAL, "G19 builder refuses a NULL wire");
	CK(hi5622_vap_start_g0_bcn_interval_build(wire, 32, NULL, 0, 100) ==
	   -EINVAL, "G19 builder refuses a NULL out_len");
	CK(hi5622_vap_start_g0_bcn_interval_build(wire, 32, &len, 0x13u,
						  100) == -EINVAL,
	   "G19 builder refuses module > 0x12");
	CK(hi5622_vap_start_g0_bcn_interval_build(wire, 32, &len, 0, 0) ==
	   -EINVAL, "G19 builder refuses interval 0 (the worker's != 0 gate)");
	CK(hi5622_vap_start_g0_bcn_interval_build(wire, 31, &len, 0, 100) ==
	   -ENOSPC, "G19 builder refuses a short buffer");
}

/* ---- G19 post-read: band+0xDB8 and VAP+0x10 must both match --------------- */
static void test_g19_check(void)
{
	CK(hi5622_vap_start_g0_g19_check(100u, 100u, 100u) == 0,
	   "G19 read pass: band+0xdb8=100 VAP+0x10=100");
	CK(hi5622_vap_start_g0_g19_check(0u, 100u, 100u) == -EIO,
	   "G19 read refuse: band+0xdb8 missed");
	CK(hi5622_vap_start_g0_g19_check(100u, 0xffffffffu, 100u) == -EIO,
	   "G19 read refuse: VAP+0x10 = 0xFFFFFFFF (the superseded record)");
	CK(hi5622_vap_start_g0_g19_check(0u, 0u, 100u) == -EIO,
	   "G19 read refuse: both stores missed");
	CK(hi5622_vap_start_g0_g19_check(101u, 100u, 100u) == -EIO,
	   "G19 read refuse: band mirror drift 101");
	CK(hi5622_vap_start_g0_g19_check(100u, 100u, 300u) == -EIO,
	   "G19 read refuse: staged interval drift");
	CK(hi5622_vap_start_g0_g19_check(0u, 0u, 0u) == -EINVAL,
	   "G19 read refuse: zero interval");
}

/* ---- G15 self-heal: every pass/refuse/re-stage outcome -------------------- */
static void test_g15_repair(void)
{
	CK(hi5622_vap_start_g0_g15_repair_check(100u, 0u, 100u) == 0,
	   "G15 heal: first poll matched - direct pass (no re-stage)");
	CK(hi5622_vap_start_g0_g15_repair_check(0xffffffffu, 100u, 100u) == 0,
	   "G15 heal: miss -> ONE 0x0006 re-stage -> re-poll 100 (repaired)");
	CK(hi5622_vap_start_g0_g15_repair_check(0u, 100u, 100u) == 0,
	   "G15 heal: miss (0) -> re-stage -> re-poll 100 (repaired)");
	CK(hi5622_vap_start_g0_g15_repair_check(0xffffffffu, 0xffffffffu,
						100u) == -EIO,
	   "G15 heal refuse: the supersede repeats after the re-stage");
	CK(hi5622_vap_start_g0_g15_repair_check(0u, 0u, 100u) == -EIO,
	   "G15 heal refuse: both polls zero");
	CK(hi5622_vap_start_g0_g15_repair_check(0xffffffffu, 101u, 100u) ==
	   -EIO, "G15 heal refuse: re-poll drifts to 101");
	CK(hi5622_vap_start_g0_g15_repair_check(0u, 0u, 0u) == -EINVAL,
	   "G15 heal refuse: zero interval");
	CK(hi5622_vap_start_g0_g15_repair_check(100u, 0xffffffffu, 100u) == 0,
	   "G15 heal: a direct pass wins regardless of the re-poll word");
}

int main(void)
{
	test_constants();
	test_g18();
	test_g19_frame();
	test_g19_check();
	test_g15_repair();
	printf("beaconfix2_gates_selftest: %d checks, %d failures\n",
	       checks, failures);
	return failures ? 1 : 0;
}
