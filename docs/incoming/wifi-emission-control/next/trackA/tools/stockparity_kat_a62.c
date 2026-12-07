/* A62 (2026-12-07) host KAT - early-drain RX-bank arm:
 * helper/store parity, work-arms-once, N1 rc>=0 logging, ntm gating,
 * no-write guards.  Run from the tree root. */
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
	char *dp = slurp("hi5622_dp_txrx.c"), *dt = slurp("hi5622_data_tx.c");
	check("files readable", dp && dt);
	if (!dp || !dt) { free(dp); free(dt); return 1; }
	check("arm helper defined", strstr(dp, "int hi5622_dp_rx_arm_now(struct hi5622_pci *ctx)") != NULL);
	check("store delegates to the helper", strstr(dp, "rc = hi5622_dp_rx_arm_now(t->ctx);") != NULL &&
	      strstr(dp, "return rc < 0 ? (ssize_t)rc : (ssize_t)count;") != NULL);
	check("helper keeps the same fail-closed checks",
	      strstr(dp, "DP rx_arm: REFUSED - the RX lane is already closed") != NULL &&
	      strstr(dp, "DP rx_arm: REFUSED - rx_enable=0") != NULL &&
	      strstr(dp, "hi5622_rx_ring_pending(cw, t->rx_cmp_cons") != NULL);
	check("work arms once before draining",
	      strstr(dt, "d->rx_early_first") != NULL &&
	      strstr(dt, "arc = hi5622_dp_rx_arm_now(ctx);") != NULL &&
	      strstr(dt, "early rx arm ok") != NULL &&
	      strstr(dt, "early rx arm failed rc=%d") != NULL);
	check("N1 fix: drain success uses rc >= 0",
	      strstr(dt, "if (rc >= 0 && net_ratelimit())") != NULL &&
	      strstr(dt, "early rx_drain ok (drained=%d") != NULL);
	check("work bounded + gated ntm==2",
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u") != NULL &&
	      strstr(dt, "HDTX_RX_EARLY_ITERS") != NULL &&
	      strstr(dt, "HDTX_RX_EARLY_MS") != NULL);
	check("arm flag set at peer bind",
	      strstr(dt, "d->rx_early_first = true;") != NULL);
	check("no writes", strstr(dp, "hi5622_fw_ram_write(") == NULL &&
	      strstr(dt, "hi5622_fw_ram_write(") == NULL);
	free(dp); free(dt);
	printf("A62 early-rx-arm KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
