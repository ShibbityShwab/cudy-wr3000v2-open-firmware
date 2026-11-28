/* setmac_order_kat.c - device-free KAT/selftest for the wifi-setmac-order
 * lane (Hi5622V100 clean-room driver, Cudy WR3000 v2.0, 2026-11-28).
 *
 * Compiles the portable decision code exactly as it ships in the kernel
 * module:
 *   hi5622_vap_set_mac.c  - the post-bind parameter gate, the pure CA 0xF4744
 *                           gate decision, the admission-row encoding/address
 *                           helpers and the sysfs status line;
 *   hi5622_scan_logic.c   - hi5622_beacon_plan(), which gains exactly ONE
 *                           vap_set_mac_bind step after bind_cycle (and only
 *                           with vap_two_cycle=1 + vap_set_mac=1) and stays
 *                           byte-identical when set_mac_post_bind=0;
 *   hi5622_bind_cycle.c   - the bind-cycle decision the rung consumes.
 *
 * The lane's claims asserted here:
 *   1. the parameter gates: 0/1 accepted, >1 refused; 1 requires
 *      vap_set_mac=1, beacon_static=1, vap_two_cycle=1, vap_add_body6=0 and
 *      set_mac_twice=0 (fail closed before any frame);
 *   2. the plan order: the new step is emitted iff (enabled &&
 *      vap_two_cycle=1 && vap_set_mac=1 && set_mac_post_bind=1), exactly
 *      once, directly after bind_cycle and directly before vap_start_g0; the
 *      early set_mac identity step stays at its two-cycle position; the
 *      default plan has no new step for ANY knob combination;
 *   3. the gate values: the post is allowed only when
 *      u8[mctx+0x3E9] is 0/2, u32[mctx+0x4B0]!=0, u32[mctx+0x4B8]==bandobj
 *      and b4b0 == the published per-link - i.e. exactly the two live words
 *      the firmware CA 0xF4744 call tests; every other state fails closed;
 *   4. the admission-row encoding: the bench MAC 02:00:68:69:35:01 gives the
 *      class-route lane's committed values - hash 0x109, bucket CA
 *      0x01066E84 (host phys 0x4023EE84), pool row CA 0x01067260 (host phys
 *      0x4023F260), +4 dword 0x02000009 and +8 dword 0x68693501.
 *
 * No vendor byte, no device access, no kernel header: pure C99.
 */
#include "hi5622_scan_logic.h"
#include "hi5622_vap_set_mac.h"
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

static const u8 kBenchMac[HI5622_VAP_SET_MAC_MAC_LEN] =
	{ 0x02, 0x00, 0x68, 0x69, 0x35, 0x01 };

/* ================================================================== */
/* 1. the post-bind parameter gates                                   */
/* ================================================================== */
static void kat_param_gates(void)
{
	check(hi5622_vap_set_mac_post_bind_check(0u, 1u, 1u, 1u, 0u, 0u) == 0,
	      "param gate: set_mac_post_bind=0 accepted (default, inert)");
	check(hi5622_vap_set_mac_post_bind_check(1u, 1u, 1u, 1u, 0u, 0u) == 0,
	      "param gate: set_mac_post_bind=1 accepted with vap_set_mac=1 beacon_static=1 vap_two_cycle=1 vap_add_body6=0 set_mac_twice=0");
	check(hi5622_vap_set_mac_post_bind_check(2u, 1u, 1u, 1u, 0u, 0u) == -EINVAL,
	      "param gate: set_mac_post_bind=2 refused (fail closed, never guessed)");
	check(hi5622_vap_set_mac_post_bind_check(1u, 0u, 1u, 1u, 0u, 0u) == -EINVAL,
	      "param gate: 1 refused without vap_set_mac=1 (there is no frame to post)");
	check(hi5622_vap_set_mac_post_bind_check(1u, 1u, 0u, 1u, 0u, 0u) == -EINVAL,
	      "param gate: 1 refused without beacon_static=1 (the step lives in the vendor AP order)");
	check(hi5622_vap_set_mac_post_bind_check(1u, 1u, 1u, 0u, 0u, 0u) == -EINVAL,
	      "param gate: 1 refused without vap_two_cycle=1 (no bind cycle opens u32[mctx+0x4B0])");
	check(hi5622_vap_set_mac_post_bind_check(1u, 1u, 1u, 1u, 2u, 0u) == -EINVAL,
	      "param gate: 1 refused with vap_add_body6=2 (the persistent mode 2 is the beacon suppressor)");
	check(hi5622_vap_set_mac_post_bind_check(1u, 1u, 1u, 1u, 0u, 1u) == -EINVAL,
	      "param gate: 1 refused with set_mac_twice=1 (one record writer per boot)");
}

