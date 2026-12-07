/* A55j (2026-12-07) host KAT - W-CLASS2/W-DESC2/W-TXQ2 witness guard:
 * per-uid slot record + idx scan, live rate context, PKTRAM descriptor field
 * extraction (+0xCC/+0xE4/+0x62/+0x0E/+0x5C/+0x60/+0x61/+0x64), the r0-fix
 * TXQ2 formula B=u32[0x0015E408]; ctrl=B+0x410+0x28*ac, explicit reasons,
 * log ids, no writes. Run from the tree root. */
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
	check("h2d_send.c readable", h != NULL);
	if (!h) return 1;
	check("rows before bandstage",
	      before(h, "tx-witness class2:", "h2d_bandstage_show(ctx, h, buf,") &&
	      before(h, "tx-witness desc:", "h2d_bandstage_show(ctx, h, buf,") &&
	      before(h, "tx-witness txq2:", "h2d_bandstage_show(ctx, h, buf,"));
	check("slot record + idx scan", strstr(h, "0x0014bf2cu") != NULL &&
	      strstr(h, "0x0018b34cu") != NULL && strstr(h, "0x514u") != NULL);
	check("live rate context fields",
	      strstr(h, "+ 0x3cu") != NULL && strstr(h, "+ 0x7cu") != NULL &&
	      strstr(h, "+ 0x108u") != NULL && strstr(h, "+ 0x140u") != NULL &&
	      strstr(h, "+ 0x2b8u") != NULL && strstr(h, "+ 0x328u") != NULL);
	check("compact rate entry + binding words",
	      strstr(h, "0x360u") != NULL && strstr(h, "0x0010650cu") != NULL &&
	      strstr(h, "+ 0x508u") != NULL && strstr(h, "+ 0x50cu") != NULL &&
	      strstr(h, "+ 0x510u") != NULL);
	check("descriptor field extraction",
	      strstr(h, "last + 0xccu") != NULL && strstr(h, "last + 0xe4u") != NULL &&
	      strstr(h, "last + 0x62u") != NULL && strstr(h, "last + 0x5cu") != NULL &&
	      strstr(h, "last + 0x0cu") != NULL);
	check("r0-fix TXQ2 formula",
	      strstr(h, "0x0015e408u") != NULL &&
	      strstr(h, "0x410u + 0x28u * ac") != NULL &&
	      strstr(h, "hi5622_reg_read_ca(ctx, db)") != NULL);
	check("explicit reasons",
	      strstr(h, "reason=slot-record-zero") != NULL &&
	      strstr(h, "reason=ctx-init-never-ran") != NULL &&
	      strstr(h, "r=no-tail") != NULL &&
	      strstr(h, "reason=band-obj-unresolved") != NULL &&
	      strstr(h, "reason=no-inwindow-sample") != NULL);
	check("first+last samples in fixed AC order (A55k budget)",
	      strstr(h, "h2d_w_ac_order") != NULL &&
	      strstr(h, "si ? \"last\" : \"first\"") != NULL);
	check("log ids extended set",
	      strstr(h, "0x02d4u") != NULL && strstr(h, "0x030fu") != NULL &&
	      strstr(h, "0x0332u") != NULL);
	check("no writes", strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	check("previous rows intact", strstr(h, "tx-witness w3b-ext:") != NULL &&
	      strstr(h, "tx-witness class:") != NULL &&
	      strstr(h, "tx-witness logstore-window:") != NULL);
	free(h);
	printf("A55j class2/desc/txq2 KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
