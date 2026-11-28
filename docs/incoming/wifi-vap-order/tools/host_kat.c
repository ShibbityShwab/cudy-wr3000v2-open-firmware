/* host_kat.c - device-free KAT/selftest for the wifi-vap-order lane
 * (Hi5622V100 clean-room driver, Cudy WR3000 v2.0).
 *
 * Compiles the portable decision code of the driver module against the
 * exact sources that go into the kernel build:
 *   hi5622_scan_logic.c      - hi5622_beacon_plan() + the vap_order_fix
 *                              parameter check (pure ordering contract);
 *   hi5622_vap_start_g0.c    - the G1/G2 bind gate (pure decision) and the
 *                              40-byte key-0x0065 builder (R5 KAT);
 *   vapstart_frames.c        - the vsf key-0x0065 builder the provider uses
 *                              for the field-B one-liner (vapscan_vap_start).
 *
 * The three changes of the lane are asserted here:
 *   1. the plan order: vap_order_fix=0 = the historic R5 order (byte-
 *      identical, also cross-checked against the unmodified base tree by
 *      tools/run-kat.sh), vap_order_fix=1 = the key-0x0064 VAP create
 *      group AFTER desc_table/dfs_mode/ap_chan and BEFORE the AP config
 *      frames;
 *   2. the param gates: 0/1 accepted, >1 refused, 1 requires
 *      beacon_static=1 and vap_start_g0=1;
 *   3. the G1/G2 bind gate: u32[mctx+0x4B8] && u32[mctx+0x4B0] with the
 *      bounded 300 ms retry (open / retry / refuse);
 *   4. field B: the key-0x0065 header byte 3 carries the module index
 *      (default 0 = the committed 40-byte R5 KAT, unchanged).
 *
 * No vendor byte, no device access, no kernel header: pure C99.
 */
#include "hi5622_scan_logic.h"
#include "hi5622_vap_start_g0.h"
#include "vapstart_frames.h"

#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static unsigned int checks;
static unsigned int failures;

static void check(int ok, const char *what)
{
	checks++;
	if (!ok) {
		failures++;
		printf("FAIL %s\n", what);
	} else {
		printf("PASS %s\n", what);
	}
}

/* ------------------------------------------------------------------ */
/* the plan order                                                      */
/* ------------------------------------------------------------------ */

#define PLANBUF 512u

struct plan_parm {
	unsigned int enabled, vap_start, vap_start_g0, desc_table, dfs_mode;
	unsigned int band_start, vap_set_mac, set_mode_event, vap_state_syn;
	unsigned int chan_tx_cali, plan_chan_first, vap_order_fix;
};

static unsigned int plan_string(const struct plan_parm *pp, char *buf,
				size_t cap)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i;
	size_t off = 0;

	n = hi5622_beacon_plan(pp->enabled, pp->vap_start,
			       pp->vap_start_g0, pp->desc_table,
			       pp->dfs_mode, pp->band_start, pp->vap_set_mac,
			       pp->set_mode_event, pp->vap_state_syn,
			       pp->chan_tx_cali, pp->plan_chan_first,
			       pp->vap_order_fix, plan,
			       HI5622_BEACON_STEP_MAX);
	buf[0] = 0;
	for (i = 0; i < n; i++) {
		const char *name = hi5622_beacon_step_name(plan[i]);
		int wrote = snprintf(buf + off, cap > off ? cap - off : 0,
				     "%s%s", i ? " " : "", name);

		if (wrote < 0 || (size_t)wrote >= cap - off)
			break;
		off += (size_t)wrote;
	}
	return n;
}

static const struct plan_parm plan_all_on = {
	1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u
};

static void check_plan(const char *tag, struct plan_parm pp,
		       const char *expect)
{
	char buf[PLANBUF];
	char what[PLANBUF + 64];

	plan_string(&pp, buf, sizeof(buf));
	snprintf(what, sizeof(what), "plan %s = '%s'", tag, expect);
	if (strcmp(buf, expect)) {
		failures++;
		printf("FAIL %s (got '%s')\n", what, buf);
		checks++;
		return;
	}
	check(1, what);
}

