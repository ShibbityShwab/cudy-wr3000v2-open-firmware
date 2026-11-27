/* SPDX-License-Identifier: GPL-2.0 */
/*
 * vapmacfire_gates_selftest.c - lane wifi-vapmac-fire host selftest for the
 * H2D g0-id1 key 0x0000 set_mac_addr step (device-free).
 *
 * ORIGINAL clean-room test code.  Compiles the REAL patched models
 * (hi5622_vap_set_mac.c + hi5622_scan_logic.c of the vapmacfire tree) with a
 * plain C99 host compiler - no kernel, no device, no firmware.
 *
 * Asserted here:
 *   - the frame geometry equals the committed decode (wifi-vendor-cmds
 *     TABLES T5) byte for byte: 36 B total, hdr total field 0x0024, id 1,
 *     tag 0x5a5a, hdr[3] = the VAP/module selector, key 0x0000, len 0x0008,
 *     body = MAC[6] + 00 00, tail ff ff ff ff;
 *   - the fail-closed parameter rules: 0 = no frame, 1 = post only with the
 *     beacon_static vendor order, >1 / module drift / bad MAC refused;
 *   - the precheck refuses a zero firmware VAP object (the CA 0x840B4 fault
 *     gate) and the post-read comparison / verdict strings behave;
 *   - the AP-start plan: the vap_set_mac step sits DIRECTLY after vap_add and
 *     the beaconvar2g order (desc_table dfs_mode ap_chan ap_ssid ap_cfg
 *     bcn_interval vap_start_g0 band_start ap_vap_start) is unchanged;
 *   - the step name is "vap_set_mac" and the status line is formatted.
 *
 * Build/run (the KAT does this):
 *   cc -std=c99 -Wall -Wextra -I<tree> vapmacfire_gates_selftest.c \
 *      <tree>/hi5622_vap_set_mac.c <tree>/hi5622_scan_logic.c -o test
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_vap_set_mac.h"
#include "hi5622_scan_logic.h"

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

/* The committed decode (TABLES T5): the complete 36-byte frame for a
 * documentation MAC and field B = 0. */
static const u8 t5_frame[36] = {
	0x00, 0x01, 0x00, 0x00, 0x24, 0x00, 0x01, 0x00,
	0x00, 0x00, 0x5a, 0x5a,
	0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x08, 0x00,
	0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc, 0x00, 0x00,
	0xff, 0xff, 0xff, 0xff,
};

static void test_constants(void)
{
	CK(HI5622_VAP_SET_MAC_WIRE_LEN == 36u, "wire length 36");
	CK(HI5622_VAP_SET_MAC_TOTAL_FIELD == 0x0024u, "total field 0x24");
	CK(HI5622_VAP_SET_MAC_KEY == 0x0000u, "key 0x0000");
	CK(HI5622_VAP_SET_MAC_ID == 1u, "config-event id 1");
	CK(HI5622_VAP_SET_MAC_TAG == 0x5a5au, "transport tag 0x5a5a");
	CK(HI5622_VAP_SET_MAC_BODY_OFF == 24u, "body at hdr+24");
	CK(HI5622_VAP_SET_MAC_KEY_OFF == 20u, "key at hdr+20");
	CK(HI5622_VAP_SET_MAC_LEN_OFF == 22u, "len at hdr+22");
	CK(HI5622_VAP_SET_MAC_BODY_LEN == 8u, "body 8 B = MAC[6] + 2 pad");
	CK(HI5622_VAP_SET_MAC_TOKEN_BYTE_OFF == 16u, "preamble byte at +16");
	CK(HI5622_VAP_SET_MAC_NODE_WORD1 == 0x00246d2bu,
	   "SR node word1 = (36 << 16) | 0x6d2b");
	CK(HI5622_VAP_SET_MAC_PARM_MAX == 1u, "the only accepted value is 1");
}

static void test_plan(void)
{
	struct hi5622_vap_set_mac_plan p;

	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(0u, 1u, 0u, &p) == 0 && !p.post,
	   "vap_set_mac=0: a clean no-post");
	CK(p.module == 0u, "vap_set_mac=0: module still recorded");
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0u, &p) == 0 && p.post,
	   "vap_set_mac=1 + beacon_static=1: post");
	CK(p.module == 0u, "module 0 field B");
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0x12u, &p) == 0 && p.module == 0x12u,
	   "module 0x12 is inside the table");
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0x13u, &p) == -EINVAL,
	   "module 0x13 is outside the module table: refused");
	CK(hi5622_vap_set_mac_plan(2u, 1u, 0u, &p) == -EINVAL,
	   "vap_set_mac=2: refused");
	CK(hi5622_vap_set_mac_plan(1u, 0u, 0u, &p) == -EINVAL,
	   "vap_set_mac=1 without beacon_static: refused (never silently dropped)");
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0u, NULL) == -EINVAL,
	   "NULL out refused");
}