/* ================================================================== */
/* 2. the plan order: an exhaustive 2^14 knob matrix                  */
/* ================================================================== */
static unsigned int step_index(const u8 *plan, unsigned int n, u8 step)
{
	unsigned int i;

	for (i = 0; i < n; i++)
		if (plan[i] == step)
			return i;
	return n;
}

static unsigned int step_count(const u8 *plan, unsigned int n, u8 step)
{
	unsigned int i, c = 0;

	for (i = 0; i < n; i++)
		if (plan[i] == step)
			c++;
	return c;
}

static void kat_plan_order(void)
{
	unsigned int combos = 0, bad_presence = 0, bad_position = 0;
	unsigned int bad_before_0065 = 0, bad_early = 0, bad_dup = 0;
	unsigned int bit;
	unsigned int enabled, vap_start, vap_g0, desc, dfs, band, mac, mode;
	unsigned int syn, txcali, chanfirst, orderfix, two_cycle, post_bind;

	for (bit = 0; bit < (1u << 14); bit++) {
		enabled    = (bit >> 0) & 1u;
		vap_start  = (bit >> 1) & 1u;
		vap_g0     = (bit >> 2) & 1u;
		desc       = (bit >> 3) & 1u;
		dfs        = (bit >> 4) & 1u;
		band       = (bit >> 5) & 1u;
		mac        = (bit >> 6) & 1u;
		mode       = (bit >> 7) & 1u;
		syn        = (bit >> 8) & 1u;
		txcali     = (bit >> 9) & 1u;
		chanfirst  = (bit >> 10) & 1u;
		orderfix   = (bit >> 11) & 1u;
		two_cycle  = (bit >> 12) & 1u;
		post_bind  = (bit >> 13) & 1u;
		{
			u8 plan[HI5622_BEACON_STEP_MAX];
			unsigned int n, bind_i, new_i, vg0_i, mac_i;
			bool expect;

			memset(plan, 0, sizeof(plan));
			n = hi5622_beacon_plan(enabled, vap_start, vap_g0,
					       desc, dfs, band, mac, mode,
					       syn, txcali, chanfirst,
					       orderfix, two_cycle, post_bind,
					       plan, HI5622_BEACON_STEP_MAX);
			combos++;
			bind_i = step_index(plan, n,
					HI5622_BEACON_STEP_BIND_CYCLE);
			new_i = step_index(plan, n,
					HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND);
			vg0_i = step_index(plan, n,
					HI5622_BEACON_STEP_VAP_START_G0);
			mac_i = step_index(plan, n,
					HI5622_BEACON_STEP_VAP_SET_MAC);
			expect = enabled && two_cycle == 1u && mac == 1u &&
				 post_bind == 1u;
			if ((new_i != n) != expect)
				bad_presence++;
			if (expect) {
				if (new_i != bind_i + 1u)
					bad_position++;
				if (mac_i == n || mac_i >= bind_i)
					bad_early++;
				if (step_count(plan, n,
					HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND) != 1u)
					bad_dup++;
				/* The 0x0065 must still be the immediate next step
				 * when it exists (the mode window closes first). */
				if (vap_g0 == 1u && vg0_i != new_i + 1u)
					bad_before_0065++;
			}
			if (n > HI5622_BEACON_STEP_MAX)
				bad_position++;
		}
	}
	check(bad_presence == 0,
	      "plan: the vap_set_mac_bind step is present for exactly the enabled && vap_two_cycle=1 && vap_set_mac=1 && set_mac_post_bind=1 combinations");
	check(bad_position == 0,
	      "plan: the vap_set_mac_bind step is directly after bind_cycle in every combination (and the plan never exceeds HI5622_BEACON_STEP_MAX)");
	check(bad_early == 0,
	      "plan: the early vap_set_mac identity step stays before bind_cycle (the beacon identity is posted first)");
	check(bad_dup == 0,
	      "plan: the vap_set_mac_bind step is emitted exactly once");
	check(bad_before_0065 == 0,
	      "plan: vap_start_g0 immediately follows the vap_set_mac_bind step (the mode byte is restored before the 0x0065)");
	check(combos == (1u << 14),
	      "plan: the exhaustive matrix covered all 16384 knob combinations");
	check(HI5622_BEACON_STEP_MAX == 17u,
	      "plan: HI5622_BEACON_STEP_MAX is 17 (16 prior steps + vap_set_mac_bind)");
	/* default inertness, stated directly */
	{
		u8 plan[HI5622_BEACON_STEP_MAX];
		unsigned int n;

		memset(plan, 0, sizeof(plan));
		n = hi5622_beacon_plan(1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u,
				       0u, 0u, 1u, 0u, plan,
				       HI5622_BEACON_STEP_MAX);
		check(step_count(plan, n,
				 HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND) == 0,
		      "plan: set_mac_post_bind=0 emits NO new step on the maximal two-cycle plan (default inert)");
		check(strcmp(hi5622_beacon_step_name(
				HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND),
			     "vap_set_mac_bind") == 0,
		      "plan: the new step name is 'vap_set_mac_bind'");
	}
}

