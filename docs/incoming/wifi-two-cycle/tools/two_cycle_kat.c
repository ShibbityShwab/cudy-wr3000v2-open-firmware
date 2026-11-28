/* two_cycle_kat.c - device-free KAT/selftest for the wifi-two-cycle lane
 * (Hi5622V100 clean-room driver, Cudy WR3000 v2.0, 2026-11-28).
 *
 * Compiles the portable decision code exactly as it ships in the kernel
 * module:
 *   hi5622_bind_cycle.c  - the two-cycle parameter gate, the band-object
 *                          address formula, the pure bind-cycle decision and
 *                          the sysfs status/verdict strings;
 *   hi5622_scan_logic.c  - hi5622_beacon_plan(), the ordering contract that
 *                          must gain exactly ONE bind_cycle step before
 *                          vap_start_g0 when vap_two_cycle=1 and stay
 *                          byte-identical when it is 0.
 *
 * The lane's claims asserted here:
 *   1. the parameter gates: 0/1 accepted; >1 refused; 1 requires
 *      beacon_static=1 and vap_start_g0=1;
 *   2. the plan order: bind_cycle sits directly after bcn_interval and
 *      directly before vap_start_g0; the create group stays at plan step 1
 *      (the original order the channel worker needs); the default plan has
 *      no bind_cycle for ANY knob combination;
 *   3. the write values: for the skipped-bind signature
 *      u32[mctx+0x4B0] = u32[bandobj+0x1A00] and u32[mctx+0x4B8] = bandobj
 *      (band0 = 0x15CA08, band1 = 0x15E570) plus the band-VAP list append
 *      (count 1, entry = the module index); the already-bound state is a
 *      no-op; the inconsistent states fail closed without a write;
 *   4. the recipe host phys (0x407D1C10 / 0x407D1C08 for the R5 ctx
 *      0x00119758) and the verdict strings.
 *
 * No vendor byte, no device access, no kernel header: pure C99.
 */
#include "hi5622_scan_logic.h"
#include "hi5622_bind_cycle.h"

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
/* 1. the parameter gates                                             */
/* ------------------------------------------------------------------ */
static void kat_param_gates(void)
{
	check(hi5622_bind_cycle_check(0u, 1u, 1u) == 0,
	      "param gate: vap_two_cycle=0 accepted");
	check(hi5622_bind_cycle_check(1u, 1u, 1u) == 0,
	      "param gate: vap_two_cycle=1 accepted with beacon_static=1 and vap_start_g0=1");
	check(hi5622_bind_cycle_check(1u, 0u, 1u) == -EINVAL,
	      "param gate: vap_two_cycle=1 refused without beacon_static=1");
	check(hi5622_bind_cycle_check(1u, 1u, 0u) == -EINVAL,
	      "param gate: vap_two_cycle=1 refused without vap_start_g0=1");
	check(hi5622_bind_cycle_check(2u, 1u, 1u) == -EINVAL,
	      "param gate: vap_two_cycle=2 refused (fail closed, never guessed)");
}

/* ------------------------------------------------------------------ */
/* 2. the band-object formula                                         */
/* ------------------------------------------------------------------ */
static void kat_bandobj(void)
{
	check(hi5622_bind_cycle_bandobj(0u) == 0x15ca08u,
	      "bandobj: band 0 = 0x15CA08 (committed boot-gate decode)");
	check(hi5622_bind_cycle_bandobj(1u) == 0x15e570u,
	      "bandobj: band 1 = 0x15E570 (bench-live F2/G6a/R5 band object)");
	check(hi5622_bind_cycle_bandobj(2u) == 0u,
	      "bandobj: band 2 = 0 (refused, only two bands exist)");
	check(hi5622_bind_cycle_bandobj(1u) - hi5622_bind_cycle_bandobj(0u) ==
	      0x1b68u, "bandobj: the table stride is 0x1B68");
}

/* ------------------------------------------------------------------ */
/* 3. the plan order                                                  */
/* ------------------------------------------------------------------ */
#define PLANBUF 640u

struct plan_parm {
	unsigned int enabled, vap_start, vap_start_g0, desc_table, dfs_mode;
	unsigned int band_start, vap_set_mac, set_mode_event, vap_state_syn;
	unsigned int chan_tx_cali, plan_chan_first, vap_order_fix;
	unsigned int vap_two_cycle;
};

