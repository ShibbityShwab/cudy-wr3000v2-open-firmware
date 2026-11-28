/* state4_kat.c - device-free KAT/selftest for the wifi-state4 lane
 * (Hi5622V100 clean-room driver, Cudy WR3000 v2.0, 2026-11-28).
 *
 * Compiles the portable decision code exactly as it ships in the kernel
 * module:
 *   hi5622_vap_fsm.c    - the key-0x0073 builder (unchanged 29-byte frame)
 *                         + the lane's new post-start decision
 *                         hi5622_vap_state4_plan(), its fail-closed gates
 *                         and the sysfs status line;
 *   hi5622_scan_logic.c - hi5622_beacon_plan(), the ordering contract that
 *                         must gain exactly ONE vap_state_syn4 step directly
 *                         after vap_start_g0 and directly before band_start /
 *                         ap_vap_start when state4_post_start=1, and stay
 *                         byte-identical when it is 0.
 *
 * The lane's claims asserted here:
 *   1. THE PARAMETER GATES: 0/1 accepted; >1 refused; 1 requires
 *      beacon_static=1, vap_start_g0=1 and a non-historic 0x0065 mode byte
 *      (vap_start_fsm_mode != 0); a module index above the table refused;
 *      NULL refused; param 0 never turns an unrelated knob into a refusal.
 *   2. THE FRAME BYTES: the 0x0073 body {4} frame is 29 B, key 0x0073,
 *      total 0x001d, body[24] = 4, tail ff ff ff ff - built by the EXISTING
 *      builder; the early state-1 frame is unchanged (body 1, same header).
 *   3. THE PLAN ORDER: with state4_post_start=1 the step is directly after
 *      vap_start_g0 and directly before band_start (or the trailing
 *      ap_vap_start when band_start is off); the existing vap_state_syn step
 *      stays where it is behind its own parameter; the full H1-line plan is
 *      the expected 15-step string; the step appears exactly once for every
 *      one of the 8192 knob combinations where the flow allows it and never
 *      when it does not; the enum grew by exactly one (MAX 16 -> 17).
 *   4. THE STATUS LINE strings.
 *
 * No vendor byte, no device access, no kernel header: pure C99.
 */
#include "hi5622_scan_logic.h"
#include "hi5622_vap_fsm.h"

#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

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
	struct hi5622_vap_state_syn_plan p;

	check(hi5622_vap_state4_plan(0u, 1u, 1u, 1u, 0u, &p) == 0 && !p.post,
	      "gate: state4_post_start=0 accepted, no frame");
	check(hi5622_vap_state4_plan(0u, 0u, 0u, 0u, 0u, &p) == 0 && !p.post,
	      "gate: =0 accepted regardless of the flow knobs (default inert)");
	check(hi5622_vap_state4_plan(0u, 0u, 0u, 0u, 0x13u, &p) == 0 && !p.post,
	      "gate: =0 never turns an unrelated bad knob into a refusal");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0u, &p) == 0 && p.post &&
	      p.state == 4u && p.module == 0u,
	      "gate: =1 accepted with beacon_static=1, vap_start_g0=1, mode byte 1 -> post body {4}");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 5u, 0u, &p) == 0 && p.post &&
	      p.state == 4u,
	      "gate: =1 accepted with the explicit HT mode byte 5");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 10u, 0u, &p) == 0 && p.post &&
	      p.state == 4u,
	      "gate: =1 accepted with the explicit HE mode byte 10");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0x05u, &p) == 0 &&
	      p.post && p.module == 5u,
	      "gate: =1 carries the module/field-B index through");
	check(hi5622_vap_state4_plan(2u, 1u, 1u, 1u, 0u, &p) == -EINVAL,
	      "gate: =2 refused (fail closed, never guessed)");
	check(hi5622_vap_state4_plan(0xffffffffu, 1u, 1u, 1u, 0u, &p) == -EINVAL,
	      "gate: =0xffffffff refused");
	check(hi5622_vap_state4_plan(1u, 0u, 1u, 1u, 0u, &p) == -EINVAL,
	      "gate: =1 refused without beacon_static=1");
	check(hi5622_vap_state4_plan(1u, 1u, 0u, 1u, 0u, &p) == -EINVAL,
	      "gate: =1 refused without the key-0x0065 step (vap_start_g0=1)");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 0u, 0u, &p) == -EINVAL,
	      "gate: =1 refused when the 0x0065 body[1] is the historic byte 1 (vap_start_fsm_mode=0)");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0x13u, &p) == -EINVAL,
	      "gate: =1 refused for a module index above the table (0x13)");
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0u, NULL) == -EINVAL,
	      "gate: NULL out refused");
	check(hi5622_vap_state4_plan(0u, 0u, 0u, 0u, 0u, NULL) == -EINVAL,
	      "gate: NULL out refused even when off");
	/* the existing early state-sync decision is unchanged */
	check(hi5622_vap_state_syn_plan(1u, 1u, 0u, &p) == 0 && p.post &&
	      p.state == 1u,
	      "unchanged: the early vap_state_syn=1 plan still posts state 1");
	check(hi5622_vap_state_syn_plan(0u, 1u, 0u, &p) == 0 && !p.post,
	      "unchanged: vap_state_syn=0 still posts nothing");
	check(hi5622_vap_state_syn_plan(8u, 1u, 0u, &p) == -EINVAL,
	      "unchanged: vap_state_syn=8 still refused");
}

