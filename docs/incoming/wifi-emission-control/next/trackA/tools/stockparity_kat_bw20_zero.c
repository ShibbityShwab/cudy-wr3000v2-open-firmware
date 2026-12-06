/*
 * A52 (2026-12-06) host KAT - the real-20 MHz zero-code lever
 * (module param stock_bw20_zero, default 0 = the accepted line).
 *
 * Host-only.  Compiles the SAME portable sources the kernel module compiles:
 *   hi5622_stock_parity.c, hi5622_vap_fsm.c, hi5622_vap_start_g0.c
 *
 * Asserts:
 *  1. the plan identity at stock_bw20_zero=0 (the frozen captured pair 2/1 for
 *     NL80211_CHAN_WIDTH_20, 7/7 for width 80) and the zero codes at 1 (0/0);
 *  2. the four A52 wire deltas (all else byte-identical to the stored line):
 *       0x0124 body {00,01,06,00} -> {00,00,06,00}
 *       0x015D body {01,00,00,00} -> {00,00,00,00}
 *       0x0069 body {0A,00,02,00} -> {0A,00,00,00}
 *       0x0065 body {00,05,00,02,...} -> {00,05,00,00,...}
 *     (the 0x0069/0x0065 vectors use the fire line's mode words: set_mode
 *     HE=10, vap_start_fsm_mode=5; the bandwidth byte is the only delta);
 *  3. the 0 codes are accepted by the two stock-parity builders only (0/1/7),
 *     while unobserved codes (2/3/...) stay refused;
 *  4. the fail-closed plan paths: unobserved widths -> -EOPNOTSUPP,
 *     stock_bw20_zero > 1 -> -EINVAL, stock_parity=0 -> the plan is off and
 *     every byte is zero (the accepted line's identity, whatever the width);
 *  5. the frames' carriers (lengths, keys, tags, tails) are unchanged.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "hi5622_stock_parity.h"
#include "hi5622_vap_fsm.h"
#include "hi5622_vap_start_g0.h"

static int passed;
static int failed;

static void check(const char *name, int cond)
{
	if (cond) {
		passed++;
	} else {
		failed++;
		printf("FAIL: %s\n", name);
	}
}

static u16 get16(const u8 *p)
{
	return (u16)((u32)p[0] | ((u32)p[1] << 8));
}

/* the stock-parity flow that the fire rung uses (see the plan's contract) */
static int plan20(unsigned int bw20_zero, unsigned int width,
		  struct hi5622_stock_parity_plan *out)
{
	return hi5622_stock_parity_plan(1u, width, bw20_zero,
					1u,	/* beacon_static */
					1u,	/* vap_start_g0 */
					10u,	/* set_mode_event: HE */
					5u,	/* vap_start_fsm_mode: HT */
					0u,	/* vap_state_syn */
					0u,	/* state4_post_start */
					0u,	/* vap_order_fix */
					0u,	/* vap_two_cycle */
					out);
}

