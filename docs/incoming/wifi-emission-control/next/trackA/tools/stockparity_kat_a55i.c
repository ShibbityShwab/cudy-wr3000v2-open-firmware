/* A55i (2026-12-07) host KAT - witness EMISSION guard: the dense witness
 * rows are emitted before the page-filling bandstage block; the class row
 * always carries a payload/reason token; txq-window/logstore-window appear
 * even when unsampled; ringctl-state appears in dp_tx_status with a reason;
 * none of the witness code writes. Run from the tree root. */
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
static int has_between(const char *s, const char *a, const char *b,
		      const char *needle)
{
	const char *p = s;

	while ((p = strstr(p, needle)) != NULL) {
		if (p > a && p < b)
			return 1;
		p++;
	}
	return 0;
}

static int before(const char *hay, const char *a, const char *b)
{
	const char *pa = strstr(hay, a), *pb = strstr(hay, b);
	return pa && pb && pa < pb;
}
int main(void)
{
	char *h = slurp("h2d_send.c"), *dp = slurp("hi5622_dp_txrx.c");
	check("files readable", h && dp);
	if (!h || !dp) { free(h); free(dp); return 1; }
	check("witness rows emitted before bandstage",
	      before(h, "h2d_witness_show(ctx, buf, &pos);", "h2d_bandstage_show(ctx, h, buf,"));
	check("class row never header-only: reason tokens",
	      strstr(h, "reason=ref-ok-selectors-zero") != NULL &&
	      strstr(h, "reason=read-mapping-unavailable") != NULL &&
	      strstr(h, "gate=st0") != NULL);
	check("txq-window row always emitted",
	      strstr(h, "tx-witness txq-window:") != NULL &&
	      strstr(h, "reason=%s") != NULL);
	check("logstore-window row with reason",
	      strstr(h, "tx-witness logstore-window:") != NULL &&
	      strstr(h, "reason=hcc-unavailable") != NULL);
	check("ringctl-state row in dp_tx_status",
	      strstr(dp, "tx-witness ringctl-state:") != NULL &&
	      strstr(dp, "reason=not-sampled-window") != NULL);
	check("ringctl snapshot accessor",
	      strstr(h, "hi5622_h2d_witness_ringctl(") != NULL &&
	      strstr(h, "hi5622_h2d_witness_samples(") != NULL);
	check("no writes in witness files",
	      strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	{
		const char *cs = strstr(h, "A55h (2026-12-07): in-window witness capture");
		const char *ce = strstr(h, "static ssize_t h2d_status_show");
		check("no writel() in the capture/witness section",
		      cs && ce && cs < ce &&
		      !has_between(h, cs, ce, "writel(") &&
		      !has_between(h, cs, ce, "hi5622_fw_ram_write("));
	}
	check("previous A55g/A55h witnesses intact",
	      strstr(h, "tx-witness w3b-ext:") != NULL &&
	      strstr(h, "tx-witness logstore-state:") != NULL &&
	      strstr(h, "tx-witness class: source=%s samples=%u") != NULL);
	free(h); free(dp);
	printf("A55i witness-emission KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