static void test_addr(void)
{
	static const u8 zero[6] = { 0, 0, 0, 0, 0, 0 };
	static const u8 bcast[6] = { 0xff, 0xff, 0xff, 0xff, 0xff, 0xff };
	static const u8 mcast[6] = { 0x01, 0x00, 0x5e, 0x00, 0x00, 0x01 };
	static const u8 local[6] = { 0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc };
	static const u8 normal[6] = { 0x00, 0x0c, 0x43, 0x12, 0x34, 0x56 };

	CK(!hi5622_vap_set_mac_addr_ok(NULL), "NULL MAC refused");
	CK(!hi5622_vap_set_mac_addr_ok(zero), "all-zero MAC refused");
	CK(!hi5622_vap_set_mac_addr_ok(bcast), "broadcast MAC refused");
	CK(!hi5622_vap_set_mac_addr_ok(mcast), "multicast MAC refused");
	CK(hi5622_vap_set_mac_addr_ok(local),
	   "locally-administered unicast MAC accepted (the driver's AP derivation)");
	CK(hi5622_vap_set_mac_addr_ok(normal), "normal unicast MAC accepted");
	CK(!strcmp(hi5622_vap_set_mac_addr_verdict(zero), hi5622_vap_set_mac_addr_verdict(zero)),
	   "verdict stable");
	CK(strstr(hi5622_vap_set_mac_addr_verdict(normal), "ok") != NULL,
	   "verdict says ok");
}

static void test_frame(void)
{
	struct hi5622_vap_set_mac_plan p;
	static const u8 mac[6] = { 0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc };
	static const u8 zero[6] = { 0, 0, 0, 0, 0, 0 };
	u8 wire[HI5622_VAP_SET_MAC_WIRE_LEN];
	u8 small[8];
	size_t len = 0;
	u16 key, blen, total;

	/* the exact T5 frame (field B = 0) */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0u, &p) == 0, "plan ok");
	memset(wire, 0xaa, sizeof(wire));
	CK(hi5622_vap_set_mac_build(wire, sizeof(wire), &len, &p, mac) == 0,
	   "build ok");
	CK(len == 36u, "built length 36");
	CK(!memcmp(wire, t5_frame, sizeof(t5_frame)),
	   "the built frame equals the committed T5 decode byte for byte");
	total = (u16)(wire[4] | ((u16)wire[5] << 8));
	key = (u16)(wire[20] | ((u16)wire[21] << 8));
	blen = (u16)(wire[22] | ((u16)wire[23] << 8));
	CK(total == 36u, "hdr total field = the wire length");
	CK(key == 0x0000u, "key 0x0000");
	CK(blen == 8u, "body length 8");
	CK(!memcmp(wire + 24, mac, 6), "body[0..5] = the AP MAC");
	CK(wire[30] == 0x00 && wire[31] == 0x00, "body pad bytes are zero");
	CK(wire[32] == 0xff && wire[33] == 0xff && wire[34] == 0xff &&
	   wire[35] == 0xff, "inherited 4 x ff tail");

	/* field B carries the module/VAP selector */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0x05u, &p) == 0, "plan module 5");
	CK(hi5622_vap_set_mac_build(wire, sizeof(wire), &len, &p, mac) == 0,
	   "build module 5");
	CK(wire[3] == 0x05u, "hdr[3] = the VAP/module selector");

	/* refusals: never build an unrequested/invalid frame */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(0u, 1u, 0u, &p) == 0, "off plan");
	CK(hi5622_vap_set_mac_build(wire, sizeof(wire), &len, &p, mac) == -EINVAL,
	   "an unarmed plan never builds a frame");
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mac_plan(1u, 1u, 0u, &p) == 0, "on plan");
	CK(hi5622_vap_set_mac_build(small, sizeof(small), &len, &p, mac) ==
	   -ENOSPC, "a short buffer is refused");
	CK(hi5622_vap_set_mac_build(wire, sizeof(wire), &len, &p, zero) ==
	   -EINVAL, "a zero MAC is refused");
	CK(hi5622_vap_set_mac_build(NULL, 36u, &len, &p, mac) == -EINVAL,
	   "NULL wire refused");
	CK(hi5622_vap_set_mac_build(wire, sizeof(wire), NULL, &p, mac) ==
	   -EINVAL, "NULL out_len refused");
}