/* ------------------------------------------------------------------ */
/* 2. the 0x0073 body-{4} frame bytes                                 */
/* ------------------------------------------------------------------ */
static void dump_frame(const char *tag, const u8 *b, size_t n)
{
	size_t i;

	printf("   %s (%zu B):", tag, n);
	for (i = 0; i < n; i++)
		printf(" %02x", b[i]);
	printf("\n");
}

static void kat_frame_bytes(void)
{
	/* the g0-id1 key-0x0073 frame: 12-B HCC header + 8-B preamble +
	 * key u16 + len u16 + body {state} + the inherited 4-byte ff tail. */
	static const u8 expect4[29] = {
		0x00, 0x01, 0x00, 0x00, 0x1d, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a, 0x00, 0x00, 0x00, 0x00,
		0x01, 0x00, 0x00, 0x00, 0x73, 0x00, 0x01, 0x00,
		0x04, 0xff, 0xff, 0xff, 0xff,
	};
	static const u8 expect1[29] = {
		0x00, 0x01, 0x00, 0x00, 0x1d, 0x00, 0x01, 0x00,
		0x00, 0x00, 0x5a, 0x5a, 0x00, 0x00, 0x00, 0x00,
		0x01, 0x00, 0x00, 0x00, 0x73, 0x00, 0x01, 0x00,
		0x01, 0xff, 0xff, 0xff, 0xff,
	};
	struct hi5622_vap_state_syn_plan p;
	u8 wire[64];
	size_t len = 0;
	int i;

	memset(wire, 0xa5, sizeof(wire));
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0u, &p) == 0 &&
	      hi5622_vap_state_syn_build(wire, sizeof(wire), &len, &p) == 0 &&
	      len == 29u,
	      "frame: the existing builder emits the 29-byte body-{4} frame");
	if (len == 29u) {
		dump_frame("0x0073 body {4}", wire, len);
		for (i = 0; i < 29; i++)
			if (wire[i] != expect4[i])
				break;
		check(i == 29, "frame: every one of the 29 body-{4} bytes is exact");
	}
	check(len == (size_t)HI5622_VAP_STATE_SYN_WIRE_LEN,
	      "frame: the total is HI5622_VAP_STATE_SYN_WIRE_LEN (29)");
	check(wire[0] == 0x00u && wire[1] == 0x01u && wire[2] == 0x00u,
	      "frame: the g0-id1 carrier header (group 0, id 1, fa 0)");
	check((wire[4] | ((u16)wire[5] << 8)) == 0x001du,
	      "frame: the total field at hdr+4 = 0x001D (29)");
	check((wire[20] | ((u16)wire[21] << 8)) == 0x0073u,
	      "frame: the key field at hdr+20 = 0x0073 (vap_state_syn)");
	check((wire[22] | ((u16)wire[23] << 8)) == 0x0001u,
	      "frame: the body length at hdr+22 = 1");
	check(wire[24] == 0x04u, "frame: body[0] = 4 (the AP-UP state)");
	check(wire[25] == 0xffu && wire[26] == 0xffu && wire[27] == 0xffu &&
	      wire[28] == 0xffu,
	      "frame: the inherited 4-byte 0xFF tail");
	check(HI5622_VAP_STATE_SYN_NODE_WORD1 == 0x001d6d2bu &&
	      HI5622_VAP_STATE_SYN_TOTAL_FIELD == 0x001du,
	      "frame: the SR node word1 (0x001D6D2B) / total field constants");
	/* the early state-1 step's frame must be byte-unchanged */
	memset(wire, 0xa5, sizeof(wire));
	len = 0;
	check(hi5622_vap_state_syn_plan(1u, 1u, 0u, &p) == 0 &&
	      hi5622_vap_state_syn_build(wire, sizeof(wire), &len, &p) == 0 &&
	      len == 29u,
	      "frame: the unchanged early state-1 frame still builds at 29 B");
	if (len == 29u) {
		dump_frame("0x0073 body {1} (early step, unchanged)", wire, len);
		for (i = 0; i < 29; i++)
			if (wire[i] != expect1[i])
				break;
		check(i == 29, "frame: the early state-1 frame is byte-unchanged");
	}
	/* field B (hdr[3]) carries the module index */
	memset(wire, 0, sizeof(wire));
	len = 0;
	check(hi5622_vap_state4_plan(1u, 1u, 1u, 1u, 0x07u, &p) == 0 &&
	      hi5622_vap_state_syn_build(wire, sizeof(wire), &len, &p) == 0 &&
	      wire[3] == 0x07u,
	      "frame: hdr[3] (field B) = the module index");
	check(hi5622_vap_state_syn_build(wire, 8u, &len, &p) == -ENOSPC,
	      "frame: a too-small buffer is refused (-ENOSPC)");
}

