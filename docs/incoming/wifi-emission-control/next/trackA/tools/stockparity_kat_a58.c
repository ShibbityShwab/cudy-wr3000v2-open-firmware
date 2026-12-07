/* A58 (2026-12-07) host KAT - guaranteed desc-raw critical row + the mgmt
 * identity filter and shaped capture row.  Run from the tree root. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hi5622_ap_mlme_logic.h"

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
	char *h = slurp("h2d_send.c"), *a = slurp("hi5622_ap_mlme.c");
	check("files readable", h && a);
	if (!h || !a) { free(h); free(a); return 1; }
	/* filter logic: synthetic data tuple rejected, mgmt tuple accepted */
	check("filter rejects data tuple (class0/data)",
	      hap_mgmt_desc_ok(131u, 0u, 2u, 0x0effu, 0x0004u) == 0);
	check("filter accepts class-5 mgmt tuple",
	      hap_mgmt_desc_ok(131u, 5u, 0u, 0u, 0u) == 1);
	check("filter rejects short frame", hap_mgmt_desc_ok(20u, 5u, 0u, 0u, 0u) == 0);
	check("filter rejects long frame", hap_mgmt_desc_ok(600u, 5u, 0u, 0u, 0u) == 0);
	check("filter rejects wrong class", hap_mgmt_desc_ok(131u, 0u, 0u, 0u, 0u) == 0);
	check("filter rejects nonzero cc", hap_mgmt_desc_ok(131u, 5u, 0u, 1u, 0u) == 0);
	check("filter rejects nonzero e4", hap_mgmt_desc_ok(131u, 5u, 0u, 0u, 4u) == 0);
	/* dedicated desc-raw critical row */
	check("desc-raw row in critical block",
	      before(h, "tx-witness desc-raw:", "tx-witness class:") &&
	      before(h, "tx-witness desc-raw:", "h2d_witness_show(ctx, buf, &pos);") &&
	      before(h, "tx-witness desc-raw:", "h2d_bandstage_show(ctx, h, buf,"));
	check("desc-raw labelled fields",
	      strstr(h, "g2=0c:%08x,1c:%08x") != NULL &&
	      strstr(h, "g1=84:%08x,88:%08x,8c:%08x,90:%08x") != NULL &&
	      strstr(h, "cc:%04x e4:%04x len66:%04x cnt62:%02x aux5c:%08x") != NULL &&
	      strstr(h, "reason=no-tail") != NULL);
	/* identity-filtered sampler */
	check("sampler filters node != data tail", strstr(a, "if (!node || node == datalast)") != NULL &&
	      strstr(a, "hap_mgmt_desc_ok(len, cls, flags, cc, e4)") != NULL);
	check("sampler bounded class scan", strstr(a, "for (i = 0; i < 1000u; i++)") != NULL &&
	      strstr(a, "udelay(20u)") != NULL);
	check("qual + lastother tracked", strstr(a, "hap_mgmt_desc.qual++") != NULL &&
	      strstr(a, "hap_mgmt_desc.other_valid = 1u") != NULL);
	check("desc-mgmt row contract", strstr(h, "tx-witness desc-mgmt: captured=%u posts=%u qual=%u") != NULL &&
	      strstr(h, "lastother=") != NULL && strstr(h, "reason=no-mgmt-node") != NULL);
	check("ctx-init/txq2 retained", strstr(h, "tx-witness ctx-init:") != NULL &&
	      strstr(h, "u32 lim = n < 8u ? n : 8u") != NULL);
	check("no writes", strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL &&
	      strstr(a, "hi5622_fw_ram_write(") == NULL &&
	      strstr(a, "hi5622_reg_write(") == NULL);
	free(h); free(a);
	printf("A58 desc-raw/mgmt-filter KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
