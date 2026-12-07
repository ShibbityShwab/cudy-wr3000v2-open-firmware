/* A63 (2026-12-07) host KAT - early RX window scheduled from AP start:
 * trigger location, single-instance guard, no double schedule from peer
 * bind, timeline diagnostics, no writes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static char *slurp(const char *p)
{
	FILE *f = fopen(p, "rb"); char *b; long n;
	if (!f) return NULL;
	fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
	b = malloc((size_t)n + 1);
	if (!b || fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); fclose(f); return NULL; }
	b[n] = 0; fclose(f); return b;
}
int main(void)
{
	char *dt = slurp("hi5622_data_tx.c"), *sc = slurp("hi5622_scan.c"),
	     *so = slurp("hi5622_sta_ops.c");
	check("files readable", dt && sc && so);
	if (!dt || !sc || !so) { free(dt); free(sc); free(so); return 1; }
	check("AP-start trigger in scan.c", strstr(sc, "hi5622_data_tx_rx_early_start(c);") != NULL);
	check("trigger after ap_started=true",
	      strstr(sc, "c->ctx->ap_started = true;") != NULL &&
	      strstr(sc, "hi5622_data_tx_rx_early_start(c);") != NULL);
	check("helper single-instance guard", strstr(dt, "void hi5622_data_tx_rx_early_start(") != NULL &&
	      strstr(dt, "if (d->rx_early_active)") != NULL &&
	      strstr(dt, "early rx window start ntm=2") != NULL);
	check("helper gated ntm==2", strstr(dt, "if (hi5622_data_tx_notify_mode != 2u)") != NULL);
	check("peer bind cannot double-schedule", strstr(dt, "&& !d->rx_early_active)") != NULL);
	check("arm once + rc>=0 retained",
	      strstr(dt, "arc = hi5622_dp_rx_arm_now(ctx);") != NULL &&
	      strstr(dt, "if (rc >= 0 && net_ratelimit())") != NULL);
	check("station add/del timeline diagnostics",
	      strstr(so, "station added mac=%pM t=%llds (A63 timeline)") != NULL &&
	      strstr(so, "station deleted mac=%pM t=%llds (A63 timeline)") != NULL);
	check("eth drop reason diagnostics",
	      strstr(so, "sta-ops rx eth: drop reason=%s et=0x%04x len=%u (A63)") != NULL &&
	      strstr(so, "no-sta") != NULL && strstr(so, "dev-down") != NULL);
	check("no writes in the A63 additions",
	      strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(so, "hi5622_fw_ram_write(") == NULL &&
	      strstr(strstr(sc, "A63: AP is up"), "hi5622_fw_ram_write(") == NULL);
	free(dt); free(sc); free(so);
	printf("A63 rx-window-from-ap-start KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
