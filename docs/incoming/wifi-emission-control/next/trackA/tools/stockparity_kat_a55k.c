/* A55k (2026-12-07) host KAT - witness PAGE-BUDGET guard:
 * critical W3B/w3b-ext/CFG rows are emitted first; the bounded witness block
 * (<= H2D_WITNESS_BUDGET) follows; bandstage fills the rest. TXQ2 prints the
 * first and last sample only; reasons exist for unsampled rows; no writes.
 * Run from the tree root. */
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
static int before(const char *hay, const char *a, const char *b)
{
	const char *pa = strstr(hay, a), *pb = strstr(hay, b);
	return pa && pb && pa < pb;
}
int main(void)
{
	char *h = slurp("h2d_send.c");
	check("readable", h != NULL);
	if (!h) return 1;
	/* emission order: critical -> witness -> bandstage */
	check("critical rows emitted first",
	      before(h, "tx-witness critical:", "tx-witness class: source="));
	check("critical before bandstage",
	      before(h, "tx-witness cfg:", "h2d_bandstage_show(ctx, h, buf,"));
	check("witness before bandstage",
	      before(h, "tx-witness logstore-window:", "h2d_bandstage_show(ctx, h, buf,"));
	check("call order critical/witness/bandstage",
	      before(h, "h2d_critical_show(ctx, buf, &pos);", "h2d_witness_show(ctx, buf, &pos);") &&
	      before(h, "h2d_witness_show(ctx, buf, &pos);", "h2d_bandstage_show(ctx, h, buf,"));
	/* hard budget */
	{
		const char *b = strstr(h, "#define H2D_WITNESS_BUDGET");
		check("witness budget defined and <= 2048",
		      b != NULL && atoi(b + strlen("#define H2D_WITNESS_BUDGET")) <= 2048);
	}
	/* critical rows present: W3B, w3b-ext, CFG */
	check("W3B critical row", strstr(h, "hi5622_w3b_format(") != NULL);
	check("w3b-ext critical row", strstr(h, "hi5622_w3b_ext_format(") != NULL);
	check("CFG critical row", strstr(h, "tx-witness cfg: user_32A=0x%02x user_328=0x%04x") != NULL);
	/* TXQ2 first+last only (no all-N loop) */
	check("txq2 bounded samples (A57 all <=8)",
	      strstr(h, "u32 lim = n < 8u ? n : 8u") != NULL &&
	      strstr(h, "s%u:h=%08x/t=%08x/n%u") != NULL);
	check("txq2 band object and ctrl",
	      strstr(h, "0x0015e408u") != NULL &&
	      strstr(h, "+ 0x410u + 0x28u * ac") != NULL);
	/* rows present */
	check("class2 row", strstr(h, "tx-witness class2:") != NULL);
	check("desc row", strstr(h, "tx-witness desc:") != NULL);
	check("txq2 row", strstr(h, "tx-witness txq2:") != NULL);
	check("logstore-window row", strstr(h, "tx-witness logstore-window:") != NULL);
	check("ringctl-state row", strstr(h, "tx-witness ringctl-state:") != NULL);
	/* reasons + no writes */
	check("reason tokens", strstr(h, "reason=no-inwindow-sample") != NULL &&
	      strstr(h, "reason=band-obj-unresolved") != NULL &&
	      strstr(h, "reason=ctx-init-never-ran") != NULL);
	check("no writes", strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	free(h);
	printf("A55k witness-budget KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