static unsigned int plan_string(const struct plan_parm *pp, char *buf,
				size_t cap)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i;
	size_t off = 0;

	n = hi5622_beacon_plan(pp->enabled, pp->vap_start, pp->vap_start_g0,
			       pp->desc_table, pp->dfs_mode, pp->band_start,
			       pp->vap_set_mac, pp->set_mode_event,
			       pp->vap_state_syn, pp->chan_tx_cali,
			       pp->plan_chan_first, pp->vap_order_fix,
			       pp->vap_two_cycle, plan,
			       HI5622_BEACON_STEP_MAX);
	buf[0] = 0;
	for (i = 0; i < n; i++) {
		const char *name = hi5622_beacon_step_name(plan[i]);
		int wrote = snprintf(buf + off, cap > off ? cap - off : 0,
				     "%s%s", i ? " " : "", name);

		if (wrote < 0)
			break;
		off += (size_t)wrote;
		if (off >= cap) {
			buf[cap - 1] = 0;
			break;
		}
	}
	return n;
}

static void all_on(struct plan_parm *pp)
{
	memset(pp, 0, sizeof(*pp));
	pp->enabled = 1u;
	pp->vap_start = 1u;
	pp->vap_start_g0 = 1u;
	pp->desc_table = 1u;
	pp->dfs_mode = 1u;
	pp->band_start = 1u;
	pp->vap_set_mac = 1u;
	pp->set_mode_event = 1u;
	pp->vap_state_syn = 1u;
	pp->chan_tx_cali = 1u;
	pp->plan_chan_first = 0u;
}

static int step_index(unsigned int n, const u8 *plan, u8 want)
{
	unsigned int i;

	for (i = 0; i < n; i++)
		if (plan[i] == want)
			return (int)i;
	return -1;
}

