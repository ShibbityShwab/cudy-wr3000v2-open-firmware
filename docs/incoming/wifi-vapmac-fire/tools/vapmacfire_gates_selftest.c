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
 *   - the step name is "vap_set_mac" and the status line is formatted;
 *   - (Rung 2/3) the key-0x0069 set_mode_event and key-0x0073 vap_state_syn
 *     frames are byte-equal to the committed decode, their fail-closed
 *     parameter rules hold, the wireless-mode derivation from the beacon IEs
 *     is precedence-correct and bounds-safe, and the two plan steps sit
 *     directly after vap_set_mac in the vendor's create -> MAC -> mode ->
 *     state order;
 *   - (Rung 2/3) the key-0x0065 plan now carries body[1] as a field (default
 *     1, the historic byte) so the FSM mode can survive the VAP start.
 *
 * Build/run (the KAT does this):
 *   cc -std=c99 -Wall -Wextra -I<tree> vapmacfire_gates_selftest.c \
 *      <tree>/hi5622_vap_set_mac.c <tree>/hi5622_vap_fsm.c \
 *      <tree>/hi5622_vap_start_g0.c <tree>/hi5622_scan_logic.c -o test
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_vap_set_mac.h"
#include "hi5622_vap_fsm.h"
#include "hi5622_chan_txcali.h"
#include "hi5622_vap_start_g0.h"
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
	/* the beaconvar2g base order (all lane knobs off) */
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
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 10u, "all knobs off: the plan stays the beaconvar2g 10 steps");
	CK(!memcmp(plan, base_order, sizeof(base_order)),
	   "all knobs off: the order is byte-identical to the beaconvar2g base");

	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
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
	n = hi5622_beacon_plan(1u, 1u, 1u, 0u, 0u, 1u, 1u, 0u, 0u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 9u, "2.4 clean ladder: 9 steps");
	CK(plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_CHAN,
	   "2.4 clean ladder: vap_add -> vap_set_mac -> ap_chan");

	/* enabled=0 returns 0 (the legacy path is unchanged) */
	CK(hi5622_beacon_plan(0u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u, plan,
			      HI5622_BEACON_STEP_MAX) == 0u,
	   "enabled=0: no plan");
	/* a short buffer is filled only up to max, never overflowed */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u,
			       plan, 2u);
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