/* ================================================================== */
/* 3. the CA 0xF4744 gate values                                      */
/* ================================================================== */
static void kat_gate_values(void)
{
	struct hi5622_vap_set_mac_post_bind_plan p;
	u32 bandobj = hi5622_bind_cycle_bandobj(0u);
	u32 published = 0x00175a18u;	/* the R5 boot's published per-link */

	memset(&p, 0, sizeof(p));
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 0u, published,
						bandobj, published, &p) == 0 &&
	      p.post && p.write_mode && p.restore_mode && p.mode_saved == 0u,
	      "gate: mode 0 + u32[mctx+0x4B0]=published + u32[mctx+0x4B8]=bandobj -> post with the temporary mode-2 window and the restore");
	check(p.b4b0 == published && p.b4b8 == bandobj,
	      "gate: the decision records the live b4b0/b4b8 it consumed");

	memset(&p, 0, sizeof(p));
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 2u, published,
						bandobj, published, &p) == 0 &&
	      p.post && !p.write_mode && !p.restore_mode,
	      "gate: mode 2 (already the record branch) -> post without a mode write");

	memset(&p, 0, sizeof(p));
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 0u, 0u,
						bandobj, 0u, &p) == -EIO && !p.post,
	      "gate: u32[mctx+0x4B0]==0 (the two-cycle pre-bind state) -> REFUSED, no post - this is the defect the rung fixes");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 0u, published,
						hi5622_bind_cycle_bandobj(1u),
						published, &p) == -EIO && !p.post,
	      "gate: u32[mctx+0x4B8] != bandobj (bound to the other band) -> REFUSED");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 1u, published,
						bandobj, published, &p) == -EIO &&
	      !p.post,
	      "gate: mode byte 1 (unknown firmware state) -> REFUSED");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 3u, published,
						bandobj, published, &p) == -EIO &&
	      !p.post,
	      "gate: mode byte 3 (unknown firmware state) -> REFUSED");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 0u,
						0x00175a18u, bandobj,
						0x0016ff00u, &p) == -EIO &&
	      !p.post,
	      "gate: b4b0 != the published per-link (repointed) -> REFUSED");
	check(hi5622_vap_set_mac_post_bind_plan(0u, bandobj, 0x0110d0a0u, 0u,
						published, bandobj, published,
						&p) == -ENODEV,
	      "gate: mctx == 0 (module-table slot did not resolve) -> -ENODEV");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj, 0u, 0u,
						published, bandobj, published,
						&p) == -EFAULT,
	      "gate: VAP object u32[mctx+0x190] == 0 (the worker would fault) -> -EFAULT");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, 0u, 0x0110d0a0u,
						0u, published, 0u, published,
						&p) == -EINVAL,
	      "gate: bandobj == 0 -> -EINVAL");
	check(hi5622_vap_set_mac_post_bind_plan(0x00119758u, bandobj,
						0x0110d0a0u, 0u, published,
						bandobj, published,
						NULL) == -EINVAL,
	      "gate: NULL out -> -EINVAL");
	check(hi5622_vap_set_mac_post_bind_verdict(0, &p) != NULL &&
	      hi5622_vap_set_mac_post_bind_verdict(-EIO, &p) != NULL &&
	      hi5622_vap_set_mac_post_bind_verdict(-ENODEV, NULL) != NULL,
	      "gate: verdict strings are stable and never NULL");
}

