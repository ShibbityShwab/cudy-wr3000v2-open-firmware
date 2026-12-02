/*
 * stockparity_kat_rx_attrib.c - host KAT for the PHASE2 RX attribution
 * instrument (lane wifi-emission-control, 2026-12-02).
 *
 * Compiles the SAME portable source the kernel module compiles:
 *   tree/hi5622_mgmt_logic.c   (the g1-id13 size classifier, the band-object
 *                               last-auth snapshot decode/format helpers and the
 *                               pair-B constant assertion)
 * and asserts:
 *   1. the pair-B constant fix: pair B word0 CAs are the explicit
 *      0x400420F4/0x400620F4, pair A stays at chain base +0x00/+0x04, and the
 *      historic "chain base + 0xF4" arithmetic is the WRONG address
 *      0x400421E0/0x400621E0 (the source of the FALSE pair B=0 line);
 *   2. the g1-id13 size classifier + bucket histogram: KAT cases 30 -> AUTH30,
 *      191 -> B160_511, 42 -> B40_79, 24 -> B24_39, 600 -> OTHER,
 *      wire_len 60 -> frame_len 0 -> OTHER, wire_len 59 -> -EINVAL guard and
 *      wire_len > 0xffff -> -EINVAL guard (the HCC total is a u16);
 *   3. the last-auth snapshot decode: the four aligned firmware-RAM words ->
 *      ts/seq/SA[6]/dur, and the lower-case colon MAC formatter;
 *   4. the SOURCE-LEVEL read-only property of the new instrument: the
 *      rx_attrib_show() region contains firmware-RAM/device reads but NO
 *      write helper, no writel/writeb/writew and no mutex_lock; the g1-id13
 *      census hook sits at the TOP of hi5622_hcc_deliver() (hcc.c) BEFORE
 *      the ap_mlme/mgmt dispatch and has exactly ONE call site (V-ADDR
 *      C3/W1: AP_MLME=1 claims management id13 frames, so a census inside
 *      hi5622_mgmt_deliver() would read 0); the cfg80211 attribute/source
 *      wiring and the scan pair-B read sites are present.
 * C99, no kernel, no device.  Run from the driver tree directory.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_mgmt_logic.h"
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

static void check_str(const char *got, const char *want, const char *what)
{
	if (got && want && strcmp(got, want) == 0) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got '%s', want '%s')\n", what,
		       got ? got : "(null)", want ? want : "(null)");
	}
}

/* ------------------------------------------------------------------ */
/* 1. pair-B constant fix                                              */
/* ------------------------------------------------------------------ */
static void kat_pair_b_constants(void)
{
	check_i32(himg_vap_set_mac_pairb_constants_ok(), 0,
		  "pairB: the patched constants satisfy the decoded relation");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_CHAIN_B0, 0x400420ecu,
		  "pairB: band0 chain base stays 0x400420EC (pair A word0)");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_CHAIN_B1, 0x400620ecu,
		  "pairB: band1 chain base stays 0x400620EC (pair A word0)");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA, 0x400420f4u,
		  "pairB: band0 pair-B word0 CA is the explicit 0x400420F4");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA, 0x400620f4u,
		  "pairB: band1 pair-B word0 CA is the explicit 0x400620F4");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_IDX0_OFF, 0x00ecu,
		  "pairB: pair-A word0 offset stays +0x00 from the +0xEC base");
	check_u32((unsigned int)HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF, 0x0004u,
		  "pairB: pair-A word1 offset is +0x04 (NOT +0xF4)");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 +
				 HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF),
		  0x400420f0u, "pairB: band0 pair-A word1 is CA 0x400420F0");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_CHAIN_B1 +
				 HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF),
		  0x400620f0u, "pairB: band1 pair-A word1 is CA 0x400620F0");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 + 0x00f4u),
		  0x400421e0u,
		  "pairB: the historic chain-base +0xF4 arithmetic is 0x400421E0 (wrong word)");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_CHAIN_B1 + 0x00f4u),
		  0x400621e0u,
		  "pairB: band1 historic +0xF4 arithmetic is 0x400621E0 (wrong word)");
	check(HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA !=
	      HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 + 0x00f4u,
	      "pairB: the pair-B read CA is NOT the buggy +0xF4 address");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA +
				 HI5622_VAP_SET_MAC_SMAC_PAIR_B_W1_OFF),
		  0x400420f8u, "pairB: band0 pair-B word1 is CA 0x400420F8");
	check_u32((unsigned int)(HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA +
				 HI5622_VAP_SET_MAC_SMAC_PAIR_B_W1_OFF),
		  0x400620f8u, "pairB: band1 pair-B word1 is CA 0x400620F8");
}

