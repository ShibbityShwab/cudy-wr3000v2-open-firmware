/* A57 (2026-12-07) host KAT - raw descriptor + radiating-mgmt capture guard:
 * W-DESC-RAW offsets, the bounded read-only mgmt sampler (64 x ~20 us, PKTRAM
 * only, keep last capture), W-TXQ2 all-samples (<=8), budget, no writes.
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
int main(void)
{
	char *h = slurp("h2d_send.c"), *a = slurp("hi5622_ap_mlme.c");
	check("files readable", h && a);
	if (!h || !a) { free(h); free(a); return 1; }
	/* W-DESC-RAW offsets present */
	check("raw offsets G2/G1 present",
	      strstr(h, "0x00cu") && strstr(h, "0x01cu") && strstr(h, "0x040u") &&
	      strstr(h, "0x05cu") && strstr(h, "0x074u") && strstr(h, "0x084u") &&
	      strstr(h, "0x088u") && strstr(h, "0x08cu") && strstr(h, "0x090u") &&
	      strstr(h, "0x0ccu") && strstr(h, "0x0e4u") && strstr(h, "0x0e8u"));
	check("AC0 raw 18 words + alt", strstr(h, "u32 d_raw[18]") != NULL &&
	      strstr(h, "rawalt1=") != NULL && strstr(h, "raw0=") != NULL);
	/* bounded mgmt sampler */
	check("mgmt sampler bounded 64", strstr(a, "for (i = 0; i < 64u; i++)") != NULL &&
	      strstr(a, "udelay(20u)") != NULL);
	check("mgmt sampler PKTRAM only", strstr(a, "0x01000000u") != NULL &&
	      strstr(a, "0x011dffffu") != NULL);
	check("mgmt sampler read-only reg_read_ca", strstr(a, "hi5622_reg_read_ca(ctx, node +") != NULL);
	check("mgmt sampler hooked after mgmt post", strstr(a, "hap_mgmt_desc_sample();") != NULL &&
	      strstr(a, "hap_mgmt_desc.captured = 1u") != NULL);
	check("mgmt row with reason", strstr(h, "tx-witness desc-mgmt:") != NULL &&
	      strstr(h, "nil (reason=no-node-in-window)") != NULL);
	/* TXQ2 all samples */
	check("txq2 all samples <=8", strstr(h, "u32 lim = n < 8u ? n : 8u") != NULL &&
	      strstr(h, "s%u:h=%08x/t=%08x/n%u") != NULL);
	/* budget */
	{
		const char *b = strstr(h, "#define H2D_WITNESS_BUDGET");
		const char *t = strstr(h, "#define H2D_STATUS_BUDGET");
		check("witness budget <= 2048", b != NULL && atoi(b + strlen("#define H2D_WITNESS_BUDGET")) <= 2048);
		check("total budget <= PAGE_SIZE", t != NULL && atoi(t + strlen("#define H2D_STATUS_BUDGET")) <= 4096);
	}
	/* existing witnesses retained */
	check("A56 ctx-init row retained", strstr(h, "tx-witness ctx-init:") != NULL);
	check("cells/w3b retained", strstr(h, "tx-witness cells: f1=") != NULL &&
	      strstr(h, "tx-witness w3b:") != NULL);
	check("no writes", strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	free(h); free(a);
	printf("A57 desc/mgmt witness KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
