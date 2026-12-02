/*
 * stockparity_kat_stock_setmac_once.c - host KAT for the TrackA-5
 * stock_setmac_once rung (lane wifi-emission-control, 2026-12-02).
 *
 * Compiles the SAME portable sources the kernel module compiles:
 *   tree/hi5622_stock_setmac_once.c  (the parameter/flow gate + the two probes)
 *   tree/hi5622_vap_set_mac.c        (the ONE 36-byte key-0x0000 frame builder)
 * and asserts:
 *   1. the DEFAULT IDENTITY: stock_setmac_once = 0 returns a disabled decision
 *      for every flow (the accepted line's bytes/accesses stay);
 *   2. the fail-closed flow gate: the stock path requires beacon_static=1,
 *      vap_set_mac=1, set_mac_twice=0, vap_add_body6=0, vap_two_cycle=0 and
 *      role_temp_write=0; every conflict is -EINVAL; >1 is -EINVAL;
 *   3. the read-only probe: clean -> 0; dirty create-mode byte -> -EIO; a
 *      nonzero per-link role byte -> 0 WITH the INFO marker at BOTH stages
 *      (LOG-ONLY: the 2026-12-02 bench round258 read 0x4B on a real pre-post
 *      boot - it must never refuse); and a ZEROED probe (unresolved mctx, or
 *      an unresolved VAP object at PRE_POST) -> -ENODEV at BOTH stages (a
 *      zeroed probe is invalid, never a trivial gate3e9==0 pass);
 *   4. the byte extractors (u8[mctx+0x3E9] / u8[per-link+1] from the words);
 *   5. the verdict/status strings;
 *   6. the ONE frame is the unchanged historic hi5622_vap_set_mac_build()
 *      36-byte g0 id1 key-0x0000 frame (MAC + 00 00 + 4 x FF tail);
 *   7. the SOURCE LEVEL no-write/no-new-post property: hi5622_scan.c still has
 *      the accepted line's 12 hi5622_fw_ram_write() call sites and 29
 *      hi5622_frame_post() call sites (the rung adds none), and the pure
 *      module contains no device access at all.
 * C99, no kernel.  Lane wifi-emission-control TrackA-5, 2026-12-02.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_stock_setmac_once.h"
#include "hi5622_vap_set_mac.h"

static int pass_n, fail_n;

static void check(int cond, const char *what)
{
	if (cond) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s\n", what);
	}
}

static void check_i32(int got, int want, const char *what)
{
	if (got == want) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got %d, want %d)\n", what, got, want);
	}
}

static void check_u32(unsigned int got, unsigned int want, const char *what)
{
	if (got == want) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got %u, want %u)\n", what, got, want);
	}
}

static void check_bytes(const u8 *got, const u8 *want, unsigned int n,
			const char *what)
{
	unsigned int i;

	if (memcmp(got, want, n) == 0) {
		pass_n++;
		return;
	}
	fail_n++;
	printf("FAIL: %s\n  got :", what);
	for (i = 0; i < n; i++)
		printf(" %02x", got[i]);
	printf("\n  want:");
	for (i = 0; i < n; i++)
		printf(" %02x", want[i]);
	printf("\n");
}

/* the g0-id1 family body starts at wire offset 24 (12-B HCC header + 8-B
 * token + key u16 + len u16); the key is at 20, the length at 22. */
#define WIRE_BODY_OFF	24u
#define WIRE_KEY_OFF	20u
#define WIRE_LEN_OFF	22u

static unsigned int wire_get16(const u8 *w, unsigned int off)
{
	return (unsigned int)w[off] | ((unsigned int)w[off + 1u] << 8);
}

/* =====================================================================
 * 1. the parameter/flow gate
 * ===================================================================*/