/* ---- Rung 2/3: the key-0x0069 set_mode_event frame -------------------- */
static void test_set_mode(void)
{
	struct hi5622_vap_set_mode_plan p;
	/* the committed decode: 32 B, hdr total 0x20, key 0x0069, len 4,
	 * body {mode=10 (HE), band=0, cfg=0, 00}, 4 x ff tail */
	static const u8 t3_frame[32] = {
		0x00, 0x01, 0x00, 0x00, 0x20, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a,
		0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
		0x69, 0x00, 0x04, 0x00,
		0x0a, 0x00, 0x00, 0x00,
		0xff, 0xff, 0xff, 0xff,
	};
	u8 wire[HI5622_VAP_SET_MODE_WIRE_LEN];
	size_t len = 0;

	CK(HI5622_VAP_SET_MODE_WIRE_LEN == 32u, "0x0069 wire length 32");
	CK(HI5622_VAP_SET_MODE_KEY == 0x0069u, "0x0069 key");
	CK(HI5622_VAP_SET_MODE_TOTAL_FIELD == 0x0020u, "0x0069 total 0x20");
	CK(HI5622_VAP_SET_MODE_BODY_LEN == 4u, "0x0069 body 4 = {mode,band,cfg,0}");
	CK(HI5622_VAP_FSM_MODE_HT == 5u && HI5622_VAP_FSM_MODE_VHT == 6u &&
	   HI5622_VAP_FSM_MODE_HE == 10u, "the wireless-mode enum 5/6/10");

	/* derive (1) from the beacon IEs -> HE */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mode_plan(1u, 1u, 0u, 0u, HI5622_VAP_FSM_MODE_HE,
				    &p) == 0, "derive plan ok");
	CK(p.post && p.mode == 10u && p.band == 0u && p.module == 0u,
	   "derive plan: mode 10 band 0 module 0");
	CK(hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p) == 0,
	   "0x0069 build ok");
	CK(len == 32u, "0x0069 built length 32");
	CK(!memcmp(wire, t3_frame, sizeof(t3_frame)),
	   "the built 0x0069 frame equals the committed decode byte for byte");

	/* explicit 5/6/10 and the module selector in hdr[3] */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mode_plan(6u, 1u, 1u, 0x05u, 0u, &p) == 0,
	   "explicit VHT plan ok");
	CK(p.mode == 6u && p.band == 1u && p.module == 5u, "explicit bytes");
	CK(hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p) == 0,
	   "build VHT");
	CK(wire[3] == 0x05u, "hdr[3] = the module selector");
	CK(wire[24] == 6u && wire[25] == 1u, "body = {6, 1, ...}");

	/* fail-closed rules */
	CK(hi5622_vap_set_mode_plan(0u, 1u, 0u, 0u, 0u, &p) == 0 && !p.post,
	   "set_mode_event=0: no frame");
	CK(hi5622_vap_set_mode_plan(2u, 1u, 0u, 0u, 0u, &p) == -EINVAL,
	   "set_mode_event=2: refused");
	CK(hi5622_vap_set_mode_plan(1u, 0u, 0u, 0u, 10u, &p) == -EINVAL,
	   "set_mode_event=1 without beacon_static: refused");
	CK(hi5622_vap_set_mode_plan(1u, 1u, 0u, 0u, 0u, &p) == -ENOENT,
	   "derive with no HT/VHT/HE element: refused (never guess)");
	CK(hi5622_vap_set_mode_plan(10u, 1u, 2u, 0u, 0u, &p) == -EINVAL,
	   "band 2 refused");
	CK(hi5622_vap_set_mode_plan(10u, 1u, 0u, 0x13u, 0u, &p) == -EINVAL,
	   "module 0x13 refused");
	CK(hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p) == -EINVAL,
	   "an unarmed plan never builds");
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_set_mode_plan(10u, 1u, 0u, 0u, 0u, &p) == 0, "mode 10 plan");
	CK(hi5622_vap_set_mode_build(wire, 8u, &len, &p) == -ENOSPC,
	   "short buffer refused");
}

/* ---- Rung 2/3: the key-0x0073 vap_state_syn frame --------------------- */
static void test_state_syn(void)
{
	struct hi5622_vap_state_syn_plan p;
	/* the committed decode: 29 B, hdr total 0x1d, key 0x0073, len 1,
	 * body {1}, 4 x ff tail */
	static const u8 t4_frame[29] = {
		0x00, 0x01, 0x00, 0x00, 0x1d, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a,
		0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
		0x73, 0x00, 0x01, 0x00,
		0x01,
		0xff, 0xff, 0xff, 0xff,
	};
	u8 wire[HI5622_VAP_STATE_SYN_WIRE_LEN];
	size_t len = 0;

	CK(HI5622_VAP_STATE_SYN_WIRE_LEN == 29u, "0x0073 wire length 29");
	CK(HI5622_VAP_STATE_SYN_KEY == 0x0073u, "0x0073 key");
	CK(HI5622_VAP_STATE_SYN_TOTAL_FIELD == 0x001du, "0x0073 total 0x1d");
	CK(HI5622_VAP_STATE_SYN_AP_UP == 1u, "state 1 = the AP-up branch");

	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_state_syn_plan(1u, 1u, 0u, &p) == 0, "state 1 plan ok");
	CK(p.post && p.state == 1u && p.module == 0u, "state plan bytes");
	CK(hi5622_vap_state_syn_build(wire, sizeof(wire), &len, &p) == 0,
	   "0x0073 build ok");
	CK(len == 29u, "0x0073 built length 29");
	CK(!memcmp(wire, t4_frame, sizeof(t4_frame)),
	   "the built 0x0073 frame equals the committed decode byte for byte");

	/* state 7 + module selector */
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_state_syn_plan(7u, 1u, 0x05u, &p) == 0, "state 7 plan ok");
	CK(hi5622_vap_state_syn_build(wire, sizeof(wire), &len, &p) == 0,
	   "build state 7");
	CK(wire[3] == 0x05u && wire[24] == 7u, "hdr[3] + body = {7}");

	/* fail-closed rules */
	CK(hi5622_vap_state_syn_plan(0u, 1u, 0u, &p) == 0 && !p.post,
	   "vap_state_syn=0: no frame");
	CK(hi5622_vap_state_syn_plan(8u, 1u, 0u, &p) == -EINVAL,
	   "vap_state_syn=8: refused");
	CK(hi5622_vap_state_syn_plan(1u, 0u, 0u, &p) == -EINVAL,
	   "vap_state_syn=1 without beacon_static: refused");
	CK(hi5622_vap_state_syn_plan(1u, 1u, 0x13u, &p) == -EINVAL,
	   "module 0x13 refused");
	memset(&p, 0, sizeof(p));
	CK(hi5622_vap_state_syn_plan(1u, 1u, 0u, &p) == 0, "state 1 plan again");
	CK(hi5622_vap_state_syn_build(wire, 8u, &len, &p) == -ENOSPC,
	   "short buffer refused");
}