/* ------------------------------------------------------------------ */
/* 3. the plan order                                                  */
/* ------------------------------------------------------------------ */
#define PLANBUF 640u

struct plan_parm {
	unsigned int enabled, vap_start, vap_start_g0, desc_table, dfs_mode;
	unsigned int band_start, vap_set_mac, set_mode_event, vap_state_syn;
	unsigned int state4_post_start, chan_tx_cali, plan_chan_first;
	unsigned int vap_order_fix, vap_two_cycle;
};

static unsigned int plan_dump(const struct plan_parm *pp, u8 *plan)
{
	return hi5622_beacon_plan(pp->enabled, pp->vap_start,
				  pp->vap_start_g0, pp->desc_table,
				  pp->dfs_mode, pp->band_start,
				  pp->vap_set_mac, pp->set_mode_event,
				  pp->vap_state_syn, pp->state4_post_start,
				  pp->chan_tx_cali, pp->plan_chan_first,
				  pp->vap_order_fix, pp->vap_two_cycle,
				  plan, HI5622_BEACON_STEP_MAX);
}

static unsigned int plan_string(const struct plan_parm *pp, char *buf,
				size_t cap)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i;
	size_t off = 0;

	n = plan_dump(pp, plan);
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

static int step_index(const u8 *plan, unsigned int n, u8 step)
{
	unsigned int i;

	for (i = 0; i < n; i++)
		if (plan[i] == step)
			return (int)i;
	return -1;
}

static unsigned int step_count(const u8 *plan, unsigned int n, u8 step)
{
	unsigned int i, c = 0;

	for (i = 0; i < n; i++)
		if (plan[i] == step)
			c++;
	return c;
}

/* the H1 2.4 fire line's plan knobs (beacon_static=1, beacon_vap_start=1,
 * vap_start_g0=1, desc_table=1, dfs_mode=1, band_start=1, vap_set_mac=1,
 * set_mode_event=1, vap_state_syn=1, chan_tx_cali=1, plan_chan_first=0,
 * vap_order_fix=0, vap_two_cycle=0). */
static void h1_parms(struct plan_parm *pp, unsigned int state4)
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
	pp->state4_post_start = state4;
	pp->chan_tx_cali = 1u;
	pp->plan_chan_first = 0u;
	pp->vap_order_fix = 0u;
	pp->vap_two_cycle = 0u;
}