static int sso_gate(unsigned int parm, unsigned int bs, unsigned int vsm,
		    unsigned int smt, unsigned int ab6, unsigned int v2c,
		    unsigned int rtw, struct hi5622_stock_setmac_once_plan *out)
{
	return hi5622_stock_setmac_once_plan(parm, bs, vsm, smt, ab6, v2c,
					     rtw, out);
}

static void kat_gate(void)
{
	struct hi5622_stock_setmac_once_plan p;

	/* DEFAULT IDENTITY: 0 is off regardless of the flow, and the decision
	 * stays all-zero (the accepted line's bytes and accesses). */
	memset(&p, 0xff, sizeof(p));
	check_i32(sso_gate(0u, 0u, 0u, 0u, 0u, 0u, 0u, &p), 0,
		  "gate: stock_setmac_once=0 accepted for any flow");
	check(!p.enabled, "gate: default 0 leaves the rung disabled");
	check_i32(sso_gate(0u, 1u, 1u, 1u, 2u, 1u, 1u, &p), 0,
		  "gate: default 0 never turns another knob into a refusal");
	check(!p.enabled, "gate: default 0 disabled with a hostile flow");

	/* THE STOCK PATH: the full accepted-line flow with the mode-2 write and
	 * the second post switched OFF. */
	memset(&p, 0, sizeof(p));
	check_i32(sso_gate(1u, 1u, 1u, 0u, 0u, 0u, 0u, &p), 0,
		  "gate: the full stock flow accepted");
	check(p.enabled, "gate: stock_setmac_once=1 enabled on the stock flow");
	check_i32(sso_gate(2u, 1u, 1u, 0u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: stock_setmac_once=2 refused");
	check_i32(sso_gate(0xffffffffu, 1u, 1u, 0u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: stock_setmac_once=UINT_MAX refused");

	/* every required flow condition, one at a time */
	check_i32(sso_gate(1u, 0u, 1u, 0u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: needs beacon_static=1 (the create/set_mac ladder)");
	check_i32(sso_gate(1u, 1u, 0u, 0u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: needs vap_set_mac=1 (the ONE frame)");
	check_i32(sso_gate(1u, 1u, 2u, 0u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: vap_set_mac=2 refused (no such mode)");
	check_i32(sso_gate(1u, 1u, 1u, 1u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: set_mac_twice=1 refused (the stock never posts twice)");
	check_i32(sso_gate(1u, 1u, 1u, 2u, 0u, 0u, 0u, &p), -EINVAL,
		  "gate: set_mac_twice=2 refused");
	check_i32(sso_gate(1u, 1u, 1u, 0u, 2u, 0u, 0u, &p), -EINVAL,
		  "gate: vap_add_body6=2 refused (record branch create)");
	check_i32(sso_gate(1u, 1u, 1u, 0u, 1u, 0u, 0u, &p), -EINVAL,
		  "gate: vap_add_body6=1 refused");
	check_i32(sso_gate(1u, 1u, 1u, 0u, 0u, 1u, 0u, &p), -EINVAL,
		  "gate: vap_two_cycle=1 refused (not the historic ladder)");
	check_i32(sso_gate(1u, 1u, 1u, 0u, 0u, 0u, 1u, &p), -EINVAL,
		  "gate: role_temp_write=1 refused (record role window)");
	check_i32(sso_gate(1u, 1u, 1u, 0u, 0u, 0u, 0u, NULL), -EINVAL,
		  "gate: NULL plan refused");
}

/* =====================================================================
 * 2. the byte extractors
 * ===================================================================*/
static void kat_bytes(void)
{
	check_u32(hi5622_stock_setmac_once_gate3e9(0x00000000u), 0u,
		  "bytes: gate word 0 -> create-mode 0");
	check_u32(hi5622_stock_setmac_once_gate3e9(0x00000200u), 2u,
		  "bytes: gate word 0x200 -> create-mode 2");
	check_u32(hi5622_stock_setmac_once_gate3e9(0xfffffeffu), 0xfeu,
		  "bytes: create-mode is bits 8..15 only");
	check_u32(hi5622_stock_setmac_once_perlink_byte(0x00000000u), 0u,
		  "bytes: per-link word 0 -> role 0");
	check_u32(hi5622_stock_setmac_once_perlink_byte(0x00000100u), 1u,
		  "bytes: per-link word 0x100 -> role 1");
	check_u32(hi5622_stock_setmac_once_perlink_byte(0x0000ff00u), 0xffu,
		  "bytes: role is bits 8..15 only");
}

/* =====================================================================
 * 3. the read-only probe gate
 * ===================================================================*/
static int sso_probe(unsigned int stage,
		     const struct hi5622_stock_setmac_once_obs *o,
		     struct hi5622_stock_setmac_once_probe_result *r)
{
	memset(r, 0, sizeof(*r));
	return hi5622_stock_setmac_once_probe(stage, o, r);
}

static void kat_probe(void)
{
	struct hi5622_stock_setmac_once_obs o;
	struct hi5622_stock_setmac_once_probe_result r;

	/* ENTRY and PRE_POST: a zeroed probe (mctx unresolved / windows not
	 * programmed) is INVALID - it must refuse, never pass gate3e9==0 trivially. */
	memset(&o, 0, sizeof(o));
	check_i32(sso_probe(HI5622_SSO_STAGE_ENTRY, &o, &r), -ENODEV,
		  "probe(entry): zeroed probe refused (-ENODEV)");
	check_u32(r.informational, 0u,
		  "probe(entry): a refusal is never marked informational");

	memset(&o, 0, sizeof(o));
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	check_i32(sso_probe(HI5622_SSO_STAGE_ENTRY, &o, &r), 0,
		  "probe(entry): clean chain-A state passes");
	check_u32(r.informational, 0u,
		  "probe(entry): clean role byte 0 is a plain pass (no INFO marker)");

	o.gate_word = 0x00000200u;
	check_i32(sso_probe(HI5622_SSO_STAGE_ENTRY, &o, &r), -EIO,
		  "probe(entry): dirty create-mode byte refused (-EIO)");
	o.gate_word = 0u;

	/* The per-link role byte is LOG-ONLY at BOTH stages: a nonzero value is a
	 * PASS with the INFO marker, never a refusal (round258's live evidence). */
	memset(&o, 0, sizeof(o));
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	o.perlink_word = 0x00000100u;
	check_i32(sso_probe(HI5622_SSO_STAGE_ENTRY, &o, &r), 0,
		  "probe(entry): nonzero per-link role byte PASSES (log-only)");
	check_u32(r.informational, 1u,
		  "probe(entry): nonzero per-link role byte sets the INFO marker");

	/* PRE_POST: the definitive gate after the key-0x0064 create. */
	memset(&o, 0, sizeof(o));
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), 0,
		  "probe(pre-post): clean chain-A state passes");
	check_u32(r.informational, 0u,
		  "probe(pre-post): clean role byte 0 is a plain pass");

	o.gate_word = 0x00000200u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), -EIO,
		  "probe(pre-post): dirty create-mode byte refused (-EIO)");

	/* The create-mode refusal is for ANY nonzero value, not only the record
	 * mode 2: gate3e9 == 1 must refuse too. */
	o.gate_word = 0x00000100u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), -EIO,
		  "probe(pre-post): gate3e9=1 (any nonzero create-mode) refused (-EIO)");
	o.gate_word = 0u;

	/* round258: the pre-post probe read per-link[+1]=75 (0x4B) on a real boot
	 * and the old classifier refused the AP start.  Byte 1 of the observed
	 * word 0x00004b00 is 0x4B; it must now PASS with the INFO marker. */
	memset(&o, 0, sizeof(o));
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	o.perlink_word = 0x00004b00u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), 0,
		  "probe(pre-post): role byte 0x4B (round258) PASSES (was a refusal)");
	check_u32(r.informational, 1u,
		  "probe(pre-post): role byte 0x4B sets the INFO marker");

	/* The create-mode refusal is independent of the log-only role byte. */
	o.gate_word = 0x00000200u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), -EIO,
		  "probe(pre-post): create-mode refusal survives a nonzero role byte");
	o.gate_word = 0u;

	/* An unbound per-link (word 0) is not observable - allowed, logged. */
	memset(&o, 0, sizeof(o));
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), 0,
		  "probe(pre-post): zero per-link word = not observable, allowed");
	check_u32(r.informational, 0u,
		  "probe(pre-post): zero per-link word has no INFO marker");

	/* PRE_POST cannot prove the state without the runtime objects. */
	memset(&o, 0, sizeof(o));
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), -ENODEV,
		  "probe(pre-post): unresolved mctx refused (-ENODEV)");
	o.mctx = 0x00150000u;
	check_i32(sso_probe(HI5622_SSO_STAGE_PRE_POST, &o, &r), -ENODEV,
		  "probe(pre-post): zero VAP object refused (-ENODEV)");

	memset(&o, 0, sizeof(o));
	check_i32(hi5622_stock_setmac_once_probe(HI5622_SSO_STAGE_ENTRY, NULL, &r),
		  -EINVAL, "probe: NULL observation refused");
	check_i32(hi5622_stock_setmac_once_probe(HI5622_SSO_STAGE_ENTRY, &o, NULL),
		  -EINVAL, "probe: NULL result refused");
	check_i32(sso_probe(99u, &o, &r), -EINVAL,
		  "probe: unknown stage refused");
}

