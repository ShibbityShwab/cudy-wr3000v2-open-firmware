/* A64 (2026-12-07) host KAT - early RX window wired into the ap_mlme=1
 * AP-UP path: call site in hi5622_ap_mlme_ap_up, scan-path hook retained,
 * single-instance guard, diagnostics, no writes. */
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
	char *ap = slurp("hi5622_ap_mlme.c"), *dt = slurp("hi5622_data_tx.c"),
	     *sc = slurp("hi5622_scan.c");
	check("files readable", ap && dt && sc);
	if (!ap || !dt || !sc) { free(ap); free(dt); free(sc); return 1; }
	check("call site in hi5622_ap_mlme_ap_up",
	      strstr(ap, "int hi5622_ap_mlme_ap_up(") != NULL &&
	      strstr(ap, "A64: the ap_mlme=1 line actually starts the AP here") != NULL &&
	      strstr(ap, "hi5622_data_tx_rx_early_start(c);") != NULL);
	check("scan start_ap hook retained",
	      strstr(sc, "hi5622_data_tx_rx_early_start(c);") != NULL);
	check("single-instance guard",
	      strstr(dt, "if (d->rx_early_active)") != NULL &&
	      strstr(dt, "already active (single instance)") != NULL);
	check("diagnostic for data_tx-unavailable",
	      strstr(dt, "early rx window NOT scheduled (data_tx lane unavailable)") != NULL);
	check("unconditional window-start log",
	      strstr(dt, "data_tx: early rx window start ntm=2 (AP start -> bounded arm+drain)") != NULL);
	check("no writes", strstr(ap, "hi5622_fw_ram_write(") == NULL &&
	      strstr(dt, "hi5622_fw_ram_write(") == NULL);
	free(ap); free(dt); free(sc);
	printf("A64 rx-window-on-apmlme-start KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