/* ---- Rung 2/3: the wireless-mode derivation from the beacon IEs ------- */
static void test_mode_derive(void)
{
	/* IE: id, len, payload...  HT 45 len 2, VHT 191 len 12, ext 255 len 7 */
	static const u8 ht_ie[] = { 45, 2, 0x0c, 0x00 };
	static const u8 ht_and_vht[] = { 45, 2, 0x0c, 0x00, 191, 1, 0x01 };
	static const u8 he_ie[] = { 45, 2, 0x0c, 0x00, 191, 1, 0x01, 255, 1, 0x20 };
	static const u8 none_ie[] = { 0, 6, 1, 2, 3, 4, 5, 6, 45 };
	static const u8 malformed[] = { 45, 200, 0x00 };

	CK(hi5622_vap_fsm_mode_from_ies(ht_ie, sizeof(ht_ie)) == 5u,
	   "HT element -> mode 5");
	CK(hi5622_vap_fsm_mode_from_ies(ht_and_vht, sizeof(ht_and_vht)) == 6u,
	   "VHT wins over HT -> mode 6");
	CK(hi5622_vap_fsm_mode_from_ies(he_ie, sizeof(he_ie)) == 10u,
	   "extension element wins -> mode 10 (HE)");
	CK(hi5622_vap_fsm_mode_from_ies(none_ie, sizeof(none_ie)) == 0u,
	   "no mode element -> 0 (not derivable)");
	CK(hi5622_vap_fsm_mode_from_ies(malformed, sizeof(malformed)) == 0u,
	   "a malformed length byte ends the walk (bounds-safe)");
	CK(hi5622_vap_fsm_mode_from_ies(NULL, 0u) == 0u, "NULL IEs handled");
	CK(strstr(hi5622_vap_fsm_verdict(10u), "HE") != NULL,
	   "verdict names HE");
	CK(strstr(hi5622_vap_fsm_verdict(0u), "not derivable") != NULL,
	   "verdict names the underivable case");
}

/* ---- Rung 2/3: the gates, the status line, the 0x0065 state field ----- */
static void test_fsm_gates(void)
{
	char buf[256];
	int n;

	CK(hi5622_vap_fsm_precheck(0x01010f18u) == 0,
	   "a live VAP object passes the 0x0069/0x0073 fault gate");
	CK(hi5622_vap_fsm_precheck(0u) == -EFAULT,
	   "a zero VAP object is refused for 0x0069/0x0073");
	n = hi5622_vap_fsm_status_line(1u, 7u, 0, 2u, 0u, buf, sizeof(buf));
	CK(n > 0 && strstr(buf, "vap_fsm: set_mode=1 (derive) state_syn=7 (post)")
	   != NULL, "vap_fsm status line");
	n = hi5622_vap_fsm_status_line(2u, 8u, -22, 0u, 1u, buf, sizeof(buf));
	CK(n > 0 && strstr(buf, "(invalid)") != NULL,
	   "vap_fsm status line invalid values");
	CK(hi5622_vap_fsm_status_line(0u, 0u, 0, 0u, 0u, NULL, 0u) == -EINVAL,
	   "vap_fsm status NULL refused");

	/* the key-0x0065 plan now carries body[1] as a field: default 1 (the
	 * historic byte, so the beaconvar2g module's wire bytes are unchanged)
	 * and overridable with the mode. */
	{
		struct hi5622_vap_start_g0_plan vgp;
		u8 wire[40];
		size_t len = 0;

		memset(&vgp, 0, sizeof(vgp));
		CK(hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u, &vgp) == 0,
		   "0x0065 plan ok");
		CK(vgp.state == 1u, "0x0065 plan: body[1] default = 1 (historic)");
		CK(hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &vgp) == 0,
		   "0x0065 build ok");
		CK(wire[25] == 1u, "0x0065 wire body[1] = 1 by default");
		vgp.state = 10u;
		CK(hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &vgp) == 0,
		   "0x0065 build with mode arg");
		CK(wire[25] == 10u,
		   "0x0065 wire body[1] = the mode when overridden (the FSM keeps it)");
	}
}