static void kat_plan_order(void)
{
	static const char h1_off[] =
		"vap_add vap_set_mac vap_set_mode vap_state_syn desc_table "
		"dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval "
		"vap_start_g0 band_start ap_vap_start";
	static const char h1_on[] =
		"vap_add vap_set_mac vap_set_mode vap_state_syn desc_table "
		"dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval "
		"vap_start_g0 vap_state_syn4 band_start ap_vap_start";
	struct plan_parm pp;
	u8 plan[HI5622_BEACON_STEP_MAX];
	char buf[PLANBUF];
	unsigned int n;
	int i4, i65, iband, ilast;
	int enabled, vap_start, vap_g0, desc, dfs, band, mac, mode, syn;
	int txcali, chanfirst, orderfix, two_cycle;
	unsigned int off_n, on_n, combos = 0;

	/* the exact H1-line plan, state4 off then on */
	h1_parms(&pp, 0u);
	n = plan_string(&pp, buf, sizeof(buf));
	check(n == 14u && strcmp(buf, h1_off) == 0,
	      "plan: the H1 2.4 line with state4_post_start=0 = the accepted 14-step plan (byte-identical)");
	h1_parms(&pp, 1u);
	n = plan_string(&pp, buf, sizeof(buf));
	check(n == 15u && strcmp(buf, h1_on) == 0,
	      "plan: the H1 2.4 line with state4_post_start=1 = the expected 15-step plan");
	check(strstr(buf, "vap_state_syn4") != NULL &&
	      strstr(buf, "vap_state_syn ") != NULL,
	      "plan: BOTH key-0x0073 steps are present (early state 1 + post-start state 4)");

	/* the position contract */
	h1_parms(&pp, 1u);
	n = plan_dump(&pp, plan);
	i4 = step_index(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4);
	i65 = step_index(plan, n, HI5622_BEACON_STEP_VAP_START_G0);
	iband = step_index(plan, n, HI5622_BEACON_STEP_BAND_START);
	check(i4 >= 0 && step_count(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4) == 1u,
	      "order: exactly one vap_state_syn4 step");
	check(i4 == i65 + 1,
	      "order: vap_state_syn4 is DIRECTLY AFTER vap_start_g0 (the 0x0065)");
	check(i4 + 1 == iband,
	      "order: vap_state_syn4 is DIRECTLY BEFORE band_start (the 0x0242)");
	/* with band_start off the step sits directly before ap_vap_start */
	pp.band_start = 0u;
	n = plan_dump(&pp, plan);
	i4 = step_index(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4);
	ilast = step_index(plan, n, HI5622_BEACON_STEP_VAP_START);
	check(i4 >= 0 && i4 + 1 == ilast,
	      "order: with band_start=0 the step is DIRECTLY BEFORE ap_vap_start");
	/* with the trailing ap_vap_start off it is the last step */
	pp.vap_start = 0u;
	n = plan_dump(&pp, plan);
	i4 = step_index(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4);
	check(i4 >= 0 && (unsigned int)i4 + 1u == n,
	      "order: with vap_start=0 the state-4 step is the LAST step");
	/* off: never present, and the accepted line keeps the state-1 step */
	pp.vap_start = 1u;
	pp.band_start = 1u;
	pp.state4_post_start = 0u;
	n = plan_dump(&pp, plan);
	check(step_count(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4) == 0u,
	      "order: state4_post_start=0 never emits the step");
	check(step_count(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN) == 1u,
	      "order: the existing state-1 sync step is unchanged (still early, behind its own param)");
	/* the flow gate inside the planner: no 0x0065 -> no state-4 step */
	pp.state4_post_start = 1u;
	pp.vap_start_g0 = 0u;
	n = plan_dump(&pp, plan);
	check(step_count(plan, n, HI5622_BEACON_STEP_VAP_STATE_SYN4) == 0u,
	      "order: state4_post_start=1 without the 0x0065 step emits no step");
	/* disabled plan stays empty */
	pp = (struct plan_parm){ .enabled = 0u, .state4_post_start = 1u };
	n = plan_dump(&pp, plan);
	check(n == 0u, "order: enabled=0 emits no plan at all");

	/* exhaustive: every knob combination */
	for (enabled = 0; enabled <= 1; enabled++)
	for (vap_start = 0; vap_start <= 1; vap_start++)
	for (vap_g0 = 0; vap_g0 <= 1; vap_g0++)
	for (desc = 0; desc <= 1; desc++)
	for (dfs = 0; dfs <= 1; dfs++)
	for (band = 0; band <= 1; band++)
	for (mac = 0; mac <= 1; mac++)
	for (mode = 0; mode <= 1; mode++)
	for (syn = 0; syn <= 1; syn++)
	for (txcali = 0; txcali <= 1; txcali++)
	for (chanfirst = 0; chanfirst <= 1; chanfirst++)
	for (orderfix = 0; orderfix <= 1; orderfix++)
	for (two_cycle = 0; two_cycle <= 1; two_cycle++) {
		struct plan_parm a = { .enabled = (unsigned)enabled,
			.vap_start = (unsigned)vap_start,
			.vap_start_g0 = (unsigned)vap_g0,
			.desc_table = (unsigned)desc,
			.dfs_mode = (unsigned)dfs,
			.band_start = (unsigned)band,
			.vap_set_mac = (unsigned)mac,
			.set_mode_event = (unsigned)mode,
			.vap_state_syn = (unsigned)syn,
			.state4_post_start = 0u,
			.chan_tx_cali = (unsigned)txcali,
			.plan_chan_first = (unsigned)chanfirst,
			.vap_order_fix = (unsigned)orderfix,
			.vap_two_cycle = (unsigned)two_cycle };
		u8 pl0[HI5622_BEACON_STEP_MAX], pl1[HI5622_BEACON_STEP_MAX];

		off_n = plan_dump(&a, pl0);
		a.state4_post_start = 1u;
		on_n = plan_dump(&a, pl1);
		combos++;
		if (step_count(pl0, off_n,
			       HI5622_BEACON_STEP_VAP_STATE_SYN4) != 0u) {
			printf("FAIL off-plan emitted the step at combo %u\n",
			       combos);
			failures++;
			return;
		}
		if (enabled && vap_g0) {
			int pos = step_index(pl1, on_n,
					     HI5622_BEACON_STEP_VAP_STATE_SYN4);
			int g65 = step_index(pl1, on_n,
					     HI5622_BEACON_STEP_VAP_START_G0);

			if (step_count(pl1, on_n,
				       HI5622_BEACON_STEP_VAP_STATE_SYN4) != 1u ||
			    on_n != off_n + 1u || pos != g65 + 1) {
				printf("FAIL on-plan missing/grew/misplaced at combo %u\n",
				       combos);
				failures++;
				return;
			}
		} else if (step_count(pl1, on_n,
				      HI5622_BEACON_STEP_VAP_STATE_SYN4) != 0u ||
			   on_n != off_n) {
			printf("FAIL no-flow plan changed at combo %u\n",
			       combos);
			failures++;
			return;
		}
	}
	checks++;
	printf("PASS order: exhaustive %u knob combinations - state4=0 never emits the step, state4=1 emits exactly one directly after vap_start_g0 (flow-gated)\n",
	       combos);

	/* the enum/name contract */
	check(HI5622_BEACON_STEP_VAP_STATE_SYN4 == 16 &&
	      HI5622_BEACON_STEP_MAX == 17,
	      "enum: the step enum grew by exactly one (MAX 16 -> 17)");
	check(strcmp(hi5622_beacon_step_name(HI5622_BEACON_STEP_VAP_STATE_SYN4),
		     "vap_state_syn4") == 0,
	      "enum: the step name is vap_state_syn4");
	check(strcmp(hi5622_beacon_step_name(0), "none") == 0,
	      "enum: the unknown step name is still 'none'");
}

