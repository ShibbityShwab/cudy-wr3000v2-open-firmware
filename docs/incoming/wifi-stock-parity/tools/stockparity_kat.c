/*
 * stockparity_kat.c - host KAT for the wifi-stock-parity lane.
 *
 * Compiles the SAME portable sources the kernel module compiles:
 *   tree/hi5622_stock_parity.c     (the new rung: width map + 0x015D builder)
 *   tree/hi5622_vap_fsm.c          (key 0x0069 set_mode_event / 0x0073)
 *   tree/hi5622_vap_start_g0.c     (key 0x0065 VAP start)
 *   tree/hi5622_ap_frames.c        (key 0x0124 channel body)
 *   tree/hi5622_scan_logic.c       (the AP-start plan order)
 * and asserts the literal wire bytes / plan order / fail-closed gates:
 *   1. the 0x0069 body {0A,00,02,00} and the 0x0065 body
 *      {00,0A,00,02,...} for bw = 2 (the stock 2.4 GHz 20 MHz values);
 *   2. the 0x0124 body[1] = the stock channel-width enum (1 / 7);
 *   3. the FSM order: early {3}, then the late 0x0124 re-post + 0x015D +
 *      {1} immediately before the 0x0065;
 *   4. the DEFAULT IDENTITY: stock_parity = 0 leaves every historic byte and
 *      step exactly as the accepted artifact (and the rung's parameter
 *      defaults to 0 in the kernel source).
 * C99, no kernel.  Lane wifi-stock-parity, 2026-11-28.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ap_frames.h"
#include "hi5622_scan_logic.h"
#include "hi5622_stock_parity.h"
#include "hi5622_vap_fsm.h"
#include "hi5622_vap_start_g0.h"

static int pass_n, fail_n;

static void check(int cond, const char *what)
{
	if (cond) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s\n", what);
	}
}

static void check_u32(unsigned int got, unsigned int want, const char *what)
{
	if (got == want) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got %u, want %u)\n", what, got, want);
	}
}

static void check_i32(int got, int want, const char *what)
{
	if (got == want) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got %d, want %d)\n", what, got, want);
	}
}

static void check_bytes(const u8 *got, const u8 *want, unsigned int n,
			const char *what)
{
	unsigned int i;

	if (memcmp(got, want, n) == 0) {
		pass_n++;
		return;
	}
	fail_n++;
	printf("FAIL: %s\n  got :", what);
	for (i = 0; i < n; i++)
		printf(" %02x", got[i]);
	printf("\n  want:");
	for (i = 0; i < n; i++)
		printf(" %02x", want[i]);
	printf("\n");
}

/* The g0-id1 family body starts at wire offset 24 (12-B HCC header + 8-B
 * token + key u16 + len u16); the key is at 20, the length at 22. */
#define WIRE_BODY_OFF	24u
#define WIRE_KEY_OFF	20u
#define WIRE_LEN_OFF	22u

static unsigned int wire_get16(const u8 *w, unsigned int off)
{
	return (unsigned int)w[off] | ((unsigned int)w[off + 1u] << 8);
}

/* =====================================================================
 * 1. the width mapping: the stock's two observed pairs only
 * ===================================================================*/
static int plan_ok(unsigned int width, struct hi5622_stock_parity_plan *out)
{
	/* A52: bw20_zero=0 keeps the accepted-line 20 MHz pair (2/1). */
	return hi5622_stock_parity_plan(1u, width, 0u, 1u, 1u, 1u, 1u, 1u, 0u,
					0u, 0u, out);
}