static void test_plan_order(void)
{
	struct plan_parm pp;
	char buf[PLANBUF];
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i, i_add = 0, i_chan = 0, i_ssid = 0, i_g0 = 0;
	int seen_add = 0, seen_chan = 0, seen_ssid = 0, seen_g0 = 0;

	/* --- fix=0: the historic R5 order, unchanged ------------------- */
	check_plan("fix0/all-on", plan_all_on,
		   "vap_add vap_set_mac vap_set_mode vap_state_syn desc_table "
		   "dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval "
		   "vap_start_g0 band_start ap_vap_start");
	/* the create is still step 1 (the pre-fix behaviour) */
	pp = plan_all_on;
	pp.vap_order_fix = 0u;
	plan_string(&pp, buf, sizeof(buf));
	check(strstr(buf, "vap_add") == buf,
	      "plan fix0: the first step is vap_add (historic R5 order)");

	/* --- fix=1: the create group after the channel bring-up ------- */
	pp = plan_all_on;
	pp.vap_order_fix = HI5622_BEACON_ORDER_FIX_MAX;
	check_plan("fix1/all-on", pp,
		   "desc_table dfs_mode ap_chan chan_tx_cali vap_add "
		   "vap_set_mac vap_set_mode vap_state_syn ap_ssid ap_cfg "
		   "bcn_interval vap_start_g0 band_start ap_vap_start");
	/* positional assertions, independent of the exact string above */
	plan_string(&pp, buf, sizeof(buf));
	n = hi5622_beacon_plan(pp.enabled, pp.vap_start, pp.vap_start_g0,
			       pp.desc_table, pp.dfs_mode, pp.band_start,
			       pp.vap_set_mac, pp.set_mode_event,
			       pp.vap_state_syn, pp.chan_tx_cali,
			       pp.plan_chan_first, pp.vap_order_fix, plan,
			       HI5622_BEACON_STEP_MAX);
	for (i = 0; i < n; i++) {
		switch (plan[i]) {
		case HI5622_BEACON_STEP_VAP_ADD: i_add = i; seen_add = 1; break;
		case HI5622_BEACON_STEP_CHAN: i_chan = i; seen_chan = 1; break;
		case HI5622_BEACON_STEP_SSID: i_ssid = i; seen_ssid = 1; break;
		case HI5622_BEACON_STEP_VAP_START_G0: i_g0 = i; seen_g0 = 1; break;
		default: break;
		}
	}
	check(seen_add && seen_chan && seen_ssid && seen_g0,
	      "plan fix1: vap_add/ap_chan/ap_ssid/vap_start_g0 are all present");
	check(seen_add && seen_chan && i_chan < i_add,
	      "plan fix1: vap_add comes AFTER ap_chan (the band object's publish word is live at the create)");
	check(seen_add && seen_ssid && i_add < i_ssid,
	      "plan fix1: vap_add comes BEFORE ap_ssid/ap_cfg (the create precedes the AP config frames)");
	check(seen_add && seen_g0 && i_add < i_g0,
	      "plan fix1: vap_add comes BEFORE vap_start_g0 (the 0x0065 sees the bound ctx)");
	check(i_add == i_chan + 2u,
	      "plan fix1: vap_add is the first step after ap_chan + its chan_tx_cali companion");

	/* --- minimal switch sets ------------------------------------- */
	memset(&pp, 0, sizeof(pp));
	pp.enabled = 1u;
	check_plan("fix0/minimal", pp, "vap_add ap_chan ap_ssid ap_cfg");
	pp.vap_order_fix = HI5622_BEACON_ORDER_FIX_MAX;
	check_plan("fix1/minimal", pp, "ap_chan vap_add ap_ssid ap_cfg");
	memset(&pp, 0, sizeof(pp));
	pp.enabled = 1u;
	pp.vap_order_fix = HI5622_BEACON_ORDER_FIX_MAX;
	pp.vap_start_g0 = 1u;
	pp.desc_table = 1u;
	check_plan("fix1/vap_start_g0", pp,
		   "desc_table ap_chan vap_add ap_ssid ap_cfg bcn_interval "
		   "vap_start_g0");

	/* --- plan_chan_first=1 (the hoisted channel step) ------------ */
	pp = plan_all_on;
	pp.plan_chan_first = 1u;
	check_plan("fix0/chan-first", pp,
		   "vap_add vap_set_mac vap_set_mode vap_state_syn ap_chan "
		   "chan_tx_cali desc_table dfs_mode ap_ssid ap_cfg "
		   "bcn_interval vap_start_g0 band_start ap_vap_start");
	pp.vap_order_fix = HI5622_BEACON_ORDER_FIX_MAX;
	check_plan("fix1/chan-first", pp,
		   "ap_chan chan_tx_cali desc_table dfs_mode vap_add "
		   "vap_set_mac vap_set_mode vap_state_syn ap_ssid ap_cfg "
		   "bcn_interval vap_start_g0 band_start ap_vap_start");

	/* --- disabled plan ------------------------------------------- */
	pp = plan_all_on;
	pp.enabled = 0u;
	pp.vap_order_fix = HI5622_BEACON_ORDER_FIX_MAX;
	check(hi5622_beacon_plan(0u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u,
				 1u, plan, HI5622_BEACON_STEP_MAX) == 0u,
	      "plan enabled=0 returns 0 steps (legacy path untouched)");
}