static void kat_plan_order(void)
{
	char buf[PLANBUF];
	struct plan_parm pp;
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, mask, combos = 0u;
	int i_enc, i_bind, i_g0, i_add;

	/* the default (vap_two_cycle=0) full-knob plan: the historic R5 order,
	 * the create group as plan steps 1..4 */
	all_on(&pp);
	pp.vap_two_cycle = 0u;
	pp.vap_order_fix = 0u;
	plan_string(&pp, buf, sizeof(buf));
	check(strcmp(buf,
		     "vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start") == 0,
	      "plan: vap_two_cycle=0 = the historic R5 order, byte-identical");

	/* the two-cycle plan: the same order + exactly one bind_cycle step
	 * directly after bcn_interval and directly before vap_start_g0 */
	pp.vap_two_cycle = 1u;
	plan_string(&pp, buf, sizeof(buf));
	check(strcmp(buf,
		     "vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval bind_cycle vap_start_g0 band_start ap_vap_start") == 0,
	      "plan: vap_two_cycle=1 = the original order + one bind_cycle directly before vap_start_g0");

	n = hi5622_beacon_plan(pp.enabled, pp.vap_start, pp.vap_start_g0,
			       pp.desc_table, pp.dfs_mode, pp.band_start,
			       pp.vap_set_mac, pp.set_mode_event,
			       pp.vap_state_syn, pp.chan_tx_cali,
			       pp.plan_chan_first, pp.vap_order_fix,
			       pp.vap_two_cycle, plan, HI5622_BEACON_STEP_MAX);
	i_enc = step_index(n, plan, HI5622_BEACON_STEP_BCN_INTERVAL);
	i_bind = step_index(n, plan, HI5622_BEACON_STEP_BIND_CYCLE);
	i_g0 = step_index(n, plan, HI5622_BEACON_STEP_VAP_START_G0);
	i_add = step_index(n, plan, HI5622_BEACON_STEP_VAP_ADD);
	check(n == 15u, "plan: the two-cycle full line is 15 steps");
	check(i_bind == i_enc + 1, "plan: bind_cycle is directly AFTER bcn_interval");
	check(i_bind == i_g0 - 1, "plan: bind_cycle is directly BEFORE vap_start_g0");
	check(i_add == 0, "plan: the key-0x0064 create group stays at plan step 1 (original order)");

	/* the default-inertness sweep: with vap_two_cycle=0 NO plan contains
	 * bind_cycle, for every knob combination */
	for (mask = 0u; mask < (1u << 11); mask++) {
		memset(&pp, 0, sizeof(pp));
		pp.enabled = !!(mask & 0x001u);
		pp.vap_start = !!(mask & 0x002u);
		pp.vap_start_g0 = !!(mask & 0x004u);
		pp.desc_table = !!(mask & 0x008u);
		pp.dfs_mode = !!(mask & 0x010u);
		pp.band_start = !!(mask & 0x020u);
		pp.vap_set_mac = !!(mask & 0x040u);
		pp.set_mode_event = !!(mask & 0x080u);
		pp.vap_state_syn = !!(mask & 0x100u);
		pp.chan_tx_cali = !!(mask & 0x200u);
		pp.plan_chan_first = !!(mask & 0x400u);
		pp.vap_two_cycle = 0u;
		n = hi5622_beacon_plan(pp.enabled, pp.vap_start,
				       pp.vap_start_g0, pp.desc_table,
				       pp.dfs_mode, pp.band_start,
				       pp.vap_set_mac, pp.set_mode_event,
				       pp.vap_state_syn, pp.chan_tx_cali,
				       pp.plan_chan_first, 0u, 0u, plan,
				       HI5622_BEACON_STEP_MAX);
		if (step_index(n, plan, HI5622_BEACON_STEP_BIND_CYCLE) >= 0)
			break;
		combos++;
	}
	check(combos == (1u << 11),
	      "plan: vap_two_cycle=0 never emits bind_cycle (2048/2048 combinations)");

	/* and with vap_two_cycle=1 the step is present exactly once whenever
	 * the plan is enabled - independent of every other knob */
	combos = 0u;
	for (mask = 0u; mask < (1u << 11); mask++) {
		unsigned int i, cnt = 0u;

		memset(&pp, 0, sizeof(pp));
		pp.enabled = !!(mask & 0x001u);
		pp.vap_start = !!(mask & 0x002u);
		pp.vap_start_g0 = !!(mask & 0x004u);
		pp.desc_table = !!(mask & 0x008u);
		pp.dfs_mode = !!(mask & 0x010u);
		pp.band_start = !!(mask & 0x020u);
		pp.vap_set_mac = !!(mask & 0x040u);
		pp.set_mode_event = !!(mask & 0x080u);
		pp.vap_state_syn = !!(mask & 0x100u);
		pp.chan_tx_cali = !!(mask & 0x200u);
		pp.plan_chan_first = !!(mask & 0x400u);
		pp.vap_two_cycle = 1u;
		pp.vap_order_fix = 0u;
		n = hi5622_beacon_plan(pp.enabled, pp.vap_start,
				       pp.vap_start_g0, pp.desc_table,
				       pp.dfs_mode, pp.band_start,
				       pp.vap_set_mac, pp.set_mode_event,
				       pp.vap_state_syn, pp.chan_tx_cali,
				       pp.plan_chan_first, 0u, 1u, plan,
				       HI5622_BEACON_STEP_MAX);
		for (i = 0; i < n; i++)
			if (plan[i] == HI5622_BEACON_STEP_BIND_CYCLE)
				cnt++;
		if (pp.enabled ? (cnt == 1u) : (cnt == 0u))
			combos++;
	}
	check(combos == (1u << 11),
	      "plan: vap_two_cycle=1 emits exactly one bind_cycle (2048/2048 combinations)");

	check(HI5622_BEACON_STEP_MAX == 16,
	      "plan: the step enum grew by exactly one (MAX 15 -> 16)");
	check(strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_BIND_CYCLE),
		     "bind_cycle") == 0,
	      "plan: the step name is bind_cycle");
}

/* ------------------------------------------------------------------ */
/* 4. the bind-cycle write values                                     */
/* ------------------------------------------------------------------ */
#define FIRE_MCTX	0x00119758u	/* the R5 module ctx */
#define FIRE_PUB1	0x00175a18u	/* the band-1 published per-link */
#define FIRE_PUB0	0x00174bf0u	/* the band-0 published per-link */