static void kat_width_map(void)
{
	struct hi5622_stock_parity_plan p;
	int rc;

	memset(&p, 0, sizeof(p));
	rc = plan_ok(HI5622_SP_WIDTH_20, &p);
	check_i32(rc, 0, "width 20: plan accepted");
	check(p.enabled, "width 20: rung enabled");
	check_u32(p.mode_bw, 2u, "width 20: mode bw byte = 2 (stock 2.4/20)");
	check_u32(p.chan_bw, 1u, "width 20: channel enum byte = 1 (stock)");
	check_u32(p.early_state, 3u, "width 20: early FSM state = 3");
	check_u32(p.late_state, 1u, "width 20: late AP-UP state = 1");

	memset(&p, 0, sizeof(p));
	rc = plan_ok(HI5622_SP_WIDTH_80, &p);
	check_i32(rc, 0, "width 80: plan accepted");
	check_u32(p.mode_bw, 7u, "width 80: mode bw byte = 7 (stock 5G/80)");
	check_u32(p.chan_bw, 7u, "width 80: channel enum byte = 7 (stock)");

	/* Every width the stock capture never showed is refused, never guessed. */
	{
		static const unsigned int bad[] = { 0u /*20_NOHT*/, 2u /*40*/,
						    4u /*80P80*/, 5u /*160*/,
						    6u /*5 MHz*/, 7u /*10 MHz*/ };
		unsigned int i;

		for (i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
			memset(&p, 0, sizeof(p));
			rc = plan_ok(bad[i], &p);
			check_i32(rc, -EOPNOTSUPP,
				  "stock-unobserved width refused (-EOPNOTSUPP)");
			check(!p.enabled, "refused width leaves the rung disabled");
		}
	}

	/* Default identity: stock_parity = 0 never consults the width, never
	 * fails on it, and yields an all-zero disabled decision. */
	{
		struct hi5622_stock_parity_plan d;

		memset(&d, 0xff, sizeof(d));
		rc = hi5622_stock_parity_plan(0u, 2u /*40 MHz*/, 0u, 0u, 0u, 0u,
					      0u, 0u, 0u, 0u, 0u, &d);
		check_i32(rc, 0, "stock_parity=0: plan returns 0 for any width");
		check(!d.enabled, "stock_parity=0: rung disabled");
		check_u32(d.mode_bw, 0u, "stock_parity=0: mode bw byte 0");
		check_u32(d.chan_bw, 0u, "stock_parity=0: channel enum byte 0");
		check_u32(d.early_state, 0u, "stock_parity=0: no forced early state");
		check_u32(d.late_state, 0u, "stock_parity=0: no late state");
	}
	/* NULL out is refused. */
	check_i32(hi5622_stock_parity_plan(0u, 1u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
					   0u, 0u, NULL),
		  -EINVAL, "NULL plan refused");
}

/* =====================================================================
 * 2. the fail-closed rung gate (stock_parity itself + the whole flow)
 * ===================================================================*/
static int gate(unsigned int sp, unsigned int bs, unsigned int vsg,
		unsigned int sme, unsigned int fsm, unsigned int vss,
		unsigned int s4, unsigned int vof, unsigned int v2c)
{
	return hi5622_stock_parity_check(sp, bs, vsg, sme, fsm, vss, s4, vof,
					 v2c);
}

static void kat_gate(void)
{
	check_i32(gate(0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u), 0,
		  "gate: stock_parity=0 valid regardless of the flow");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u), 0,
		  "gate: the full stock flow accepted");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u), 0,
		  "gate: vap_state_syn=1 (the accepted MLME line) accepted");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 3u, 0u, 0u, 0u), 0,
		  "gate: vap_state_syn=3 (explicit) accepted");
	check_i32(gate(2u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u), -EINVAL,
		  "gate: stock_parity=2 refused");
	check_i32(gate(1u, 0u, 1u, 1u, 1u, 0u, 0u, 0u, 0u), -EINVAL,
		  "gate: needs beacon_static=1");
	check_i32(gate(1u, 1u, 0u, 1u, 1u, 0u, 0u, 0u, 0u), -EINVAL,
		  "gate: needs vap_start_g0=1 (the 0x0065 writer)");
	check_i32(gate(1u, 1u, 1u, 0u, 1u, 0u, 0u, 0u, 0u), -EINVAL,
		  "gate: needs set_mode_event!=0 (the 0x0069 writer)");
	check_i32(gate(1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u, 0u), -EINVAL,
		  "gate: needs vap_start_fsm_mode!=0 (the mode must survive)");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 0u, 1u, 0u, 0u), -EINVAL,
		  "gate: the state-4 rung conflicts (the stock late state is 1)");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 0u, 0u, 1u, 0u), -EINVAL,
		  "gate: vap_order_fix conflicts with the parity order");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 1u), -EINVAL,
		  "gate: vap_two_cycle conflicts with the parity order");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 2u, 0u, 0u, 0u), -EINVAL,
		  "gate: vap_state_syn=2 conflicts with the stock states");
	check_i32(gate(1u, 1u, 1u, 1u, 1u, 4u, 0u, 0u, 0u), -EINVAL,
		  "gate: vap_state_syn=4 conflicts with the stock states");
}