/* ================================================================== */
/* 4. the admission-row encoding + addresses (class-route values)     */
/* ================================================================== */
static void kat_admission_row(void)
{
	u32 hash = hi5622_vap_set_mac_admission_hash(kBenchMac);
	u32 bucket = hi5622_vap_set_mac_admission_bucket_ca(kBenchMac);
	u32 entry0 = hi5622_vap_set_mac_admission_entry_ca(0u);
	u32 lo = hi5622_vap_set_mac_admission_expected_lo(kBenchMac);
	u32 hi = hi5622_vap_set_mac_admission_expected_hi(kBenchMac);
	u32 flags0 = hi5622_vap_set_mac_admission_expected_flags(0u);
	u32 flags1 = hi5622_vap_set_mac_admission_expected_flags(1u);
	u32 row4 = flags0 | (lo << 16);

	check(hash == 0x109u,
	      "admission: hash(02:00:68:69:35:01) = 0x109 (class-route REPORT 3.1)");
	check(bucket == 0x01066e84u,
	      "admission: the bucket CA is 0x01066E84 (host phys 0x4023EE84, the class-route P12 readback)");
	check(entry0 == 0x01067260u,
	      "admission: pool slot 0 CA is 0x01067260 (host phys 0x4023F260, the class-route P11 readback)");
	check(hi5622_vap_set_mac_admission_entry_ca(15u) == 0x01067314u &&
	      hi5622_vap_set_mac_admission_entry_ca(16u) == 0u,
	      "admission: 16 slots of 12 B; slot >= 16 refused");
	check(lo == 0x0200u,
	      "admission: the row +6..7 group-reverse u16 is 0x0200");
	check(hi == 0x68693501u,
	      "admission: the row +8..11 group-reverse u32 is 0x68693501 (the same pair the chain-A encoder writes)");
	check(flags0 == 0x0009u && flags1 == 0x000bu &&
	      hi5622_vap_set_mac_admission_expected_flags(2u) == 0u,
	      "admission: flags = VALID | band<<1 | bit3 (band0 0x0009, band1 0x000B, band>1 refused)");
	check(row4 == 0x02000009u,
	      "admission: the band-0 row +4 dword is 0x02000009 (the H1 fire's measured record)");
	check(hi5622_vap_set_mac_admission_hash(NULL) == 0u &&
	      hi5622_vap_set_mac_admission_bucket_ca(NULL) == 0u &&
	      hi5622_vap_set_mac_admission_expected_lo(NULL) == 0u &&
	      hi5622_vap_set_mac_admission_expected_hi(NULL) == 0u,
	      "admission: NULL MAC helpers return 0 (no crash, no fabricated address)");
	/* the record's MAC words are exactly the chain-A encoding of the same
	 * MAC: +6..7 = (mac[0]<<8)|mac[1], +8..11 = f0 (lane wifi-beacon-chain) */
	check(lo == (((u32)kBenchMac[0] << 8) | kBenchMac[1]) &&
	      hi == (u32)(((u32)kBenchMac[2] << 24) |
			  ((u32)kBenchMac[3] << 16) |
			  ((u32)kBenchMac[4] << 8) | kBenchMac[5]),
	      "admission: the row encoding is the group-reverse MAC (same pair as the set_mac chain-A +0xEC/+0xF0)");
}

/* ================================================================== */
/* 5. status line + the bind-cycle contract the rung consumes          */
/* ================================================================== */
static void kat_status_and_bind(void)
{
	char buf[256];
	int n = hi5622_vap_set_mac_post_bind_status_line(1u, 1u, 0, 1u, 1u,
							 0u, buf, sizeof(buf));

	check(n > 0 && strstr(buf, "set_mac_post_bind: param=1") != NULL &&
	      strstr(buf, "post-bind-record") != NULL &&
	      strstr(buf, "records=1") != NULL,
	      "status: the sysfs line reports the parameter, the mode, the posts and the records");
	check(hi5622_vap_set_mac_post_bind_status_line(0u, 0u, -ENODATA, 0u,
						       0u, 0u, buf,
						       sizeof(buf)) > 0 &&
	      strstr(buf, "param=0 (off)") != NULL,
	      "status: the default line reads param=0 (off)");
	check(hi5622_bind_cycle_bandobj(0u) == 0x15ca08u &&
	      hi5622_bind_cycle_bandobj(1u) == 0x15e570u,
	      "bind: the band objects the gate compares are the committed 0x15CA08 / 0x15E570");
	check(hi5622_bind_cycle_check(1u, 1u, 1u) == 0,
	      "bind: vap_two_cycle=1 is still the accepted two-cycle rung the post-bind step consumes");
}

int main(void)
{
	printf("== wifi-setmac-order host KAT (repo ledger clock 2026-11-28)\n");
	kat_param_gates();
	kat_plan_order();
	kat_gate_values();
	kat_admission_row();
	kat_status_and_bind();
	printf("== %u checks, %u failures\n", checks, failures);
	return failures ? 1 : 0;
}