static void kat_bind_values(void)
{
	struct hi5622_bind_cycle_plan bp;
	int rc;

	/* the fired R5 signature: the create's conditional bind was SKIPPED
	 * (b4b8==0, empty band-VAP list) after the publish went live */
	memset(&bp, 0, sizeof(bp));
	rc = hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				   FIRE_PUB1, &bp);
	check(rc == 0, "bind: the skipped-bind signature decides (rc=0)");
	check(bp.write, "bind: the skipped-bind signature requires a write");
	check(bp.write_list, "bind: the skipped-bind signature completes the band-VAP list");
	check(bp.write_b4b0 == FIRE_PUB1,
	      "bind: u32[mctx+0x4B0] = u32[bandobj+0x1A00] = 0x00175A18 (CA 0x44BBC)");
	check(bp.write_b4b8 == 0x15e570u,
	      "bind: u32[mctx+0x4B8] = bandobj = 0x0015E570 (CA 0x44BC2)");
	check(bp.write_count == 1u, "bind: u8[bandobj+0x12] = 1 (one band-VAP entry)");
	check(bp.write_entry == 0u, "bind: u8[bandobj+0] = the module index (0)");
	check(bp.bandobj == 0x15e570u && bp.mctx == FIRE_MCTX &&
	      bp.published == FIRE_PUB1,
	      "bind: the decision carries the live state it was made from");

	/* band 0 uses the 2.4 GHz object and the band-0 publish */
	memset(&bp, 0, sizeof(bp));
	rc = hi5622_bind_cycle_plan(0u, 0u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				   FIRE_PUB0, &bp);
	check(rc == 0 && bp.write && bp.write_b4b8 == 0x15ca08u &&
	      bp.write_b4b0 == FIRE_PUB0,
	      "bind: band 0 writes bandobj 0x0015CA08 and the band-0 publish 0x00174BF0");

	/* the module index becomes the list entry (a non-zero VAP index) */
	memset(&bp, 0, sizeof(bp));
	rc = hi5622_bind_cycle_plan(5u, 1u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				   FIRE_PUB1, &bp);
	check(rc == 0 && bp.write_entry == 5u,
	      "bind: a VAP index 5 create completes entry byte 5");

	/* the create DID bind in this boot: a clean no-op, no device write */
	memset(&bp, 0, sizeof(bp));
	rc = hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, FIRE_PUB1, 0x15e570u,
				   1u, 0u, FIRE_PUB1, &bp);
	check(rc == 0 && !bp.write && !bp.write_list,
	      "bind: the already-bound state (b4b8/b4b0 live, count=1) is a no-op");

	/* bound band object but the per-link store missing: complete the pair
	 * only (the list is already right) */
	memset(&bp, 0, sizeof(bp));
	rc = hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0u, 0x15e570u, 1u,
				   0u, FIRE_PUB1, &bp);
	check(rc == 0 && bp.write && !bp.write_list &&
	      bp.write_b4b0 == FIRE_PUB1 && bp.write_b4b8 == 0x15e570u,
	      "bind: a missing per-link store with a bound band object is repaired without touching the list");

	/* the publish word is not live yet: poll (-EAGAIN) */
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0u, 0u, 0u, 0u, 0u,
				     &bp) == -EAGAIN,
	      "bind: a zero publish word returns -EAGAIN (bounded poll)");

	/* the fail-closed set: every inconsistent state refuses with -EIO */
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, FIRE_PUB1, 0x15ca08u,
				     1u, 0u, FIRE_PUB1, &bp) == -EIO,
	      "bind: a ctx bound to the OTHER band object refuses (-EIO)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0xdeadbeefu,
				     0x15e570u, 1u, 0u, FIRE_PUB1,
				     &bp) == -EIO,
	      "bind: a repointed per-link (b4b0 != published) refuses (-EIO)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, FIRE_PUB1, 0x15e570u,
				     2u, 0u, FIRE_PUB1, &bp) == -EIO,
	      "bind: a double band-VAP list (count=2) refuses (-EIO)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0u, 0u, 1u, 4u,
				     FIRE_PUB1, &bp) == -EIO,
	      "bind: a list entry without the bind refuses (-EIO)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0x12345678u, 0u, 0u,
				     0u, FIRE_PUB1, &bp) == -EIO,
	      "bind: a partial bind pair refuses (-EIO)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 1u, 0u, 0u, 0u, 0u, 0u, FIRE_PUB1,
				     &bp) == -ENODEV,
	      "bind: an unresolved module ctx refuses (-ENODEV)");
	memset(&bp, 0, sizeof(bp));
	check(hi5622_bind_cycle_plan(0u, 2u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				     FIRE_PUB1, &bp) == -EINVAL,
	      "bind: an invalid band refuses (-EINVAL)");
	check(hi5622_bind_cycle_plan(0x13u, 1u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				     FIRE_PUB1, &bp) == -EINVAL,
	      "bind: a module index > 0x12 refuses (-EINVAL)");
	check(hi5622_bind_cycle_plan(0u, 1u, FIRE_MCTX, 0u, 0u, 0u, 0u,
				     FIRE_PUB1, NULL) == -EINVAL,
	      "bind: a NULL plan refuses (-EINVAL)");

	/* the R5 recipe host phys: 0x40000000 + 0x6b8000 + ctx + off */
	{
		u32 host = 0x40000000u + 0x6b8000u + FIRE_MCTX;

		check(host + HI5622_BIND_CYCLE_MCTX_LINK_OFF == 0x407d1c08u,
		      "host phys: u32[mctx+0x4B0] = 0x407D1C08 (recipe G2)");
		check(host + HI5622_BIND_CYCLE_MCTX_BAND_OBJ_OFF == 0x407d1c10u,
		      "host phys: u32[mctx+0x4B8] = 0x407D1C10 (recipe G1)");
		check(0x40000000u + 0x6b8000u + 0x15e570u +
		      HI5622_BIND_CYCLE_BANDOBJ_PUBLISHED_OFF == 0x40817f70u,
		      "host phys: u32[bandobj+0x1A00] = 0x40817F70 (recipe publish)");
	}

	/* the verdict strings are stable and distinct */
	{
		struct hi5622_bind_cycle_plan noop, skip;

		memset(&noop, 0, sizeof(noop));
		memset(&skip, 0, sizeof(skip));
		skip.write = true;
		skip.write_list = true;
		check(strstr(hi5622_bind_cycle_verdict(0, &noop),
			     "already bound") != NULL,
		      "verdict: the no-op line says 'already bound'");
		check(strstr(hi5622_bind_cycle_verdict(0, &skip),
			     "SKIPPED") != NULL,
		      "verdict: the completion line names the skipped create bind");
		check(hi5622_bind_cycle_verdict(-EIO, &skip)[0] != 0,
		      "verdict: the fail-closed line is non-empty");
	}
}

