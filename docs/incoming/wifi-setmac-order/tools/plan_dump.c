/* plan_dump.c - enumerate hi5622_beacon_plan() and print the ordered step-name
 * string for every knob combination.  Lane wifi-setmac-order (2026-11-28).
 *
 * The same program is compiled three ways by tools/run-kat.sh:
 *   - OLDAPI against the UNMODIFIED wifi-two-cycle tree (84-param artifact
 *     320cba6c; 14-argument plan) -> plan_base.txt;
 *   - against the setmac-order tree with set_mac_post_bind=0 (15-argument
 *     plan) -> plan_new.txt; cmp proves the default plan is byte-identical;
 *   - against the setmac-order tree with set_mac_post_bind=1
 *     (-DSET_MAC_POST_BIND=1) -> plan_postbind.txt (the ordering evidence;
 *     the exhaustive invariants are asserted in setmac_order_kat.c).
 */
#include "hi5622_scan_logic.h"
#include <stdio.h>
#include <string.h>

#ifndef SET_MAC_POST_BIND
#define SET_MAC_POST_BIND 0u
#endif
#ifndef SET_TWO_CYCLE
#define SET_TWO_CYCLE 0u
#endif

int main(void)
{
	unsigned int ncombos = 0;
	int enabled, vap_start, vap_g0, desc, dfs, band, mac, mode, syn;
	int txcali, chanfirst, orderfix;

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
	for (orderfix = 0; orderfix <= 1; orderfix++) {
		u8 plan[HI5622_BEACON_STEP_MAX];
		unsigned int n, i;

#ifdef OLDAPI
		n = hi5622_beacon_plan((unsigned)enabled, (unsigned)vap_start,
				       (unsigned)vap_g0, (unsigned)desc,
				       (unsigned)dfs, (unsigned)band,
				       (unsigned)mac, (unsigned)mode,
				       (unsigned)syn, (unsigned)txcali,
				       (unsigned)chanfirst,
				       (unsigned)orderfix, 0u, plan,
				       HI5622_BEACON_STEP_MAX);
#else
		n = hi5622_beacon_plan((unsigned)enabled, (unsigned)vap_start,
				       (unsigned)vap_g0, (unsigned)desc,
				       (unsigned)dfs, (unsigned)band,
				       (unsigned)mac, (unsigned)mode,
				       (unsigned)syn, (unsigned)txcali,
				       (unsigned)chanfirst,
				       (unsigned)orderfix,
				       (unsigned)SET_TWO_CYCLE,
				       (unsigned)SET_MAC_POST_BIND, plan,
				       HI5622_BEACON_STEP_MAX);
#endif
		printf("%d%d%d%d%d%d%d%d%d%d%d%d:", enabled, vap_start,
		       vap_g0, desc, dfs, band, mac, mode, syn, txcali,
		       chanfirst, orderfix);
		for (i = 0; i < n; i++)
			printf("%s%s", i ? " " : "",
			       hi5622_beacon_step_name(plan[i]));
		printf("\n");
		ncombos++;
	}
	fprintf(stderr, "plan_dump: %u combinations (vap_two_cycle=%u set_mac_post_bind=%u)\n",
		ncombos, (unsigned)SET_TWO_CYCLE, (unsigned)SET_MAC_POST_BIND);
	return 0;
}