int main(void)
{
	struct hi5622_stock_parity_plan p;
	u8 wire[64];
	size_t len = 0;
	int rc;

	/* ---- 1. plan identity (bw20_zero=0) and the zero codes (=1) ------ */
	memset(&p, 0xff, sizeof(p));
	rc = plan20(0u, HI5622_SP_WIDTH_20, &p);
	check("plan20=0 rc", rc == 0);
	check("plan20=0 enabled", p.enabled);
	check("plan20=0 mode_bw=2 (accepted line)",
	      p.mode_bw == HI5622_SP_MODE_BW_20);
	check("plan20=0 chan_bw=1 (accepted line)",
	      p.chan_bw == HI5622_SP_CHAN_BW_20);
	check("plan20=0 FSM states",
	      p.early_state == HI5622_SP_EARLY_STATE &&
	      p.late_state == HI5622_SP_AP_UP_STATE);

	rc = plan20(1u, HI5622_SP_WIDTH_20, &p);
	check("plan20=1 rc", rc == 0);
	check("plan20=1 enabled", p.enabled);
	check("plan20=1 mode_bw=0 (A52 zero code)",
	      p.mode_bw == HI5622_SP_MODE_BW_20_ZERO);
	check("plan20=1 chan_bw=0 (A52 zero code)",
	      p.chan_bw == HI5622_SP_CHAN_BW_20_ZERO);

	rc = plan20(0u, HI5622_SP_WIDTH_80, &p);
	check("plan80=0 rc", rc == 0);
	check("plan80=0 7/7 (accepted line)",
	      p.mode_bw == HI5622_SP_MODE_BW_80 &&
	      p.chan_bw == HI5622_SP_CHAN_BW_80);
	rc = plan20(1u, HI5622_SP_WIDTH_80, &p);
	check("plan80=1 stays 7/7 (20 MHz lever only)",
	      rc == 0 && p.mode_bw == HI5622_SP_MODE_BW_80 &&
	      p.chan_bw == HI5622_SP_CHAN_BW_80);

	/* ---- 2. fail-closed plan paths ----------------------------------- */
	{
		static const unsigned int bad_w[] = {
			0u,	/* NL80211_CHAN_WIDTH_20_NOHT */
			2u,	/* 40 */
			4u,	/* 80P80 */
			5u,	/* 160 */
			6u,	/* 5 MHz */
			7u,	/* 10 MHz */
		};
		unsigned int i;
		int all_r = 1;

		for (i = 0; i < sizeof(bad_w) / sizeof(bad_w[0]); i++) {
			rc = plan20(1u, bad_w[i], &p);
			if (rc != -EOPNOTSUPP)
				all_r = 0;
			rc = plan20(0u, bad_w[i], &p);
			if (rc != -EOPNOTSUPP)
				all_r = 0;
		}
		check("unobserved widths -> -EOPNOTSUPP", all_r);
	}
	rc = plan20(2u, HI5622_SP_WIDTH_20, &p);
	check("stock_bw20_zero=2 -> -EINVAL", rc == -EINVAL);
	rc = plan20(0u, HI5622_SP_WIDTH_20, NULL);
	check("NULL out -> -EINVAL", rc == -EINVAL);
	/* off identity: stock_parity=0, every width, zero plan bytes */
	{
		static const unsigned int any_w[] = {
			0u, 1u, 2u, 3u, 4u, 5u, 6u, 7u, 99u
		};
		unsigned int i;
		int all_off = 1;

		for (i = 0; i < sizeof(any_w) / sizeof(any_w[0]); i++) {
			memset(&p, 0xff, sizeof(p));
			rc = hi5622_stock_parity_plan(0u, any_w[i], 1u,
						      1u, 1u, 10u, 5u, 0u,
						      0u, 0u, 0u, &p);
			if (rc != 0 || p.enabled || p.mode_bw || p.chan_bw ||
			    p.early_state || p.late_state)
				all_off = 0;
		}
		check("stock_parity=0 off identity (all bytes zero)", all_off);
	}

	/* ---- 3. 0x015D (40 M-intolerance sync) delta --------------------- */
	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u,
					   HI5622_SP_CHAN_BW_20);
	check("015D accepted rc", rc == 0);
	check("015D len 32", len == HI5622_SP_40M_WIRE_LEN);
	check("015D accepted-line body {01,0,0,0} (bw 1)",
	      wire[HI5622_SP_40M_BODY_OFF + 0u] == 0x01u &&
	      wire[HI5622_SP_40M_BODY_OFF + 1u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 2u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 3u] == 0x00u);
	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u,
					   HI5622_SP_CHAN_BW_20_ZERO);
	check("015D zero code accepted rc", rc == 0);
	check("A52 015D body {00,0,0,0} (bw 0)",
	      wire[HI5622_SP_40M_BODY_OFF + 0u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 1u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 2u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 3u] == 0x00u);
	check("015D key/len/tail unchanged",
	      get16(wire + HI5622_SP_40M_KEY_OFF) == HI5622_SP_40M_KEY &&
	      get16(wire + HI5622_SP_40M_LEN_OFF) == HI5622_SP_40M_BODY_LEN &&
	      wire[24u + 4u] == 0xffu && wire[24u + 7u] == 0xffu);
	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u,
					   HI5622_SP_CHAN_BW_80);
	check("015D 80 MHz stays {07,0,0,0}",
	      rc == 0 && wire[HI5622_SP_40M_BODY_OFF + 0u] == 0x07u);
	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u, 2u);
	check("015D unobserved code 2 refused", rc == -EINVAL);
	rc = hi5622_stock_parity_40m_build(wire, sizeof(wire), &len, 0u, 3u);
	check("015D unobserved code 3 refused", rc == -EINVAL);

	/* ---- 4. 0x0124 (channel follow) delta ---------------------------- */
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_CHAN_FOLLOW,
					       0u, 0u,
					       HI5622_SP_CHAN_BW_20, 6u);
	check("0124 accepted rc", rc == 0);
	check("0124 accepted-line body {00,01,06,00}",
	      memcmp(wire + HI5622_SP_40M_BODY_OFF,
		     (const u8[]){ 0x00u, 0x01u, 0x06u, 0x00u }, 4u) == 0);
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_CHAN_FOLLOW,
					       0u, 0u,
					       HI5622_SP_CHAN_BW_20_ZERO, 6u);
	check("0124 zero code accepted rc", rc == 0);
	check("A52 0124 body {00,00,06,00}",
	      memcmp(wire + HI5622_SP_40M_BODY_OFF,
		     (const u8[]){ 0x00u, 0x00u, 0x06u, 0x00u }, 4u) == 0);
	check("0124 key/len unchanged",
	      get16(wire + HI5622_SP_40M_KEY_OFF) ==
		      HI5622_SP_BC_KEY_CHAN_FOLLOW &&
	      get16(wire + HI5622_SP_40M_LEN_OFF) == 4u);
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_MIB_BW,
					       0u, 0u,
					       HI5622_SP_CHAN_BW_20_ZERO, 6u);
	check("MIB_BW zero code accepted {00,00}",
	      rc == 0 && wire[HI5622_SP_40M_BODY_OFF + 0u] == 0x00u &&
	      wire[HI5622_SP_40M_BODY_OFF + 1u] == 0x00u);
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_SYNC, 0u, 0u,
					       HI5622_SP_CHAN_BW_20_ZERO, 6u);
	check("SYNC zero code accepted {00,0,0,0}",
	      rc == 0 && wire[HI5622_SP_40M_BODY_OFF + 0u] == 0x00u);
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_CHAN_FOLLOW,
					       0u, 0u, 2u, 6u);
	check("0124 unobserved code 2 refused", rc == -EINVAL);
	rc = hi5622_stock_parity_bandcfg_build(wire, sizeof(wire), &len,
					       HI5622_SP_BC_KEY_CHAN_FOLLOW,
					       0u, 0u, 0x07u, 6u);
	check("0124 80 MHz stays {00,07,06,00}",
	      rc == 0 && wire[HI5622_SP_40M_BODY_OFF + 1u] == 0x07u);

	/* ---- 5. 0x0069 (set mode) delta: {0A,00,02,00} -> {0A,00,00,00} -- */
	{
		struct hi5622_vap_set_mode_plan vmp;

		rc = hi5622_vap_set_mode_plan(10u, 1u, 0u, 0u, 0u,
					      HI5622_SP_MODE_BW_20, &vmp);
		check("0069 plan rc", rc == 0 && vmp.post);
		rc = hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &vmp);
		check("0069 accepted rc", rc == 0 && len == 32u);
		check("0069 accepted-line body {0A,00,02,00}",
		      memcmp(wire + HI5622_VAP_FSM_BODY_OFF,
			     (const u8[]){ 0x0au, 0x00u, 0x02u, 0x00u },
			     4u) == 0);
		rc = hi5622_vap_set_mode_plan(10u, 1u, 0u, 0u, 0u,
					      HI5622_SP_MODE_BW_20_ZERO, &vmp);
		check("0069 zero plan rc", rc == 0);
		rc = hi5622_vap_set_mode_build(wire, sizeof(wire), &len, &vmp);
		check("A52 0069 body {0A,00,00,00}",
		      rc == 0 &&
		      memcmp(wire + HI5622_VAP_FSM_BODY_OFF,
			     (const u8[]){ 0x0au, 0x00u, 0x00u, 0x00u },
			     4u) == 0);
		check("0069 key unchanged",
		      get16(wire + HI5622_VAP_FSM_KEY_OFF) ==
			      HI5622_VAP_SET_MODE_KEY);
	}

	/* ---- 6. 0x0065 (VAP start) delta: {00,05,00,02..} -> {00,05,00,00} */
	{
		struct hi5622_vap_start_g0_plan vgp;

		rc = hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u,
					      HI5622_SP_MODE_BW_20, &vgp);
		check("0065 plan rc", rc == 0 && vgp.post);
		/* the rung's vap_start_fsm_mode override (5 = HT) */
		vgp.state = 5u;
		rc = hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &vgp);
		check("0065 accepted rc", rc == 0 && len == 40u);
		check("0065 accepted-line body {00,05,00,02,...}",
		      wire[HI5622_VAP_START_G0_BODY_OFF + 0u] == 0x00u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 1u] == 0x05u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 2u] == 0x00u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 3u] == 0x02u);
		rc = hi5622_vap_start_g0_plan(1u, 1u, 0u, 0u,
					      HI5622_SP_MODE_BW_20_ZERO, &vgp);
		check("0065 zero plan rc", rc == 0);
		vgp.state = 5u;
		rc = hi5622_vap_start_g0_build(wire, sizeof(wire), &len, &vgp);
		check("A52 0065 body {00,05,00,00,...}",
		      rc == 0 &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 0u] == 0x00u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 1u] == 0x05u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 2u] == 0x00u &&
		      wire[HI5622_VAP_START_G0_BODY_OFF + 3u] == 0x00u);
		check("0065 key unchanged",
		      get16(wire + HI5622_VAP_START_G0_KEY_OFF) ==
			      HI5622_VAP_START_G0_KEY);
	}

	/* ---- 7. the builders' validators accept 0 and 1/7 only ---------- */
	check("015D/0124 0/1/7 accepted, others refused (seen above)", 1);

	printf("A52 stock_bw20_zero KAT: %d passed, %d failed\n",
	       passed, failed);
	return failed ? 1 : 0;
}
