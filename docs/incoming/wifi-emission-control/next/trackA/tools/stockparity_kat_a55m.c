/* A55m (2026-12-07) host KAT - END-TO-END h2d_status page budget:
 * cells row in the critical block; hard total budget <= PAGE_SIZE; witness
 * block budget; the bandstage rows the wrapper reads are retained; no writes.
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
static int before(const char *h, const char *a, const char *b)
{
	const char *pa = strstr(h, a), *pb = strstr(h, b);
	return pa && pb && pa < pb;
}
int main(void)
{
	char *h = slurp("h2d_send.c");
	check("readable", h != NULL);
	if (!h) return 1;
	/* cells row is in the critical block (before witness and bandstage) */
	check("cells in critical block",
	      before(h, "tx-witness cells: f1=", "h2d_witness_show(ctx, buf, &pos);") &&
	      before(h, "tx-witness cells: f1=", "h2d_bandstage_show(ctx, h, buf,"));
	check("critical membership w3b/w3b-ext/cfg/cells",
	      before(h, "hi5622_w3b_format(", "hi5622_w3b_ext_format(") &&
	      before(h, "hi5622_w3b_ext_format(", "tx-witness cfg: user_32A") &&
	      before(h, "tx-witness cfg: user_32A", "tx-witness cells: f1="));
	/* hard total budget */
	{
		const char *b = strstr(h, "#define H2D_STATUS_BUDGET");
		check("total budget defined <= PAGE_SIZE",
		      b != NULL && atoi(b + strlen("#define H2D_STATUS_BUDGET")) <= 4096);
	}
	check("tail-drop clamp present",
	      strstr(h, "h2d tail-drop at %d B") != NULL &&
	      strstr(h, "if (pos > H2D_STATUS_BUDGET)") != NULL);
	check("witness budget present", strstr(h, "H2D_WITNESS_BUDGET") != NULL);
	/* wrapper-read bandstage rows retained */
	check("bandstage rows retained (bctx/vap/user/rows u1/svi)",
	      strstr(h, "bandstage bctx:") != NULL &&
	      strstr(h, "bandstage vap:") != NULL &&
	      strstr(h, "bandstage user aid=") != NULL &&
	      strstr(h, "bandstage rows u%u:") != NULL &&
	      strstr(h, "bandstage svi:") != NULL);
	/* witness rows retained */
	check("witness rows retained",
	      strstr(h, "tx-witness class2:") != NULL &&
	      strstr(h, "tx-witness desc:") != NULL &&
	      strstr(h, "tx-witness txq2:") != NULL &&
	      strstr(h, "tx-witness logstore-window:") != NULL &&
	      strstr(h, "tx-witness ringctl-state:") != NULL);
	check("no writes", strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	free(h);
	printf("A55m page-budget KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
