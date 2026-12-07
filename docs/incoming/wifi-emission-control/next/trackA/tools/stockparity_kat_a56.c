/* A56 (2026-12-07) host KAT - the allowlisted 0x014D rate-context-init frames:
 * byte-exact against build/linux-kbuild/waves/round321-stockwrite/analysis/
 * ctx-init-frames.txt (8 x 54-B g0/id1 fb=4 key 0x014D wire frames), plus
 * source guards for the precheck/one-shot logic and the hardcoded allowlist. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "hi5622_ap_mlme_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static void hex(const u8 *p, size_t n, char *o)
{
	static const char d[] = "0123456789abcdef";
	size_t i;

	for (i = 0; i < n; i++) { o[2*i] = d[p[i] >> 4]; o[2*i+1] = d[p[i] & 0xf]; }
	o[2*n] = 0;
}
struct fr { u32 addr, val; const char *hex; };
int main(void) {
	static const struct fr fr[8] = {
		{ 0x0014bf2cu, 0x0c000000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031346266326320307830633030303030300000000000" },
		{ 0x0018b37cu, 0x01000000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386233376320307830313030303030300000000000" },
		{ 0x0018b854u, 0x0018b80cu, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386238353420307830303138623830630000000000" },
		{ 0x0018b6acu, 0x00002000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386236616320307830303030323030300000000000" },
		{ 0x0018b6c0u, 0x00002000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386236633020307830303030323030300000000000" },
		{ 0x0018b6d4u, 0x00002000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386236643420307830303030323030300000000000" },
		{ 0x0018b6e8u, 0x00002000u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386236653820307830303030323030300000000000" },
		{ 0x0018b858u, 0x001270a0u, "000100043600010000005a5a00000000010000004d011a006d6163203078303031386238353820307830303132373061300000000000" },
	};
	char body[26], buf[128];
	u8 wire[64];
	unsigned int i;

	check("body is 26 B incl NUL", hap_build_ctx_init_body(body, fr[0].addr, fr[0].val) == 26u && body[25] == 0);
	for (i = 0; i < 8u; i++) {
		size_t n;

		hap_build_ctx_init_body(body, fr[i].addr, fr[i].val);
		n = hap_build_cfg_event_ex(wire, sizeof(wire), 0x014du, (const u8 *)body, 26u, 4u, 0x00u);
		check("frame len 54", n == 54u);
		hex(wire, n, buf);
		check("frame byte-exact vs artifact", strcmp(buf, fr[i].hex) == 0);
	}
	{
		FILE *f = fopen("hi5622_ap_mlme.c", "rb");
		char *s = NULL; long n;

		if (f) { fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET); s = malloc((size_t)n+1); if (s && fread(s,1,(size_t)n,f)==(size_t)n) { s[n]=0; } else { free(s); s=NULL; } fclose(f); }
		check("ap_mlme.c readable", s != NULL);
		if (s) {
			check("8-entry hardcoded allowlist", strstr(s, "hap_ctx_init_addr[") != NULL && strstr(s, "HAP_CTX_INIT_N 8u") != NULL && strstr(s, "0x0014bf2cu") != NULL && strstr(s, "0x0018b858u") != NULL);
			check("0x014D key + fb=4 + zero pad", strstr(s, "0x014du, body, 26u, 4u, 0x00u") != NULL);
			check("read-only precheck gate", strstr(s, "precheck-failed target=") != NULL);
			check("one-shot guard", strstr(s, "ctx_init_attempted") != NULL);
			check("live user CA resolved", strstr(s, "hap_resolve_user_ca") != NULL);
			check("no generic write API", strstr(s, "module_param_named(fw_write") == NULL && strstr(s, "reg_write") == NULL);
			free(s);
		}
	}
	printf("A56 ctx-init frames KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