/* ------------------------------------------------------------------ */
/* 2. g1-id13 size classifier + bucket histogram                       */
/* ------------------------------------------------------------------ */
static void kat_id13_classifier(void)
{
	himg_u32 fl = 0xffffffffu;

	check_i32(himg_id13_size_class(90u, &fl), HIMG_ID13_CLASS_AUTH30,
		  "id13: wire_len 90 (30-B frame) -> AUTH30");
	check_u32((unsigned int)fl, 30u, "id13: wire_len 90 -> frame_len 30");
	check_i32(himg_id13_size_class(90u, NULL), HIMG_ID13_CLASS_AUTH30,
		  "id13: the frame_len out-pointer is optional");
	check_i32(himg_id13_size_class(251u, &fl), HIMG_ID13_CLASS_B160_511,
		  "id13: wire_len 251 (191-B frame) -> B160_511");
	check_u32((unsigned int)fl, 191u, "id13: wire_len 251 -> frame_len 191");
	check_i32(himg_id13_bucket(191u), HIMG_ID13_BUCKET_B160_511,
		  "id13: frame_len 191 -> B160_511 bucket");
	check_i32(himg_id13_size_class(102u, &fl), HIMG_ID13_CLASS_B40_79,
		  "id13: frame_len 42 -> B40_79");
	check_u32((unsigned int)fl, 42u, "id13: wire_len 102 -> frame_len 42");
	check_i32(himg_id13_bucket(42u), HIMG_ID13_BUCKET_B40_79,
		  "id13: frame_len 42 -> B40_79 bucket");
	check_i32(himg_id13_size_class(84u, &fl), HIMG_ID13_CLASS_B24_39,
		  "id13: frame_len 24 -> B24_39");
	check_i32(himg_id13_bucket(24u), HIMG_ID13_BUCKET_B24_39,
		  "id13: frame_len 24 -> B24_39 bucket");
	check_i32(himg_id13_bucket(30u), HIMG_ID13_BUCKET_B24_39,
		  "id13: the 30-B auth frame ALSO falls in the B24_39 histogram bucket");
	check_i32(himg_id13_size_class(660u, &fl), HIMG_ID13_CLASS_OTHER,
		  "id13: frame_len 600 (>511) -> OTHER");
	check_i32(himg_id13_bucket(600u), HIMG_ID13_BUCKET_BOTHER,
		  "id13: frame_len 600 -> OTHER bucket");
	check_i32(himg_id13_bucket(511u), HIMG_ID13_BUCKET_B160_511,
		  "id13: frame_len 511 is the last B160_511 value");
	check_i32(himg_id13_bucket(512u), HIMG_ID13_BUCKET_BOTHER,
		  "id13: frame_len 512 -> OTHER bucket");
	check_i32(himg_id13_bucket(0u), HIMG_ID13_BUCKET_BOTHER,
		  "id13: frame_len 0 (<24) -> OTHER bucket");
	check_i32(himg_id13_size_class(60u, &fl), HIMG_ID13_CLASS_OTHER,
		  "id13: wire_len 60 -> frame_len 0 -> OTHER (guard passes, no frame)");
	check_u32((unsigned int)fl, 0u, "id13: wire_len 60 -> frame_len 0");
	check_i32(himg_id13_size_class(59u, &fl), -EINVAL,
		  "id13: wire_len 59 -> -EINVAL guard (shorter than the 60-B prefix)");
	check_i32(himg_id13_size_class(0x10000u, &fl), -EINVAL,
		  "id13: wire_len > 0xffff -> -EINVAL guard (HCC total is u16)");
	check_i32(himg_id13_frame_len(0xffffu, &fl), 0,
		  "id13: wire_len 0xffff is the last accepted wire value");
	check_u32((unsigned int)fl, 0xffc3u,
		  "id13: wire_len 0xffff -> frame_len 0xffc3");
	check_i32(himg_id13_frame_len(59u, &fl), -EINVAL,
		  "id13: frame_len guard rejects wire_len 59");
}