/* =====================================================================
 * 3. the 0x0069 set_mode_event body: {mode, band, bw, 0}
 * ===================================================================*/
static void kat_set_mode_body(void)
{
	static const u8 want20[4] = { 0x0au, 0x00u, 0x02u, 0x00u };
	static const u8 want80[4] = { 0x0au, 0x01u, 0x07u, 0x00u };
	static const u8 want_default[4] = { 0x0au, 0x00u, 0x00u, 0x00u };
	struct hi5622_vap_set_mode_plan p;
	u8 wire[128];
	size_t len = 0;
	int rc;

	/* The stock 2.4 GHz 20 MHz body: HE mode 10, band 0, bw 2. */
	rc = hi5622_vap_set_mode_plan(1u, 1u, 0u, 0u,
				      HI5622_VAP_FSM_MODE_HE, 2u, &p);
	check_i32(rc, 0, "0x0069: plan accepted (2.4/20)");
	check(p.post, "0x0069: post armed");
	check_u32(p.bw, 2u, "0x0069: plan bw = 2");
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0069: build accepted");
	check_u32((unsigned int)len, HI5622_VAP_SET_MODE_WIRE_LEN,
		  "0x0069: wire length 32");
	check_u32(wire_get16(wire, 4u), 0x0020u, "0x0069: total field 0x20");
	check_u32(wire_get16(wire, WIRE_KEY_OFF),
		  HI5622_VAP_SET_MODE_KEY, "0x0069: key 0x0069");
	check_u32(wire_get16(wire, WIRE_LEN_OFF), 4u, "0x0069: body len 4");
	check_bytes(wire + WIRE_BODY_OFF, want20, 4u,
		    "0x0069: stock 2.4/20 body {0A,00,02,00}");
	check_bytes(wire + WIRE_BODY_OFF + 4u,
		    (const u8 *)"\xff\xff\xff\xff", 4u,
		    "0x0069: inherited 4 x FF tail");

	/* The stock 5 GHz 80 MHz body: mode 10, band 1, bw 7. */
	rc = hi5622_vap_set_mode_plan(1u, 1u, 1u, 0u,
				      HI5622_VAP_FSM_MODE_HE, 7u, &p);
	check_i32(rc, 0, "0x0069: plan accepted (5G/80)");
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0069: 5G build accepted");
	check_bytes(wire + WIRE_BODY_OFF, want80, 4u,
		    "0x0069: stock 5G/80 body {0A,01,07,00}");

	/* DEFAULT IDENTITY: bw = 0 keeps the historic body byte. */
	rc = hi5622_vap_set_mode_plan(1u, 1u, 0u, 0u,
				      HI5622_VAP_FSM_MODE_HE, 0u, &p);
	check_i32(rc, 0, "0x0069: default-bw plan accepted");
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0069: default-bw build accepted");
	check_bytes(wire + WIRE_BODY_OFF, want_default, 4u,
		    "0x0069: default body {0A,00,00,00} (byte-identical)");

	/* Fail closed: the mode must be one of the derived values. */
	rc = hi5622_vap_set_mode_plan(1u, 1u, 0u, 0u, 0u, 2u, &p);
	check_i32(rc, -ENOENT, "0x0069: underivable mode refused (-ENOENT)");
}