/* ------------------------------------------------------------------ */
/* 4. the sysfs status line                                           */
/* ------------------------------------------------------------------ */
static void kat_status(void)
{
	char buf[256];
	int n;

	n = hi5622_vap_state4_status_line(0u, 1u, 1u, 1u, -ENODATA, 0u, 0u,
					  buf, sizeof(buf));
	check(n > 0 && strstr(buf, "vap_state4: param=0 (off)") != NULL,
	      "status: the default line says off");
	n = hi5622_vap_state4_status_line(1u, 1u, 1u, 1u, 0, 1u, 0u,
					  buf, sizeof(buf));
	check(n > 0 && strstr(buf, "param=1 (post-start state 4)") != NULL &&
	      strstr(buf, "posted=1") != NULL,
	      "status: the armed line says post-start state 4");
	n = hi5622_vap_state4_status_line(1u, 1u, 0u, 1u, -ENODATA, 0u, 0u,
					  buf, sizeof(buf));
	check(n > 0 && strstr(buf, "blocked") != NULL,
	      "status: a missing flow knob says blocked");
	n = hi5622_vap_state4_status_line(1u, 1u, 1u, 0u, -ENODATA, 0u, 0u,
					  buf, sizeof(buf));
	check(n > 0 && strstr(buf, "historic byte 1") != NULL,
	      "status: the historic 0x0065 mode byte says blocked");
	n = hi5622_vap_state4_status_line(9u, 1u, 1u, 1u, 0, 0u, 0u,
					  buf, sizeof(buf));
	check(n > 0 && strstr(buf, "invalid") != NULL,
	      "status: an invalid parameter says invalid");
	check(hi5622_vap_state4_status_line(0u, 1u, 1u, 1u, 0, 0u, 0u,
					    NULL, 0u) == -EINVAL,
	      "status: a NULL/zero buffer refuses");
}

int main(void)
{
	printf("== wifi-state4 host KAT (lane wifi-state4, 2026-11-28)\n");
	printf("== pure sources: hi5622_vap_fsm.c + hi5622_scan_logic.c\n");

	kat_param_gates();
	kat_frame_bytes();
	kat_plan_order();
	kat_status();

	printf("\n%u checks, %u failures\n", checks, failures);
	if (failures) {
		printf("KAT: FAIL\n");
		return 1;
	}
	printf("KAT: ALL PASS\n");
	return 0;
}