/* ------------------------------------------------------------------ */
/* 3. last-auth snapshot decode + MAC formatting                       */
/* ------------------------------------------------------------------ */
static void kat_auth_snapshot(void)
{
	struct himg_auth_snapshot s;
	himg_u32 seq_sa01, sa25;
	char m[18];
	int rc;

	/* SA = 02:00:68:69:35:01, seq 0x1234, ts 0xdeadbeef, dur 0x0044 */
	seq_sa01 = 0x00021234u;	/* SA[0]=0x02, SA[1]=0x00 in the top half */
	sa25 = 0x01356968u;	/* SA[2]=0x68, SA[3]=0x69, SA[4]=0x35, SA[5]=0x01 */
	memset(&s, 0, sizeof(s));
	rc = himg_auth_snapshot_decode(0xdeadbeefu, seq_sa01, sa25, 0x00000044u,
				       &s);
	check_i32(rc, 0, "snapshot: the four aligned words decode");
	check_u32((unsigned int)s.ts, 0xdeadbeefu, "snapshot: ts is the +0x1AC4 word");
	check_u32((unsigned int)s.seq, 0x1234u, "snapshot: seq is the +0x1AC8 low u16");
	check_u32((unsigned int)s.dur, 0x0044u, "snapshot: dur is the +0x1AD0 low u16");
	check(s.sa[0] == 0x02u && s.sa[1] == 0x00u && s.sa[2] == 0x68u &&
	      s.sa[3] == 0x69u && s.sa[4] == 0x35u && s.sa[5] == 0x01u,
	      "snapshot: SA[6] = 02:00:68:69:35:01 from +0x1AC8[31:16] and +0x1ACC");
	check_i32(himg_auth_snapshot_decode(0u, 0u, 0u, 0u, NULL), -EINVAL,
		  "snapshot: NULL out is refused");
	check_i32(himg_mac_to_str(s.sa, m, sizeof(m)), 17,
		  "mac_str: returns 17 characters");
	check_str(m, "02:00:68:69:35:01", "mac_str: lower-case colon form");
	check_i32(himg_mac_to_str(NULL, m, sizeof(m)), -EINVAL,
		  "mac_str: NULL mac is refused");
	check_i32(himg_mac_to_str(s.sa, NULL, sizeof(m)), -EINVAL,
		  "mac_str: NULL buf is refused");
	m[0] = 'x';
	check_i32(himg_mac_to_str(s.sa, m, 17), -ENOSPC,
		  "mac_str: a 17-byte buffer cannot hold the MAC + NUL");
	check_i32(himg_mac_to_str(s.sa, m, 18), 17,
		  "mac_str: an 18-byte buffer is the exact fit");
}

/* ------------------------------------------------------------------ */
/* 4. source-level read-only / wiring property                         */
/* ------------------------------------------------------------------ */
static char filebuf[512 * 1024];

static long slurp(const char *path, char *buf, size_t cap)
{
	FILE *fp = fopen(path, "r");
	size_t n;

	if (!fp)
		return -1;
	n = fread(buf, 1u, cap - 1u, fp);
	fclose(fp);
	buf[n] = '\0';
	return (long)n;
}

static int count_str(const char *hay, const char *needle)
{
	int n = 0;
	size_t len = strlen(needle);
	const char *p = hay;

	while ((p = strstr(p, needle)) != NULL) {
		n++;
		p += len;
	}
	return n;
}