/* =====================================================================
 * 4. the 0x0065 VAP-start body[3]: the same stock bandwidth byte
 * ===================================================================*/
static void kat_vap_start_body(void)
{
	static const u8 want20[12] = { 0x00u, 0x0au, 0x00u, 0x02u, 0u, 0u, 0u,
				       0u, 0u, 0u, 0u, 0u };
	static const u8 want80[12] = { 0x00u, 0x0au, 0x01u, 0x07u, 0u, 0u, 0u,
				       0u, 0u, 0u, 0u, 0u };
	static const u8 want_default[12] = { 0x00u, 0x0au, 0x00u, 0x00u, 0u,
					    0u, 0u, 0u, 0u, 0u, 0u, 0u };
	struct hi5622_vap_start_g0_plan p;
	u8 wire[128];
	size_t len = 0;
	int rc;

	rc = hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u, 2u, &p);
	check_i32(rc, 0, "0x0065: plan accepted (2.4/20)");
	check_u32(p.bw, 2u, "0x0065: plan bw = 2");
	p.state = HI5622_VAP_FSM_MODE_HE;	/* the vap_start_fsm_mode=1 mode */
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0065: build accepted");
	check_u32((unsigned int)len, HI5622_VAP_START_G0_WIRE_LEN,
		  "0x0065: wire length 40");
	check_u32(wire_get16(wire, 4u), 0x0028u, "0x0065: total field 0x28");
	check_u32(wire_get16(wire, WIRE_KEY_OFF),
		  HI5622_VAP_START_G0_KEY, "0x0065: key 0x0065");
	check_u32(wire_get16(wire, WIRE_LEN_OFF), 12u, "0x0065: body len 12");
	check_bytes(wire + WIRE_BODY_OFF, want20, 12u,
		    "0x0065: stock 2.4/20 body {00,0A,00,02,cookie 0}");

	rc = hi5622_vap_start_g0_plan(1u, 1u, 1u, 0u, 7u, &p);
	check_i32(rc, 0, "0x0065: 5G/80 plan accepted");
	p.state = HI5622_VAP_FSM_MODE_HE;
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0065: 5G build accepted");
	check_bytes(wire + WIRE_BODY_OFF, want80, 12u,
		    "0x0065: stock 5G/80 body {00,0A,01,07,cookie 0}");

	/* DEFAULT IDENTITY: bw = 0 keeps the historic body[3] = 0. */
	rc = hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u, 0u, &p);
	check_i32(rc, 0, "0x0065: default-bw plan accepted");
	p.state = HI5622_VAP_FSM_MODE_HE;
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &p);
	check_i32(rc, 0, "0x0065: default-bw build accepted");
	check_bytes(wire + WIRE_BODY_OFF, want_default, 12u,
		    "0x0065: default body {00,0A,00,00,cookie 0} (byte-identical)");

	/* Fail closed: the step still needs the beacon_static ladder. */
	rc = hi5622_vap_start_g0_plan(1u, 0u, 0u, 0u, 2u, &p);
	check_i32(rc, -EINVAL, "0x0065: no beacon_static ladder refused");
}

/* =====================================================================
 * 5. the 0x0124 channel body[1]: the stock channel-width enum
 * ===================================================================*/