/* =====================================================================
 * 4. the verdict / status strings (the dmesg + sysfs contract)
 * ===================================================================*/
static void kat_strings(void)
{
	struct hi5622_stock_setmac_once_plan p;
	struct hi5622_stock_setmac_once_obs o;
	char buf[160];
	int n;

	memset(&p, 0, sizeof(p));
	check(strstr(hi5622_stock_setmac_once_verdict(&p), "off") != NULL,
	      "verdict: default plan says off");
	p.enabled = true;
	check(strstr(hi5622_stock_setmac_once_verdict(&p), "interlock+probe") != NULL,
	      "verdict: armed plan says interlock+probe (not new behaviour)");
	check(strstr(hi5622_stock_setmac_once_verdict(&p), "LOG-ONLY") != NULL,
	      "verdict: armed plan says the per-link role byte is LOG-ONLY");
	check(strstr(hi5622_stock_setmac_once_verdict(NULL), "invalid") != NULL,
	      "verdict: NULL plan says invalid");

	memset(&o, 0, sizeof(o));
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_ENTRY, &o, -ENODEV), "invalid") != NULL,
	      "probe verdict: zeroed probe says invalid (never a pass)");
	o.mctx = 0x00150000u;
	o.vap_object = 0x01010f18u;
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, 0), "clean") != NULL,
	      "probe verdict: clean state");
	o.gate_word = 0x00000200u;
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, -EIO),
			"create-mode") != NULL,
	      "probe verdict: dirty create-mode byte named");
	o.gate_word = 0u;
	o.perlink_word = 0x00004b00u;
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, 0),
			"informational") != NULL,
	      "probe verdict: nonzero role byte (0x4B) says informational, not dirty");
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, 0),
			"LOG-ONLY") != NULL,
	      "probe verdict: nonzero role byte is LOG-ONLY, never a refusal");
	memset(&o, 0, sizeof(o));
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, -ENODEV),
			"invalid") != NULL,
	      "probe verdict: zeroed pre-post probe says invalid");
	o.mctx = 0x00150000u;
	check(strstr(hi5622_stock_setmac_once_probe_verdict(
			HI5622_SSO_STAGE_PRE_POST, &o, -ENODEV),
			"unresolvable") != NULL,
	      "probe verdict: zero VAP object at pre-post says unresolvable");

	memset(buf, 0, sizeof(buf));
	n = hi5622_stock_setmac_once_status_line(1u, 2u, 1u, -EIO, buf,
						 sizeof(buf));
	check(n > 0, "status line: positive length");
	check(strstr(buf, "stock_setmac_once: param=1") != NULL,
	      "status line: names the parameter");
	check(strstr(buf, "stock-single") != NULL,
	      "status line: names the stock-single mode");
	check(strstr(buf, "posted=2") != NULL && strstr(buf, "refused=1") != NULL,
	      "status line: posts/refusals");
	check_i32(hi5622_stock_setmac_once_status_line(0u, 0u, 0u, 0, buf,
						       sizeof(buf)) > 0, 1,
		  "status line: default mode formats");
	check_i32(hi5622_stock_setmac_once_status_line(0u, 0u, 0u, 0, NULL, 0u),
		  -EINVAL, "status line: NULL buffer refused");
}