/* ---- Rung 2/3: the plan order with the two new steps ------------------ */
static void test_plan_order_r23(void)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n;

	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 13u, "vap_set_mac+set_mode+state_syn: 13 steps");
	CK(plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_VAP_SET_MODE &&
	   plan[3] == HI5622_BEACON_STEP_VAP_STATE_SYN &&
	   plan[4] == HI5622_BEACON_STEP_DESC_TABLE,
	   "Rung 2/3 order: vap_add -> set_mac -> set_mode -> state_syn -> desc_table");
	CK(!strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_VAP_SET_MODE),
		   "vap_set_mode"), "set_mode step name");
	CK(!strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_VAP_STATE_SYN),
		   "vap_state_syn"), "state_syn step name");

	/* each step is independent and off by default */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 11u && plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_DESC_TABLE,
	   "mode/state off: the 11-step vapmacfire plan");
	n = hi5622_beacon_plan(1u, 1u, 1u, 0u, 0u, 0u, 0u, 0u, 4u, 0u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 8u && plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_STATE_SYN &&
	   plan[2] == HI5622_BEACON_STEP_CHAN,
	   "state_syn alone lands directly after vap_add (its slot is the vendor's), the rest of the plan unchanged");
}

/* ---- turn 3: the key-0x07E8 chan_tx_cali_sync frame ------------------- */
static void test_chan_txcali(void)
{
	struct hi5622_chan_txcali_plan p;
	/* the committed decode: 29 B, hdr total 0x1d, key 0x07E8, len 1,
	 * body {0} (the 2.4 GHz band), tail 4 x ff */
	static const u8 t5_frame[29] = {
		0x00, 0x01, 0x00, 0x00, 0x1d, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a,
		0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
		0xe8, 0x07, 0x01, 0x00,
		0x00,
		0xff, 0xff, 0xff, 0xff,
	};
	u8 wire[HI5622_CHAN_TXCALI_WIRE_LEN];
	size_t len = 0;
	char buf[192];
	int n;

	CK(HI5622_CHAN_TXCALI_WIRE_LEN == 29u, "0x07E8 wire length 29");
	CK(HI5622_CHAN_TXCALI_KEY == 0x07e8u, "0x07E8 key");
	CK(HI5622_CHAN_TXCALI_TOTAL_FIELD == 0x001du, "0x07E8 total 0x1d");
	CK(HI5622_CHAN_TXCALI_BODY_LEN == 1u, "0x07E8 body 1 = {band}");

	memset(&p, 0, sizeof(p));
	CK(hi5622_chan_txcali_plan(1u, 1u, 0u, 0u, &p) == 0,
	   "chan_tx_cali plan ok");
	CK(p.post && p.band == 0u && p.module == 0u, "plan bytes");
	CK(hi5622_chan_txcali_build(wire, sizeof(wire), &len, &p) == 0,
	   "0x07E8 build ok");
	CK(len == 29u, "0x07E8 built length 29");
	CK(!memcmp(wire, t5_frame, sizeof(t5_frame)),
	   "the built 0x07E8 frame equals the committed decode byte for byte");

	/* band 1 + module selector */
	memset(&p, 0, sizeof(p));
	CK(hi5622_chan_txcali_plan(1u, 1u, 1u, 0x05u, &p) == 0, "band 1 plan");
	CK(hi5622_chan_txcali_build(wire, sizeof(wire), &len, &p) == 0,
	   "build band 1");
	CK(wire[3] == 0x05u && wire[24] == 1u, "hdr[3] + body = {1}");

	/* fail-closed rules */
	CK(hi5622_chan_txcali_plan(0u, 1u, 0u, 0u, &p) == 0 && !p.post,
	   "chan_tx_cali=0: no frame");
	CK(hi5622_chan_txcali_plan(2u, 1u, 0u, 0u, &p) == -EINVAL,
	   "chan_tx_cali=2: refused");
	CK(hi5622_chan_txcali_plan(1u, 0u, 0u, 0u, &p) == -EINVAL,
	   "chan_tx_cali=1 without beacon_static: refused");
	CK(hi5622_chan_txcali_plan(1u, 1u, 2u, 0u, &p) == -EINVAL,
	   "band 2 refused");
	CK(hi5622_chan_txcali_plan(1u, 1u, 0u, 0x13u, &p) == -EINVAL,
	   "module 0x13 refused");
	memset(&p, 0, sizeof(p));
	CK(hi5622_chan_txcali_plan(1u, 1u, 0u, 0u, &p) == 0, "plan again");
	CK(hi5622_chan_txcali_build(wire, 8u, &len, &p) == -ENOSPC,
	   "short buffer refused");

	n = hi5622_chan_txcali_status_line(1u, 0, 1u, 0u, buf, sizeof(buf));
	CK(n > 0 && strstr(buf, "chan_tx_cali: param=1 (post)") != NULL,
	   "chan_tx_cali status line");
	CK(hi5622_chan_txcali_status_line(0u, 0, 0u, 0u, NULL, 0u) == -EINVAL,
	   "chan_tx_cali status NULL refused");
}