/* ------------------------------------------------------------------ */
/* the fail-closed parameter gate                                      */
/* ------------------------------------------------------------------ */

static void test_param_gate(void)
{
	check(hi5622_beacon_order_fix_check(0u, 0u, 0u) == 0,
	      "param: vap_order_fix=0 accepted without any vendor ladder (default inert)");
	check(hi5622_beacon_order_fix_check(0u, 1u, 1u) == 0,
	      "param: vap_order_fix=0 accepted with beacon_static=1 vap_start_g0=1");
	check(hi5622_beacon_order_fix_check(1u, 1u, 1u) == 0,
	      "param: vap_order_fix=1 accepted with beacon_static=1 vap_start_g0=1");
	check(hi5622_beacon_order_fix_check(1u, 0u, 1u) == -EINVAL,
	      "param: vap_order_fix=1 REFUSED without beacon_static=1");
	check(hi5622_beacon_order_fix_check(1u, 1u, 0u) == -EINVAL,
	      "param: vap_order_fix=1 REFUSED without vap_start_g0=1");
	check(hi5622_beacon_order_fix_check(2u, 1u, 1u) == -EINVAL,
	      "param: vap_order_fix=2 REFUSED (fail closed, never guessed)");
	check(hi5622_beacon_order_fix_check(0xffffffffu, 1u, 1u) == -EINVAL,
	      "param: vap_order_fix=0xffffffff REFUSED (fail closed)");
}

/* ------------------------------------------------------------------ */
/* the G1/G2 bind gate                                                 */
/* ------------------------------------------------------------------ */

static void test_bind_gate(void)
{
	u32 words[][2] = {
		{ 0u, 0u },
		{ 0x0015e570u, 0u },
		{ 0u, 0x00175a18u },
		{ 0x0015e570u, 0x00175a18u },
	};
	char what[160];
	unsigned int k;

	check(hi5622_vap_start_g0_bind_gate(0x0015e570u, 0x00175a18u, 0u) == 0,
	      "bind gate: both words live -> 0 (the 0x0065 may be posted)");
	for (k = 0; k < 3u; k++) {
		snprintf(what, sizeof(what),
			 "bind gate: b4b8=0x%08x b4b0=0x%08x at 0 ms -> -EAGAIN (bounded retry)",
			 words[k][0], words[k][1]);
		check(hi5622_vap_start_g0_bind_gate(words[k][0], words[k][1],
						    0u) == -EAGAIN, what);
	}
	/* the 300 ms budget: retry at 0,10,...,290 (30 polls), refuse at 300 */
	check(hi5622_vap_start_g0_bind_gate(0u, 0u, 290u) == -EAGAIN,
	      "bind gate: a zero word at 290 ms still retries (budget not spent)");
	check(hi5622_vap_start_g0_bind_gate(0u, 0u,
			HI5622_VAP_START_G0_BIND_WAIT_MS) == -EIO,
	      "bind gate: a zero word at the 300 ms bound -> -EIO (fail closed, no 0x0065)");
	check(HI5622_VAP_START_G0_BIND_WAIT_MS == 300u,
	      "bind gate: the bounded wait is 300 ms");
	{
		unsigned int waited = 0u, polls = 0u;
		int rc = -EAGAIN;

		while (rc == -EAGAIN) {
			rc = hi5622_vap_start_g0_bind_gate(0u, 0u, waited);
			if (rc == -EAGAIN) {
				polls++;
				waited += HI5622_VAP_START_G0_BIND_POLL_MS;
			}
		}
		check(rc == -EIO && waited == 300u && polls == 30u,
		      "bind gate: the full retry sequence is 30 polls x 10 ms = 300 ms, then -EIO");
	}
	{
		unsigned int waited = 0u;
		int rc = -EAGAIN;
		u32 b4b8 = 0u, b4b0 = 0u;

		while (rc == -EAGAIN) {
			if (waited == 40u) {	/* the bind lands on the 5th poll */
				b4b8 = 0x0015e570u;
				b4b0 = 0x00175a18u;
			}
			rc = hi5622_vap_start_g0_bind_gate(b4b8, b4b0, waited);
			if (rc == -EAGAIN)
				waited += HI5622_VAP_START_G0_BIND_POLL_MS;
		}
		check(rc == 0 && waited == 40u,
		      "bind gate: a late bind (40 ms) opens the gate and the 0x0065 is posted");
	}
	check(strstr(hi5622_vap_start_g0_bind_verdict(0x0015e570u, 0x00175a18u),
		     "OPEN") != NULL,
	      "bind verdict: both live = OPEN");
	check(strstr(hi5622_vap_start_g0_bind_verdict(0u, 0u), "CLOSED") != NULL,
	      "bind verdict: both zero = CLOSED");
	check(strstr(hi5622_vap_start_g0_bind_verdict(0u, 0x00175a18u), "G1") !=
	      NULL,
	      "bind verdict: b4b8 zero names the G1 word");
	check(strstr(hi5622_vap_start_g0_bind_verdict(0x0015e570u, 0u), "G2") !=
	      NULL,
	      "bind verdict: b4b0 zero names the G2 word");
}