/* =====================================================================
 * 5. the ONE frame is the unchanged historic 36-byte key-0x0000 builder
 * ===================================================================*/
static void kat_one_frame(void)
{
	static const u8 mac[6] = { 0x02u, 0x00u, 0x68u, 0x69u, 0x35u, 0x01u };
	static const u8 want_body[8] = { 0x02u, 0x00u, 0x68u, 0x69u, 0x35u,
					 0x01u, 0x00u, 0x00u };
	struct hi5622_vap_set_mac_plan plan;
	u8 wire[64];
	size_t len = 0;
	int rc;

	rc = hi5622_vap_set_mac_plan(1u, 1u, 0u, &plan);
	check_i32(rc, 0, "one frame: vap_set_mac plan accepted");
	check(plan.post, "one frame: post armed");
	memset(wire, 0, sizeof(wire));
	rc = hi5622_vap_set_mac_build(wire, sizeof(wire), &len, &plan, mac);
	check_i32(rc, 0, "one frame: builder accepted");
	check_u32((unsigned int)len, HI5622_VAP_SET_MAC_WIRE_LEN,
		  "one frame: wire length 36");
	check_u32(wire_get16(wire, 4u), 0x0024u, "one frame: total field 0x24");
	check_u32(wire_get16(wire, WIRE_KEY_OFF), 0x0000u,
		  "one frame: key 0x0000 (set_mac)");
	check_u32(wire_get16(wire, WIRE_LEN_OFF), 8u, "one frame: body len 8");
	check_u32(wire[0], 0u, "one frame: header group 0");
	check_u32(wire[1], 1u, "one frame: header alloc nibble 1");
	check_u32(wire[3], 0u, "one frame: field B = module 0");
	check_u32(wire[16], 1u, "one frame: inherited token byte");
	check_bytes(wire + WIRE_BODY_OFF, want_body, 8u,
		    "one frame: body = VAP MAC + 00 00 (create-mode 0 path)");
	check_bytes(wire + WIRE_BODY_OFF + 8u, (const u8 *)"\xff\xff\xff\xff",
		    4u, "one frame: inherited 4 x FF tail");
}