static void kat_chan_body(void)
{
	struct haf_ap_params hp;
	struct haf_frame f;
	int rc;

	memset(&hp, 0, sizeof(hp));
	hp.carrier = HAF_CARRIER_G0_ID1;
	hp.band = 0u;
	hp.channel = 6u;
	hp.vap_id = 0u;
	hp.module = 0u;
	hp.dst = 0u;

	/* Stock 2.4 ch6 20 MHz: {00,01,06,00}. */
	hp.chan_bw = 1u;
	memset(&f, 0, sizeof(f));
	rc = haf_build_chan_frame(&f, &hp);
	check_i32(rc, 0, "0x0124: build accepted (20 MHz)");
	check_u32((unsigned int)f.len, 32u, "0x0124: wire length 32");
	check_u32(wire_get16(f.buf, WIRE_KEY_OFF), 0x0124u,
		  "0x0124: key 0x0124");
	check_u32(f.buf[WIRE_BODY_OFF + 0u], 0u, "0x0124: body[0] band 0");
	check_u32(f.buf[WIRE_BODY_OFF + 1u], 1u,
		  "0x0124: body[1] = 1 (stock 20 MHz channel enum)");
	check_u32(f.buf[WIRE_BODY_OFF + 2u], 6u, "0x0124: body[2] channel 6");
	check_u32(f.buf[WIRE_BODY_OFF + 3u], 0u, "0x0124: body[3] 0");

	/* Stock 5G 80 MHz: body[1] = 7. */
	hp.band = 1u;
	hp.channel = 36u;
	hp.chan_bw = 7u;
	memset(&f, 0, sizeof(f));
	rc = haf_build_chan_frame(&f, &hp);
	check_i32(rc, 0, "0x0124: build accepted (80 MHz)");
	check_u32(f.buf[WIRE_BODY_OFF + 1u], 7u,
		  "0x0124: body[1] = 7 (stock 80 MHz channel enum)");

	/* DEFAULT IDENTITY: chan_bw = 0 keeps the historic vap_id byte. */
	memset(&f, 0, sizeof(f));
	hp.band = 0u;
	hp.channel = 6u;
	hp.vap_id = 0u;
	hp.chan_bw = 0u;
	rc = haf_build_chan_frame(&f, &hp);
	check_i32(rc, 0, "0x0124: default build accepted");
	check_u32(f.buf[WIRE_BODY_OFF + 1u], 0u,
		  "0x0124: default body[1] = vap_id 0 (byte-identical)");

	/* Fail closed: only the two stock-observed enums ride body[1]. */
	hp.chan_bw = 2u;
	check_i32(haf_build_chan_frame(&f, &hp), -EINVAL,
		  "0x0124: unobserved enum 2 refused");
	hp.chan_bw = 6u;
	check_i32(haf_build_chan_frame(&f, &hp), -EINVAL,
		  "0x0124: unobserved enum 6 refused");
}

/* =====================================================================
 * 6. the new 0x015D 40 M-intolerance sync frame
 * ===================================================================*/
static void kat_40m_frame(void)
{
	static const u8 want20[4] = { 0x01u, 0x00u, 0x00u, 0x00u };
	static const u8 want80[4] = { 0x07u, 0x00u, 0x00u, 0x00u };
	u8 wire[128];
	size_t len = 0;
	int rc;

	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u, 1u);
	check_i32(rc, 0, "0x015D: build accepted (20 MHz)");
	check_u32((unsigned int)len, HI5622_SP_40M_WIRE_LEN,
		  "0x015D: wire length 32");
	check_u32(wire_get16(wire, 4u), 0x0020u, "0x015D: total field 0x20");
	check_u32(wire_get16(wire, WIRE_KEY_OFF), 0x015du, "0x015D: key 0x015D");
	check_u32(wire_get16(wire, WIRE_LEN_OFF), 4u, "0x015D: body len 4");
	check_u32(wire[0], 0u, "0x015D: header group 0");
	check_u32(wire[1], 1u, "0x015D: header id 1");
	check_u32(wire[16], 1u, "0x015D: inherited token byte");
	check_bytes(wire + WIRE_BODY_OFF, want20, 4u,
		    "0x015D: stock 2.4 body {01,00,00,00}");
	check_bytes(wire + WIRE_BODY_OFF + 4u,
		    (const u8 *)"\xff\xff\xff\xff", 4u,
		    "0x015D: inherited 4 x FF tail");

	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u, 7u);
	check_i32(rc, 0, "0x015D: build accepted (80 MHz)");
	check_bytes(wire + WIRE_BODY_OFF, want80, 4u,
		    "0x015D: stock 5G/80 body {07,00,00,00}");

	/* Fail closed: bad enum, bad module, short buffer, NULL. */
	check_i32(hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u,
						2u),
		  -EINVAL, "0x015D: unobserved enum refused");
	check_i32(hi5622_stock_parity_40m_build(wire, sizeof(wire), &len,
						0x13u, 1u),
		  -EINVAL, "0x015D: module outside the table refused");
	check_i32(hi5622_stock_parity_40m_build(wire, 16u, &len, 0u, 1u),
		  -ENOSPC, "0x015D: short buffer refused");
	check_i32(hi5622_stock_parity_40m_build(NULL, sizeof(wire), &len, 0u,
						1u),
		  -EINVAL, "0x015D: NULL wire refused");
}

