/* plan_dump.c - enumerate hi5622_beacon_plan() over an exhaustive boolean
 * matrix and print the ordered step-name string for every combination.
 * Lane wifi-state4 (2026-11-28).
 *
 * The same program is compiled twice:
 *   - against the UNMODIFIED base tree (the 84-param two-cycle lineage,
 *     15-argument plan) with -DOLDAPI, and
 *   - against the state4 tree (16-argument plan, the new
 *     state4_post_start argument fixed to 0 here).
 * tools/run-kat.sh diffs the two outputs: an empty diff proves the default
 * (state4_post_start=0) plan is byte-for-byte the base plan for every knob
 * combination, i.e. the lane is inert unless the new parameter is set.
 */
#include "hi5622_scan_logic.h"
#include <stdio.h>
#include <string.h>

int main(void)
{
	unsigned int ncombos = 0;
	int enabled, vap_start, vap_g0, desc, dfs, band, mac, mode, syn;
	int txcali, chanfirst, orderfix, twocycle;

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
	for (twocycle = 0; twocycle <= 1; twocycle++) {
		u8 plan[HI5622_BEACON_STEP_MAX];
		unsigned int n, i;

#ifdef OLDAPI
		n = hi5622_beacon_plan((unsigned)enabled, (unsigned)vap_start,
				       (unsigned)vap_g0, (unsigned)desc,
				       (unsigned)dfs, (unsigned)band,
				       (unsigned)mac, (unsigned)mode,
				       (unsigned)syn, (unsigned)txcali,
				       (unsigned)chanfirst,
				       (unsigned)orderfix,
				       (unsigned)twocycle, plan,
				       HI5622_BEACON_STEP_MAX);
#else
		n = hi5622_beacon_plan((unsigned)enabled, (unsigned)vap_start,
				       (unsigned)vap_g0, (unsigned)desc,
				       (unsigned)dfs, (unsigned)band,
				       (unsigned)mac, (unsigned)mode,
				       (unsigned)syn, 0u, (unsigned)txcali,
				       (unsigned)chanfirst,
				       (unsigned)orderfix,
				       (unsigned)twocycle, plan,
				       HI5622_BEACON_STEP_MAX);
#endif
		printf("%d%d%d%d%d%d%d%d%d%d%d%d%d:", enabled, vap_start,
		       vap_g0, desc, dfs, band, mac, mode, syn, txcali,
		       chanfirst, orderfix, twocycle);
		for (i = 0; i < n; i++)
			printf("%s%s", i ? " " : "",
			       hi5622_beacon_step_name(plan[i]));
		printf("\n");
		ncombos++;
	}
	fprintf(stderr, "plan_dump: %u combinations\n", ncombos);
	return 0;
}