/* =====================================================================
 * 6. SOURCE-LEVEL default identity and no-write/no-new-post property
 * ===================================================================*/
static unsigned int count_of(const char *path, const char *needle)
{
	FILE *fp = fopen(path, "r");
	char line[1024];
	unsigned int n = 0;

	if (!fp)
		return 0xffffffffu;
	while (fgets(line, sizeof(line), fp)) {
		const char *p = line;

		while ((p = strstr(p, needle)) != NULL) {
			n++;
			p += strlen(needle);
		}
	}
	fclose(fp);
	return n;
}

static void kat_src_identity(void)
{
	FILE *fp;
	char line[1024];
	unsigned int w = 0, uninit = 0, parm = 0, plan = 0;
	int pure_has_device_write = 0, pure_has_frame_post = 0;

	/* the parameter is an UNINITIALISED unsigned int (C zero) with its
	 * module_param_named registration and exactly one plan call wired to it */
	fp = fopen("hi5622_scan.c", "r");
	if (!fp) {
		check(0, "default identity: hi5622_scan.c readable (run from the tree dir)");
		return;
	}
	while (fgets(line, sizeof(line), fp)) {
		if (strstr(line, "static unsigned int hi5622_stock_setmac_once;"))
			uninit++;
		if (strstr(line, "module_param_named(stock_setmac_once, hi5622_stock_setmac_once"))
			parm++;
		if (strstr(line, "hi5622_stock_setmac_once_plan(hi5622_stock_setmac_once"))
			plan++;
	}
	fclose(fp);
	check_u32(uninit, 1u,
		  "default identity: hi5622_stock_setmac_once is uninitialised (defaults to 0)");
	check_u32(parm, 1u,
		  "default identity: the stock_setmac_once module_param_named is registered");
	check_u32(plan, 1u,
		  "default identity: the parameter drives exactly one plan call");

	/* The stock rung adds NO device write and NO new frame-post call to the
	 * AP-start layer: the call-site counts are the accepted line's. */
	w = count_of("hi5622_scan.c", "hi5622_fw_ram_write(");
	check_u32(w, 12u,
		  "no-write: hi5622_scan.c still has the accepted line's 12 firmware-RAM write call sites");
	w = count_of("hi5622_scan.c", "hi5622_frame_post(");
	check_u32(w, 29u,
		  "no-new-post: hi5622_scan.c still has the accepted line's 29 frame-post call sites");
	w = count_of("hi5622_scan.c", "HI5622_SSO_STAGE_ENTRY");
	check(w >= 1u, "probe wiring: the entry probe stage is used in start_ap");
	w = count_of("hi5622_scan.c", "HI5622_SSO_STAGE_PRE_POST");
	check(w >= 1u, "probe wiring: the pre-post probe stage is used before the set_mac post");
	/* Three armed-path sites: the pre-post gate, the one-post counter and the
	 * fresh-create requirement in the VAP-create group (a base latch/restart
	 * would otherwise silently skip the ONE set_mac). */
	w = count_of("hi5622_scan.c", "HI5622_SSO_PARM_MAX");
	check_u32(w, 3u,
		  "fail-closed wiring: the armed path has exactly the 3 expected sites");
	/* The dmesg contract: a nonzero per-link role byte is logged with the
	 * informational-only wording, never presented as a dirty/refused byte. */
	w = count_of("hi5622_scan.c", "informational-only on this firmware");
	check(w >= 1u,
	      "log contract: the probe dmesg line marks the per-link role byte informational-only");

	/* The pure module has no device access at all. */
	pure_has_device_write = (int)count_of("hi5622_stock_setmac_once.c",
					      "hi5622_fw_ram_write");
	pure_has_frame_post = (int)count_of("hi5622_stock_setmac_once.c",
					    "hi5622_frame_post");
	check(pure_has_device_write == 0,
	      "pure module: no firmware-RAM write call site");
	check(pure_has_frame_post == 0,
	      "pure module: no frame-post call site");
}

int main(void)
{
	printf("== TrackA-5 stock_setmac_once host KAT ==\n");
	kat_gate();
	kat_bytes();
	kat_probe();
	kat_strings();
	kat_one_frame();
	kat_src_identity();
	/* The expected check count is pinned: a silently lost/gated case fails the
	 * KAT instead of passing with fewer assertions. */
	check_u32((unsigned int)(pass_n + fail_n), 86u,
		  "KAT: expected 86 checks ran (a lost case is a failure)");
	printf("stock_setmac_once host KAT: %d passed, %d failed, %d total\n",
	       pass_n, fail_n, pass_n + fail_n);
	return fail_n ? 1 : 0;
}
