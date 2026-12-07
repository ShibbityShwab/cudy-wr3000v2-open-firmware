/* A55h (2026-12-07) host KAT - in-window witness capture guard:
 * sampler exists/called from the data-tx window, bounded <=16, rows populated
 * from the snapshot, reasons/labels present, and no write helpers anywhere in
 * the witness code. Run from the tree root. */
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
	char *h = slurp("h2d_send.c"), *dt = slurp("hi5622_data_tx.c"), *dp = slurp("hi5622_dp_txrx.c");

	check("files readable", h && dt && dp);
	if (!h || !dt || !dp) { free(h); free(dt); free(dp); return 1; }
	check("sampler defined", strstr(h, "void hi5622_h2d_witness_capture(") != NULL);
	check("sampler bounded <=16", strstr(h, "H2D_WITNESS_MAX_SAMPLES 16u") != NULL);
	check("sampler called at peer bind", strstr(dt, "hi5622_h2d_witness_capture(d->c->ctx)") != NULL);
	check("W-CLASS in-window row", strstr(h, "tx-witness class: source=%s samples=%u") != NULL);
	check("W-TXQ window row", strstr(h, "tx-witness txq-window:") != NULL);
	check("W-RINGCTL state row", strstr(h, "tx-witness ringctl-state:") != NULL);
	check("W-LS window row", strstr(h, "tx-witness logstore-window:") != NULL);
	check("reasons printed", strstr(h, "no-inwindow-sample") != NULL &&
	      strstr(h, "window-not-programmed") != NULL &&
	      strstr(h, "read-mapping-unavailable") != NULL &&
	      strstr(h, "hcc-unavailable") != NULL);
	check("gate=st0 reason", strstr(h, "gate=st0") != NULL);
	check("no timer/workqueue in witness", strstr(h, "schedule_delayed_work(") == NULL &&
	      strstr(h, "INIT_DELAYED_WORK(&h2d_witness") == NULL);
	check("no fw/reg write in witness file",
	      strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	check("no write in data_tx capture", strstr(dt, "hi5622_fw_ram_write(") == NULL);
	check("ringctl accessor intact", strstr(dp, "hi5622_dp_tx_ringctl(") != NULL);
	check("A55g rows intact", strstr(h, "tx-witness w3b-ext:") != NULL &&
	      strstr(h, "tx-witness logstore-state:") != NULL);
	free(h); free(dt); free(dp);
	printf("A55h window-witness KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