/* =====================================================================
 * 7. the FSM order: early {3} + the late channel re-post/0x015D/{1}
 *    immediately before the 0x0065
 * ===================================================================*/
/* The accepted wifi-ap-mlme H2 load line's plan-relevant values. */
static unsigned int plan_steps(u8 *out, unsigned int stock_parity,
			       unsigned int vap_state_syn)
{
	return hi5622_beacon_plan(1u, /* enabled */
				  1u, /* vap_start (the legacy ap_vap_start) */
				  1u, /* vap_start_g0 */
				  1u, /* desc_table */
				  1u, /* dfs_mode */
				  1u, /* band_start */
				  1u, /* vap_set_mac */
				  1u, /* set_mode_event (derive) */
				  vap_state_syn,
				  0u, /* state4_post_start */
				  1u, /* chan_tx_cali */
				  0u, /* plan_chan_first */
				  0u, /* vap_order_fix */
				  0u, /* vap_two_cycle */
				  stock_parity, out,
				  HI5622_BEACON_STEP_MAX);
}

static void kat_fsm_order(void)
{
	u8 plan[HI5622_BEACON_STEP_MAX];
	unsigned int n, i;
	int i_repost = -1, i_40m = -1, i_up = -1, i_start = -1;
	int i_early = -1;

	/* DEFAULT IDENTITY: stock_parity=0 yields the exact historic order -
	 * the three new steps are absent and the early state step is present
	 * because the accepted line carries vap_state_syn=1. */
	n = plan_steps(plan, 0u, 1u);
	{
		static const u8 want[] = {
			HI5622_BEACON_STEP_VAP_ADD,
			HI5622_BEACON_STEP_VAP_SET_MAC,
			HI5622_BEACON_STEP_VAP_SET_MODE,
			HI5622_BEACON_STEP_VAP_STATE_SYN,
			HI5622_BEACON_STEP_DESC_TABLE,
			HI5622_BEACON_STEP_DFS_MODE,
			HI5622_BEACON_STEP_CHAN,
			HI5622_BEACON_STEP_CHAN_TX_CALI,
			HI5622_BEACON_STEP_SSID,
			HI5622_BEACON_STEP_AP_CFG,
			HI5622_BEACON_STEP_BCN_INTERVAL,
			HI5622_BEACON_STEP_VAP_START_G0,
			HI5622_BEACON_STEP_BAND_START,
			HI5622_BEACON_STEP_VAP_START,
		};

		check_u32(n, (unsigned int)(sizeof(want) / sizeof(want[0])),
			  "plan(default): step count is the historic one");
		check(n == sizeof(want) / sizeof(want[0]) &&
		      memcmp(plan, want, n) == 0,
		      "plan(default): the historic step sequence is unchanged");
	}
	for (i = 0; i < n; i++) {
		if (plan[i] == HI5622_BEACON_STEP_AP_CHAN_REPOST ||
		    plan[i] == HI5622_BEACON_STEP_40M_SYNC ||
		    plan[i] == HI5622_BEACON_STEP_VAP_STATE_SYN_UP)
			check(0, "plan(default): no stock-parity step present");
	}

	/* THE STOCK ORDER: stock_parity=1 inserts the three late steps
	 * immediately before the 0x0065, and the early state step stays. */
	n = plan_steps(plan, 1u, 1u);
	check_u32(n, 17u, "plan(stock parity): 17 steps");
	for (i = 0; i < n; i++) {
		switch (plan[i]) {
		case HI5622_BEACON_STEP_VAP_STATE_SYN:
			i_early = (int)i;
			break;
		case HI5622_BEACON_STEP_AP_CHAN_REPOST:
			i_repost = (int)i;
			break;
		case HI5622_BEACON_STEP_40M_SYNC:
			i_40m = (int)i;
			break;
		case HI5622_BEACON_STEP_VAP_STATE_SYN_UP:
			i_up = (int)i;
			break;
		case HI5622_BEACON_STEP_VAP_START_G0:
			i_start = (int)i;
			break;
		default:
			break;
		}
	}
	check(i_early >= 0, "plan(stock parity): the early key-0x0073 step present");
	check(i_repost >= 0 && i_40m >= 0 && i_up >= 0,
	      "plan(stock parity): the late channel re-post / 0x015D / {1} steps present");
	check(i_early >= 0 && i_repost > i_early,
	      "FSM order: the early state syn precedes the late transition");
	check(i_repost >= 0 && i_40m == i_repost + 1,
	      "FSM order: 0x015D follows the 0x0124 re-post");
	check(i_up >= 0 && i_up == i_40m + 1,
	      "FSM order: the {1} AP-UP state follows the 0x015D");
	check(i_start >= 0 && i_start == i_up + 1,
	      "FSM order: the 0x0065 VAP start is the VERY NEXT step after the {1}");
	check(i_repost >= 0 && i_repost < i_start &&
	      i_40m < i_start && i_up < i_start,
	      "FSM order: the whole late transition precedes the 0x0065");

	/* stock_parity=1 with vap_state_syn=0: the rung still posts the early
	 * {3} (the plan injects the step; the kernel poster forces state 3). */
	n = plan_steps(plan, 1u, 0u);
	{
		int found = 0;

		for (i = 0; i < n; i++)
			if (plan[i] == HI5622_BEACON_STEP_VAP_STATE_SYN)
				found = 1;
		check(found, "plan(stock parity, vap_state_syn=0): the early {3} step is injected");
	}
}