static void test_gates(void)
{
	static const u8 mac[6] = { 0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc };
	static const u8 other[6] = { 0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcd };
	u8 readback[6];

	CK(hi5622_vap_set_mac_precheck(0x01010f18u) == 0,
	   "a live VAP object passes the fault gate");
	CK(hi5622_vap_set_mac_precheck(0u) == -EFAULT,
	   "a zero VAP object is refused (CA 0x840B4 would fault)");

	memcpy(readback, mac, 6);
	CK(hi5622_vap_set_mac_matches(readback, mac), "identity match");
	CK(!hi5622_vap_set_mac_matches(readback, other), "identity mismatch");
	CK(!hi5622_vap_set_mac_matches(NULL, mac), "NULL readback is a mismatch");

	CK(!strcmp(hi5622_vap_set_mac_post_verdict(true, true),
		   "match - the firmware VAP identity carries the posted MAC"),
	   "post verdict: match");
	CK(strstr(hi5622_vap_set_mac_post_verdict(true, false), "mismatch") !=
	   NULL, "post verdict: mismatch");
	CK(strstr(hi5622_vap_set_mac_post_verdict(false, false), "unreadable") !=
	   NULL, "post verdict: unreadable");
}

static void test_plan_order(void)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i;
	/* the beaconvar2g base order (vap_set_mac off) */
	static const u8 base_order[10] = {
		HI5622_BEACON_STEP_VAP_ADD,
		HI5622_BEACON_STEP_DESC_TABLE,
		HI5622_BEACON_STEP_DFS_MODE,
		HI5622_BEACON_STEP_CHAN,
		HI5622_BEACON_STEP_SSID,
		HI5622_BEACON_STEP_AP_CFG,
		HI5622_BEACON_STEP_BCN_INTERVAL,
		HI5622_BEACON_STEP_VAP_START_G0,
		HI5622_BEACON_STEP_BAND_START,
		HI5622_BEACON_STEP_VAP_START,
	};

	memset(plan, 0, sizeof(plan));
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 0u, plan,
			       HI5622_BEACON_STEP_MAX);
	CK(n == 10u, "vap_set_mac=0: the plan stays the beaconvar2g 10 steps");
	CK(!memcmp(plan, base_order, sizeof(base_order)),
	   "vap_set_mac=0: the order is byte-identical to the beaconvar2g base");

	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, plan,
			       HI5622_BEACON_STEP_MAX);
	CK(n == 11u, "vap_set_mac=1: 11 steps");
	CK(plan[0] == HI5622_BEACON_STEP_VAP_ADD, "step 1 = vap_add");
	CK(plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC,
	   "step 2 = vap_set_mac (DIRECTLY after the 0x0064 create)");
	for (i = 1; i < sizeof(base_order); i++)
		CK(plan[i + 1u] == base_order[i],
		   "step %u keeps the beaconvar2g order", i + 2u);
	CK(!strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_VAP_SET_MAC),
		   "vap_set_mac"), "step name");

	/* the vendor order for the 2.4 GHz clean ladder as well (band is not a
	 * plan input: the step is band-generic) */
	n = hi5622_beacon_plan(1u, 1u, 1u, 0u, 0u, 1u, 1u, plan,
			       HI5622_BEACON_STEP_MAX);
	CK(n == 9u, "2.4 clean ladder: 9 steps");
	CK(plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_CHAN,
	   "2.4 clean ladder: vap_add -> vap_set_mac -> ap_chan");

	/* enabled=0 returns 0 (the legacy path is unchanged) */
	CK(hi5622_beacon_plan(0u, 1u, 1u, 1u, 1u, 1u, 1u, plan,
			      HI5622_BEACON_STEP_MAX) == 0u,
	   "enabled=0: no plan");
	/* a short buffer is filled only up to max, never overflowed */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, plan, 2u);
	CK(n == 2u && plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC,
	   "max=2 keeps the first two steps (no overflow)");
}

static void test_status(void)
{
	char buf[256];
	int n;

	n = hi5622_vap_set_mac_status_line(1u, 1u, 0, 1u, 0u, buf, sizeof(buf));
	CK(n > 0, "status line formats");
	CK(strstr(buf, "vap_set_mac: param=1 (post)") != NULL,
	   "status line parameter text");
	CK(strstr(buf, "posted=1") != NULL, "status line counters");
	n = hi5622_vap_set_mac_status_line(2u, 1u, -22, 0u, 1u, buf,
					   sizeof(buf));
	CK(n > 0 && strstr(buf, "(invalid)") != NULL,
	   "status line invalid mode");
	CK(hi5622_vap_set_mac_status_line(0u, 1u, 0, 0u, 0u, NULL, 0u) ==
	   -EINVAL, "NULL buffer refused");
}

int main(void)
{
	test_constants();
	test_plan();
	test_addr();
	test_frame();
	test_gates();
	test_plan_order();
	test_status();
	printf("%d checks, %d failures\n", checks, failures);
	return failures ? 1 : 0;
}