/* ---- turn 3: the plan_chan_first order (the stock's channel FIRST) --- */
static void test_plan_chan_first(void)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n;

	/* the passed fire line's knobs + chan_tx_cali, default order */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 1u, 0u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 12u, "chan_tx_cali on, default order: 12 steps");
	CK(plan[2] == HI5622_BEACON_STEP_DESC_TABLE &&
	   plan[3] == HI5622_BEACON_STEP_DFS_MODE &&
	   plan[4] == HI5622_BEACON_STEP_CHAN &&
	   plan[5] == HI5622_BEACON_STEP_CHAN_TX_CALI,
	   "default order: ... desc_table dfs_mode ap_chan chan_tx_cali ...");

	/* plan_chan_first=1: the channel step (and its cali) hoisted */
	memset(plan, 0, sizeof(plan));
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 1u, 1u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 12u, "plan_chan_first on: 12 steps");
	CK(plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_CHAN &&
	   plan[3] == HI5622_BEACON_STEP_CHAN_TX_CALI &&
	   plan[4] == HI5622_BEACON_STEP_DESC_TABLE &&
	   plan[5] == HI5622_BEACON_STEP_DFS_MODE,
	   "hoisted order: vap_add -> vap_set_mac -> ap_chan -> chan_tx_cali -> desc_table -> dfs_mode");
	CK(plan[6] == HI5622_BEACON_STEP_SSID &&
	   plan[7] == HI5622_BEACON_STEP_AP_CFG,
	   "the AP config frames follow the extras");

	/* plan_chan_first on, chan_tx_cali off */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 1u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 11u && plan[2] == HI5622_BEACON_STEP_CHAN &&
	   plan[3] == HI5622_BEACON_STEP_DESC_TABLE,
	   "plan_chan_first without chan_tx_cali: 11 steps, no cali step");

	/* plan_chan_first on with the Rung 2/3 steps: channel after them */
	n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 4u, 1u, 1u,
			       plan, HI5622_BEACON_STEP_MAX);
	CK(n == 14u && plan[0] == HI5622_BEACON_STEP_VAP_ADD &&
	   plan[1] == HI5622_BEACON_STEP_VAP_SET_MAC &&
	   plan[2] == HI5622_BEACON_STEP_VAP_SET_MODE &&
	   plan[3] == HI5622_BEACON_STEP_VAP_STATE_SYN &&
	   plan[4] == HI5622_BEACON_STEP_CHAN &&
	   plan[5] == HI5622_BEACON_STEP_CHAN_TX_CALI,
	   "everything on + plan_chan_first: the channel step follows the identity/mode/state block");
	CK(!strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_CHAN_TX_CALI),
		   "chan_tx_cali"), "chan_tx_cali step name");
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
	test_set_mode();
	test_state_syn();
	test_mode_derive();
	test_fsm_gates();
	test_plan_order_r23();
	test_chan_txcali();
	test_plan_chan_first();
	printf("%d checks, %d failures\n", checks, failures);
	return failures ? 1 : 0;
}