/* ------------------------------------------------------------------ */
/* 5. the sysfs status line                                           */
/* ------------------------------------------------------------------ */
static void kat_status_line(void)
{
	char buf[256];

	memset(buf, 0, sizeof(buf));
	check(hi5622_bind_cycle_status_line(0u, 0u, -ENODATA, 0u, 0u, 0u,
					    buf, sizeof(buf)) > 0 &&
	      strstr(buf, "param=0 (off)") && strstr(buf, "order=orig"),
	      "status: the default line says off/orig");
	memset(buf, 0, sizeof(buf));
	check(hi5622_bind_cycle_status_line(1u, 1u, 0, 1u, 0u, 0u, buf,
					    sizeof(buf)) > 0 &&
	      strstr(buf, "param=1 (two-cycle)") &&
	      strstr(buf, "order=orig") && strstr(buf, "writes=1"),
	      "status: the armed line says two-cycle + the forced original order");
	check(hi5622_bind_cycle_status_line(0u, 0u, 0, 0u, 0u, 0u, NULL,
					    0) == -EINVAL,
	      "status: a NULL buffer refuses");
}

int main(void)
{
	printf("== wifi-two-cycle host KAT (lane wifi-two-cycle, 2026-11-28)\n");
	printf("== pure sources: hi5622_bind_cycle.c + hi5622_scan_logic.c\n");
	kat_param_gates();
	kat_bandobj();
	kat_plan_order();
	kat_bind_values();
	kat_status_line();
	printf("\n%d checks, %u failures\n", checks, failures);
	if (failures) {
		printf("KAT: FAIL\n");
		return 1;
	}
	printf("KAT: ALL PASS\n");
	return 0;
}