/* =====================================================================
 * 8. the kernel-source default identity (the parameter defaults to 0)
 * ===================================================================*/
static void kat_src_defaults(void)
{
	/* These checks are against the kernel file's source text: the rung's
	 * module parameter must be an UNINITIALISED unsigned int (C zero) with
	 * its module_param_named registration, and stock_parity must not be
	 * referenced with a non-zero default anywhere. */
	FILE *fp = fopen("hi5622_scan.c", "r");
	char line[512];
	int uninit = 0, parm = 0;

	if (!fp) {
		check(0, "default identity: hi5622_scan.c readable (run from the tree dir)");
		return;
	}
	while (fgets(line, sizeof(line), fp)) {
		if (strstr(line, "static unsigned int hi5622_stock_parity;"))
			uninit++;
		if (strstr(line, "module_param_named(stock_parity, hi5622_stock_parity"))
			parm++;
	}
	fclose(fp);
	check_u32((unsigned int)uninit, 1u,
		  "default identity: hi5622_stock_parity is uninitialised (defaults to 0)");
	check_u32((unsigned int)parm, 1u,
		  "default identity: the stock_parity module_param_named is registered");
}

int main(void)
{
	printf("== wifi-stock-parity host KAT ==\n");
	kat_width_map();
	kat_gate();
	kat_set_mode_body();
	kat_vap_start_body();
	kat_chan_body();
	kat_40m_frame();
	kat_fsm_order();
	kat_src_defaults();
	printf("stockparity host KAT: %d passed, %d failed, %d total\n",
	       pass_n, fail_n, pass_n + fail_n);
	return fail_n ? 1 : 0;
}