static const char *region(const char *buf, const char *start, const char *end)
{
	static char tmp[512 * 1024];
	const char *s = strstr(buf, start);
	const char *e;
	size_t len;

	if (!s)
		return NULL;
	e = strstr(s, end);
	if (!e)
		return NULL;
	len = (size_t)(e - s);
	if (len >= sizeof(tmp))
		len = sizeof(tmp) - 1u;
	memcpy(tmp, s, len);
	tmp[len] = '\0';
	return tmp;
}

static void kat_source_property(void)
{
	const char *r;
	long n;

	n = slurp("hi5622_cfg80211.c", filebuf, sizeof(filebuf));
	check(n > 50000, "src: hi5622_cfg80211.c is readable from the tree dir");
	r = region(filebuf, "static ssize_t rx_attrib_show",
		   "static DEVICE_ATTR_RO(rx_attrib);");
	check(r != NULL, "src: the rx_attrib_show() region is present");
	if (r) {
		check(count_str(r, "hi5622_fw_ram_read(") >= 12,
		      "src: rx_attrib uses firmware-RAM reads (band/object/snapshot/counters)");
		check(count_str(r, "hi5622_reg_read_ca(") >= 5,
		      "src: rx_attrib uses device-CA reads (slots/mode/table/control)");
		check_u32((unsigned int)count_str(r, "writel("), 0u,
			  "src: rx_attrib has NO writel()");
		check_u32((unsigned int)count_str(r, "writeb("), 0u,
			  "src: rx_attrib has NO writeb()");
		check_u32((unsigned int)count_str(r, "writew("), 0u,
			  "src: rx_attrib has NO writew()");
		check_u32((unsigned int)count_str(r, "hi5622_fw_ram_write("), 0u,
			  "src: rx_attrib has NO firmware-RAM write helper");
		check_u32((unsigned int)count_str(r, "hi5622_reg_write"), 0u,
			  "src: rx_attrib has NO device-CA write helper");
		check_u32((unsigned int)count_str(r, "mutex_lock("), 0u,
			  "src: rx_attrib takes no mutex (cannot deadlock)");
		check(count_str(r, "windows_programmed") >= 1,
		      "src: rx_attrib has the windows_programmed fail-closed guard");
		check(count_str(r, "no reads") >= 1,
		      "src: the guard prints 'no reads' without touching the device");
		check(count_str(r, "HI5622_RX_ATTRIB_SLOTS") >= 2,
		      "src: the slot loop is bounded by the 16-slot constant");
		check(count_str(r, "HI5622_RX_ATTRIB_BAND_MAX") >= 2,
		      "src: the band loop is bounded by the 2-band constant");
	}
	check(count_str(filebuf, "&dev_attr_rx_attrib.attr") == 1,
	      "src: rx_attrib is registered in hi5622_cfg11_attrs[] exactly once");
	check(count_str(filebuf, "DEVICE_ATTR_RO(rx_attrib)") == 1,
	      "src: DEVICE_ATTR_RO(rx_attrib) is defined exactly once");
	check_u32((unsigned int)count_str(filebuf, "module_param_named(rx_attrib"),
		  0u, "src: rx_attrib adds NO module param (params stay 93)");

	n = slurp("hi5622_mgmt.c", filebuf, sizeof(filebuf));
	check(n > 10000, "src: hi5622_mgmt.c is readable from the tree dir");
	check(count_str(filebuf, "hi5622_mgmt_id13_census(") == 1,
	      "src: hi5622_mgmt.c has ONLY the census definition (no call site -> no double counting)");
	check(count_str(filebuf, "himg_id13_size_class(") >= 1,
	      "src: the census uses the pure size classifier");
	check(count_str(filebuf, "himg_id13_bucket(") >= 1,
	      "src: the census uses the pure bucket histogram");
	check(count_str(filebuf, "id13_events=") >= 1 &&
	      count_str(filebuf, "auth30=") >= 1 &&
	      count_str(filebuf, "probe191=") >= 1 &&
	      count_str(filebuf, "b24_39=") >= 1 &&
	      count_str(filebuf, "b40_79=") >= 1 &&
	      count_str(filebuf, "b80_159=") >= 1 &&
	      count_str(filebuf, "b160_511=") >= 1 &&
	      count_str(filebuf, "b_other=") >= 1 &&
	      count_str(filebuf, "min_wire=") >= 1 &&
	      count_str(filebuf, "max_wire=") >= 1,
	      "src: hi5622_mgmt_status prints every census counter (the mgmt: line)");

	/* V-ADDR C3/W1 (the AP_MLME=1 blocker): the census must run at the TOP
	 * of hi5622_hcc_deliver(), BEFORE the ap_mlme/mgmt dispatch, exactly
	 * once.  hi5622_ap_mlme_deliver() claims every management g1-id13 frame
	 * at the accepted fire line, so a census inside hi5622_mgmt_deliver()
	 * would never run for the probe/auth events. */
	n = slurp("hcc.c", filebuf, sizeof(filebuf));
	check(n > 1000, "src: hcc.c is readable from the tree dir");
	{
		const char *census = strstr(filebuf,
			"hi5622_mgmt_id13_census(hdr, wire_len);");
		const char *apmlme = strstr(filebuf,
			"if (!hi5622_ap_mlme_deliver(ctx, hdr, payload");
		const char *mgmt = strstr(filebuf,
			"hi5622_mgmt_deliver(ctx, hdr, payload");

		check(census != NULL,
		      "src: hi5622_hcc_deliver calls the id13 census");
		check(census && apmlme && census < apmlme,
		      "src: the census runs BEFORE hi5622_ap_mlme_deliver (AP_MLME=1 cannot starve it)");
		check(census && mgmt && census < mgmt,
		      "src: the census runs BEFORE hi5622_mgmt_deliver (dispatch-independent)");
		check(count_str(filebuf, "hi5622_mgmt_id13_census(") == 1,
		      "src: hcc.c has exactly ONE census call site (no double counting)");
	}
	n = slurp("hi5622_mgmt.h", filebuf, sizeof(filebuf));
	check(n > 1000, "src: hi5622_mgmt.h is readable from the tree dir");
	check(count_str(filebuf,
			"hi5622_mgmt_id13_census") >= 1,
	      "src: the census helper is declared in hi5622_mgmt.h");

	n = slurp("hi5622_scan.c", filebuf, sizeof(filebuf));
	check(n > 100000, "src: hi5622_scan.c is readable from the tree dir");
	check(count_str(filebuf, "HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA") >= 2 &&
	      count_str(filebuf, "HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA") >= 2,
	      "src: the pair-B read sites use the explicit PAIR_B0/1_CA constants");
	check(count_str(filebuf, "SMAC_IDX0_HI_OFF") >= 2,
	      "src: the pair-A word1 reads still use the +0x04 HI_OFF constant");

	n = slurp("hi5622_vap_set_mac.h", filebuf, sizeof(filebuf));
	check(n > 10000, "src: hi5622_vap_set_mac.h is readable from the tree dir");
	check(count_str(filebuf, "HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA") >= 1 &&
	      count_str(filebuf, "HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA") >= 1,
	      "src: the pair-B CA constants are defined in hi5622_vap_set_mac.h");
}

int main(void)
{
	printf("== PHASE2 rx-attrib host KAT ==\n");
	kat_pair_b_constants();
	kat_id13_classifier();
	kat_auth_snapshot();
	kat_source_property();
	/* The expected check count is pinned: a silently lost/gated case fails
	 * the KAT instead of passing with fewer assertions. */
	check_u32((unsigned int)(pass_n + fail_n), 84u,
		  "KAT: expected 84 checks ran (a lost case is a failure)");
	printf("PHASE2 rx-attrib host KAT: %d passed, %d failed, %d total\n",
	       pass_n, fail_n, pass_n + fail_n);
	return fail_n ? 1 : 0;
}