/* ------------------------------------------------------------------ */
/* the 40-byte key-0x0065 wire KAT + field B                           */
/* ------------------------------------------------------------------ */

static const char kat40[] =
	"000100002800010000005a5a0000000001000000"
	"65000c00000100000000000000000000ffffffff";

static int hexeq(const u8 *b, size_t n, const char *hex)
{
	size_t i;
	char tmp[3];

	if (strlen(hex) != n * 2u)
		return 0;
	for (i = 0; i < n; i++) {
		tmp[0] = hex[2u * i];
		tmp[1] = hex[2u * i + 1u];
		tmp[2] = 0;
		if ((unsigned)strtoul(tmp, NULL, 16) != b[i])
			return 0;
	}
	return 1;
}

static void test_vap_start_wire(void)
{
	struct hi5622_vap_start_g0_plan plan;
	struct vsf_frame f;
	struct vsf_vap_start gp;
	u8 wire[128], base[128];
	size_t len = 0, base_len = 0;
	unsigned int k;
	char what[160];

	/* the gated plan step's builder (hi5622_vap_start_g0.c) */
	memset(&plan, 0, sizeof(plan));
	plan.post = 1;
	plan.module = 0u;
	plan.band = 0u;
	plan.state = HI5622_VAP_START_G0_STATE;
	check(hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &plan) == 0 &&
	      len == 40u && hexeq(wire, len, kat40),
	      "wire KAT: hi5622_vap_start_g0_build == the committed 40-byte 0x0065 (module 0 / band 0) unchanged");

	/* the provider's builder (vapstart_frames.c via vapscan_vap_start) */
	vsf_vap_start_defaults(&gp);
	gp.dst = 0u;
	gp.channel = 0u;
	gp.cfg_a = 0u;
	gp.cfg_b = 0u;
	gp.field_b = 0u;
	check(gp.field_b == 0u,
	      "field B: vsf_vap_start_defaults() leaves field_b = 0 (the pre-fix provider bug source)");
	check(vsf_build_vap_start(&f, &gp) == 0 &&
	      vsf_frame_export(&f, wire, sizeof(wire), &len) == 0 &&
	      len == 40u && hexeq(wire, len, kat40),
	      "wire KAT: the provider's vsf builder == the committed 40-byte 0x0065 at field_b=module=0 (byte-identical)");
	memcpy(base, wire, len);
	base_len = len;
	for (k = 1u; k <= VSF_MODULE_MAX; k++) {
		size_t i;
		int same = 1;

		gp.field_b = (u8)k;
		check(vsf_build_vap_start(&f, &gp) == 0 &&
		      vsf_frame_export(&f, wire, sizeof(wire), &len) == 0 &&
		      len == base_len && wire[3] == (u8)k,
		      "field B: hdr[3] == the module index (non-zero)");
		for (i = 0; i < len && same; i++)
			if (i != 3u && wire[i] != base[i])
				same = 0;
		snprintf(what, sizeof(what),
			 "field B: module index %u changes ONLY hdr[3] (byte 3)", k);
		check(same, what);
	}
	gp.field_b = (u8)(VSF_MODULE_MAX + 1u);
	check(vsf_build_vap_start(&f, &gp) == -EINVAL,
	      "field B: an out-of-range module index is refused fail-closed (-EINVAL)");
}

int main(void)
{
	printf("vaporder host KAT - wifi-vap-order lane (device-free)\n");
	test_plan_order();
	test_param_gate();
	test_bind_gate();
	test_vap_start_wire();
	printf("----\n%u checks, %u failures\n", checks, failures);
	return failures ? 1 : 0;
}
