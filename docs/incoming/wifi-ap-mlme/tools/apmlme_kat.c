/*
 * apmlme_kat.c - host KAT for the wifi-ap-mlme lane (lane tools).
 *
 * Compiles the SAME portable sources the kernel module compiles:
 *   tree/hi5622_ap_mlme_logic.c   (the lane's MLME logic)
 *   tree/hi5622_sta_ops_logic.c   (the reused station-record builders)
 *   tree/hi5622_mgmt_logic.c      (the reused g0 id6 mgmt TX carrier)
 * and asserts the literal wire bytes / state tables.  C99, no kernel.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ap_mlme_logic.h"
#include "hi5622_sta_ops_logic.h"
#include "hi5622_mgmt_logic.h"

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

static void check_eq_u32(unsigned int got, unsigned int want, const char *what)
{
	if (got == want) {
		pass_n++;
	} else {
		fail_n++;
		printf("FAIL: %s (got %u, want %u)\n", what, got, want);
	}
}

static void check_bytes(const unsigned char *got, const unsigned char *want,
			unsigned int n, const char *what)
{
	if (memcmp(got, want, n) == 0) {
		pass_n++;
	} else {
		unsigned int i;

		fail_n++;
		printf("FAIL: %s\n  got :", what);
		for (i = 0; i < n; i++)
			printf(" %02x", got[i]);
		printf("\n  want:");
		for (i = 0; i < n; i++)
			printf(" %02x", want[i]);
		printf("\n");
	}
}

/* =================================================================== */
static void kat_gate(void)
{
	check_eq_u32(hap_mlme_gate(0), 0u, "gate 0 = off (compiled default)");
	check_eq_u32(hap_mlme_gate(1), 1u, "gate 1 = on");
	check_eq_u32(hap_mlme_gate(2), 0u, "gate 2 = off (fail closed)");
	check_eq_u32(hap_mlme_gate(99), 0u, "gate 99 = off (fail closed)");
}

static void kat_fsm(void)
{
	/* the vendor table: 4 rows x 5 events; only five non-NULL entries */
	check_eq_u32(hap_fsm_ap_event(0, 0), HAP_FSM_ACT_NONE, "fsm 0/0 null");
	check_eq_u32(hap_fsm_ap_event(0, 4), HAP_FSM_ACT_NONE, "fsm 0/4 null");
	check_eq_u32(hap_fsm_ap_event(1, 0), HAP_FSM_ACT_RX_MGMT, "fsm 1/0 rx_mgmt");
	check_eq_u32(hap_fsm_ap_event(1, 4), HAP_FSM_ACT_MISC, "fsm 1/4 misc");
	check_eq_u32(hap_fsm_ap_event(2, 0), HAP_FSM_ACT_RX_MGMT, "fsm 2/0 duplicate up");
	check_eq_u32(hap_fsm_ap_event(2, 4), HAP_FSM_ACT_MISC, "fsm 2/4 misc");
	check_eq_u32(hap_fsm_ap_event(3, 0), HAP_FSM_ACT_NONE, "fsm 3/0 null");
	check_eq_u32(hap_fsm_ap_event(3, 4), HAP_FSM_ACT_MISC, "fsm 3/4 wait_start misc");
	check_eq_u32(hap_fsm_ap_event(4, 0), HAP_FSM_ACT_REJECT, "fsm state 4 rejected");
	check_eq_u32(hap_fsm_ap_event(0x10, 0), HAP_FSM_ACT_DELETED, "fsm STATE_BUTT deleted");
	check_eq_u32(hap_fsm_ap_event(1, 1), HAP_FSM_ACT_NONE, "fsm 1/1 null (types 1-3 unused)");
	check_eq_u32(hap_fsm_ap_event(1, 3), HAP_FSM_ACT_NONE, "fsm 1/3 null");
	check(!strcmp(hap_fsm_action_name(HAP_FSM_ACT_RX_MGMT), "ap_up_rx_mgmt"),
	      "fsm action name rx_mgmt");
	check(!strcmp(hap_fsm_action_name(HAP_FSM_ACT_REJECT), "reject-over-limit"),
	      "fsm action name reject");
}

static void kat_auth(void)
{
	/* a literal open-system auth request from a station */
	static const unsigned char req[30] = {
		0xb0, 0x00, 0x00, 0x00,
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,	/* addr1 = AP   */
		0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,	/* addr2 = STA  */
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,	/* addr3 = BSS  */
		0x30, 0x12,				/* seq 0x123    */
		0x00, 0x00, 0x01, 0x00, 0x00, 0x00,	/* alg 0 seq 1 status 0 */
	};
	static const unsigned char want_rsp[30] = {
		0xb0, 0x00, 0x00, 0x00,
		0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,	/* addr1 = STA  */
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,	/* addr2/3 = BSS */
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,
		0x00, 0x00,				/* our seq 0    */
		0x00, 0x00, 0x02, 0x00, 0x00, 0x00,	/* alg 0 seq 2 status 0 */
	};
	struct hap_auth_req parsed;
	struct hap_auth_plan plan;
	unsigned char frame[256];
	int n;

	check_eq_u32(hap_parse_auth_req(req, sizeof(req), &parsed), 0,
		     "auth req parsed");
	check(!memcmp(parsed.sa, req + 10, 6), "auth req SA = addr2");
	check(!memcmp(parsed.bssid, req + 16, 6), "auth req BSSID = addr3");
	check_eq_u32(parsed.alg, 0u, "auth req alg 0");
	check_eq_u32(parsed.seq, 1u, "auth req seq 1");

	check_eq_u32(hap_auth_rsp_plan(&parsed, &plan), 0, "open plan built");
	check_eq_u32(plan.action, HAP_AUTH_ACT_RESPOND, "open plan responds");
	check_eq_u32(plan.seq, 2u, "open plan seq 2");
	check_eq_u32(plan.status, 0u, "open plan status 0");
	check_eq_u32(plan.challenge_len, 0u, "open plan no challenge");
	check(!strcmp(hap_auth_plan_name(&plan), "open 30 B"), "open plan name");

	n = hap_build_auth_rsp(frame, sizeof(frame), parsed.sa, parsed.bssid,
			       0, plan.alg, plan.seq, plan.status, NULL, 0);
	check_eq_u32((unsigned int)n, HAP_AUTH_RSP_OPEN_LEN, "auth rsp = 30 bytes");
	check_bytes(frame, want_rsp, sizeof(want_rsp), "auth rsp literal bytes");

	/* retransmitted seq1 is answered identically */
	{
		struct hap_auth_req again = parsed;

		check_eq_u32(hap_auth_rsp_plan(&again, &plan), 0, "open retry plan");
		check_eq_u32(plan.seq, 2u, "open retry seq 2");
	}

	/* shared key: seq1 -> challenge, seq3 -> refusal */
	{
		struct hap_auth_req sh = parsed;

		sh.alg = HAP_AUTH_ALG_SHARED;
		sh.seq = 1;
		check_eq_u32(hap_auth_rsp_plan(&sh, &plan), 0, "shared seq1 plan");
		check_eq_u32(plan.action, HAP_AUTH_ACT_RESPOND, "shared seq1 responds");
		check_eq_u32(plan.challenge_len, HAP_SHARED_CHALLENGE_LEN,
			     "shared seq1 challenge 128 B");
		sh.seq = 3;
		check_eq_u32(hap_auth_rsp_plan(&sh, &plan), 0, "shared seq3 plan");
		check_eq_u32(plan.status, HAP_STATUS_UNSPECIFIED, "shared seq3 refused");
		check_eq_u32(plan.seq, 4u, "shared seq3 -> seq4");
	}
	/* unsupported algorithms answer with status 13 */
	{
		struct hap_auth_req sae = parsed;

		sae.alg = HAP_AUTH_ALG_SAE;
		check_eq_u32(hap_auth_rsp_plan(&sae, &plan), 0, "sae plan");
		check_eq_u32(plan.status, HAP_STATUS_ALG_UNSUPP, "sae status 13");
	}
	/* malformed: short / non-auth */
	check(hap_parse_auth_req(req, 10, &parsed) != 0, "short auth req refused");
	check(hap_parse_auth_req(req, sizeof(req), NULL) != 0, "null auth out refused");
	{
		unsigned char assoc_fc[30];

		memcpy(assoc_fc, req, sizeof(assoc_fc));
		assoc_fc[0] = 0x00;	/* assoc req, not auth */
		check(hap_parse_auth_req(assoc_fc, sizeof(assoc_fc), &parsed) != 0,
		      "assoc frame refused by the auth parser");
	}
}

static void kat_assoc(void)
{
	/* 0x0000 + cap 0x0431 + listen 10 + three IEs (rates, HT cap, RSN) */
	static const unsigned char req[28 + 10 + 2 + 2 + 26 + 2] = {
		0x00, 0x00, 0x00, 0x00,
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,	/* addr1 AP    */
		0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,	/* addr2 STA   */
		0x11, 0x22, 0x33, 0x44, 0x55, 0x66,	/* addr3 BSS   */
		0x10, 0x00,
		0x31, 0x04,				/* cap 0x0431  */
		0x0a, 0x00,				/* listen 10   */
		0x01, 0x08, 0x82, 0x84, 0x8b, 0x96, 0x0c, 0x12, 0x18, 0x24,
		0x2d, 0x1a, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x30, 0x02, 0x01, 0x00,		/* RSN IE       */
	};
	struct hap_assoc_req ar;
	unsigned char frame[256];
	static const unsigned char ies[6] = { 0x01, 0x04, 0x82, 0x84, 0x8b, 0x96 };
	unsigned char want[24 + 6 + 6];
	int n;

	check_eq_u32(hap_parse_assoc_req(req, sizeof(req), &ar), 0,
		     "assoc req parsed");
	check_eq_u32(ar.subtype, HAP_ST_ASSOC_REQ, "assoc req subtype 0");
	check(!memcmp(ar.sa, req + 10, 6), "assoc req SA = addr2");
	check_eq_u32(ar.cap, 0x0431u, "assoc req cap");
	check_eq_u32(ar.listen, 10u, "assoc req listen");
	check_eq_u32((unsigned int)ar.ies_len, sizeof(req) - 28u,
		     "assoc req IE length");
	check_eq_u32(ar.ies[0], HAP_IE_RATES, "assoc req first IE = rates");

	check_eq_u32(hap_assoc_cap_info(1, 0), 0x0431u, "assoc cap 2.4 privacy");
	check_eq_u32(hap_assoc_cap_info(0, 0), 0x0421u, "assoc cap 2.4 open");
	check_eq_u32(hap_assoc_cap_info(1, 1), 0x0411u, "assoc cap 5 privacy");
	check_eq_u32(hap_assoc_aid_field(1), 0xc001u, "aid field AID 1");
	check_eq_u32(hap_assoc_aid_field(0x0fff), 0xcfffu, "aid field AID 4095");

	n = hap_build_assoc_rsp(frame, sizeof(frame), ar.sa, ar.bssid,
				7, 1, 0, hap_assoc_cap_info(1, 0),
				ies, sizeof(ies));
	check_eq_u32((unsigned int)n, 24u + 6u + 6u, "assoc rsp = 36 bytes");
	memcpy(want, "\x10\x00\x00\x00", 4);
	memcpy(want + 4, req + 10, 6);		/* da  */
	memcpy(want + 10, req + 16, 6);		/* bss */
	memcpy(want + 16, req + 16, 6);
	want[22] = 0x70;			/* seq 7 << 4 */
	want[23] = 0x00;
	want[24] = 0x31;			/* cap 0x0431 */
	want[25] = 0x04;
	want[26] = 0x00;			/* status 0 */
	want[27] = 0x00;
	want[28] = 0x01;			/* AID field 0xc001 */
	want[29] = 0xc0;
	memcpy(want + 30, ies, sizeof(ies));
	check_bytes(frame, want, sizeof(want), "assoc rsp literal bytes");
	check(hap_build_assoc_rsp(frame, 10, ar.sa, ar.bssid, 0, 1, 0,
				  0, NULL, 0) == -ENOSPC,
	      "assoc rsp refuses short buffer");
	check(hap_parse_assoc_req(req, 20, &ar) != 0, "short assoc req refused");
}

static void kat_rates_and_ies(void)
{
	unsigned char rates[32];
	unsigned char src[256], dst[256];
	unsigned char apies[256];
	u16 len = 0, apies_len = 0;
	u32 kept = 0;
	int seen = 0;
	unsigned int pos = 0;
	int rc;

	rc = hap_build_rates_ies(rates, sizeof(rates), &len);
	check_eq_u32((unsigned int)rc, 0u, "rates ies built");
	check_eq_u32(len, HAP_RATES_TOTAL_LEN, "rates ies = 16 bytes");
	{
		static const unsigned char want[16] = {
			0x01, 0x08, 0x82, 0x84, 0x8b, 0x96, 0x0c, 0x12,
			0x18, 0x24, 0x32, 0x04, 0x30, 0x48, 0x60, 0x6c
		};
		/* NB: ext rates IE id is 50 (0x32) */
		check_bytes(rates, want, sizeof(want), "rates ies literal bytes");
	}

	/* synthetic beacon tail: rates, DS (excluded), HT cap, HT op,
	 * RSN (excluded), ext cap, vendor, VHT cap, VHT op, HE cap (ext 35),
	 * HE op (ext 36), unknown ext id 99 (excluded), SSID (excluded). */
	pos = 0;
	src[pos++] = 0x01; src[pos++] = 0x08;		/* rates */
	memcpy(src + pos, rates + 2, 8); pos += 8;
	src[pos++] = 0x03; src[pos++] = 0x01; src[pos++] = 0x06;	/* DS */
	src[pos++] = 0x2d; src[pos++] = 0x02; src[pos++] = 0xaa;	/* HT cap */
	src[pos++] = 0xbb;
	src[pos++] = 0x3d; src[pos++] = 0x01; src[pos++] = 0x01;	/* HT op */
	src[pos++] = 0x30; src[pos++] = 0x02; src[pos++] = 0x01;	/* RSN */
	src[pos++] = 0x00;
	src[pos++] = 0x7f; src[pos++] = 0x01; src[pos++] = 0x04;	/* ext cap */
	src[pos++] = 0xdd; src[pos++] = 0x02; src[pos++] = 0x00;	/* vendor */
	src[pos++] = 0xf2;
	src[pos++] = 0xbf; src[pos++] = 0x02; src[pos++] = 0x01;	/* VHT cap */
	src[pos++] = 0x02;
	src[pos++] = 0xc0; src[pos++] = 0x01; src[pos++] = 0x03;	/* VHT op */
	src[pos++] = 0xff; src[pos++] = 0x04; src[pos++] = 0x23;	/* HE cap */
	src[pos++] = 0x01; src[pos++] = 0x02; src[pos++] = 0x03;
	src[pos++] = 0xff; src[pos++] = 0x03; src[pos++] = 0x24;	/* HE op */
	src[pos++] = 0x00; src[pos++] = 0x00;
	src[pos++] = 0xff; src[pos++] = 0x02; src[pos++] = 0x63;	/* ext 99 */
	src[pos++] = 0x00;
	src[pos++] = 0x00; src[pos++] = 0x02; src[pos++] = 0x61;	/* SSID */
	src[pos++] = 0x62;

	rc = hap_pick_assoc_ies(src, pos, dst, sizeof(dst), &len, &kept, &seen);
	check_eq_u32((unsigned int)rc, 0u, "ies picked");
	check_eq_u32(seen, 1u, "rates seen");
	/* rates, HT cap, HT op, ext cap, vendor, VHT cap, VHT op, HE cap,
	 * HE op = 9 kept (DS / RSN / ext-99 / SSID excluded) */
	check_eq_u32(kept, 9u, "9 IEs kept");
	check_eq_u32(dst[0], 0x01, "rates kept first");
	check_eq_u32(dst[10], 0x2d, "HT cap next");
	/* DS (0x03), RSN (0x30), ext 99 and SSID never appear */
	{
		unsigned int i;

		for (i = 0; i + 1 < len; i++) {
			if (dst[i] == 0x03 && dst[i + 1] == 0x01)
				break;
		}
		check(i + 1 >= len, "DS IE not echoed");
	}

	/* truncated element: the walk stops safely */
	{
		unsigned char trunc[4] = { 0x01, 0x08, 0x82, 0x84 };

		rc = hap_pick_assoc_ies(trunc, sizeof(trunc), dst, sizeof(dst),
					&len, &kept, &seen);
		check_eq_u32((unsigned int)rc, 0u, "truncated chain accepted");
		check_eq_u32(len, 0u, "truncated chain copied nothing");
		check_eq_u32(seen, 0u, "truncated chain no rates");
	}

	/* a beacon without rates gets the canonical pair prepended */
	{
		unsigned char only_ht[3] = { 0x2d, 0x01, 0xaa };

		rc = hap_build_ap_ies(apies, sizeof(apies), only_ht,
				      sizeof(only_ht), &apies_len);
		check_eq_u32((unsigned int)rc, 0u, "ap ies built");
		check_eq_u32(apies_len, HAP_RATES_TOTAL_LEN + 3u,
			     "ap ies: rates prepended, HT kept");
		check_eq_u32(apies[0], 0x01, "prepended rates first");
		check_eq_u32(apies[HAP_RATES_TOTAL_LEN], 0x2d,
			     "HT element follows the rates pair");
	}
	/* an empty beacon still yields the rates pair */
	{
		rc = hap_build_ap_ies(apies, sizeof(apies), NULL, 0, &apies_len);
		check_eq_u32((unsigned int)rc, 0u, "empty beacon ies built");
		check_eq_u32(apies_len, HAP_RATES_TOTAL_LEN,
			     "empty beacon -> rates pair only");
	}
}

static void kat_state_helpers(void)
{
	check_eq_u32(hap_auth_node_live(1000, 0, 60000), 1u, "auth node fresh");
	check_eq_u32(hap_auth_node_live(60000, 0, 60000), 0u, "auth node expired at 60 s");
	check_eq_u32(hap_auth_node_live(5, 0xfffffffeu, 60000), 1u,
		     "auth node wrap-safe");
	check_eq_u32(hap_frame_ok((const unsigned char *)"\xb0\x00", 2, 0), -EINVAL,
		     "frame shorter than 24 refused");
	check(!strcmp(hap_subtype_name(HAP_ST_AUTH), "auth"), "subtype name auth");
	check(!strcmp(hap_subtype_name(0x0f), "mgmt-other"), "subtype name other");
}

/* The reused station-record builders must still emit the exact vendor
 * geometry the MLME relies on (g0 id7 180 B, 0x07D2 32 B). */
static void kat_station_record(void)
{
	static const unsigned char mac[6] = { 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff };
	struct hsop_user_add_params ua;
	struct hsop_asoc_syn_params as;
	unsigned char wire[HSOP_USER_ADD_WIRE_LEN > HSOP_ASOC_SYN_WIRE_LEN ?
			   HSOP_USER_ADD_WIRE_LEN : HSOP_ASOC_SYN_WIRE_LEN];
	size_t len = 0;
	int rc;

	memset(&ua, 0, sizeof(ua));
	ua.band = 0;
	ua.vap_id = 0;
	ua.aid = 3;
	memcpy(ua.mac, mac, 6);
	ua.type = HSOP_USER_TYPE_AP;
	ua.rssi = 50;
	rc = hsop_build_user_add(wire, sizeof(wire), &len, &ua);
	check_eq_u32((unsigned int)rc, 0u, "user_add built");
	check_eq_u32((unsigned int)len, HSOP_USER_ADD_WIRE_LEN, "user_add 180 B");
	check_eq_u32(wire[0] & 0x0f, 0u, "user_add group 0");
	check_eq_u32(wire[6] | (wire[7] << 8), HSOP_ID_USER_ADD, "user_add g0 id7");
	check_eq_u32(wire[12], 3u, "user_add body uid low");
	check_eq_u32(wire[13], 0u, "user_add body uid high");
	check_bytes(wire + 14, mac, 6, "user_add body MAC");
	check_eq_u32(wire[12 + HSOP_UA_OFF_TYPE], HSOP_USER_TYPE_AP,
		     "user_add body type 2");
	check_eq_u32(wire[12 + HSOP_UA_OFF_RSSI], 50u, "user_add body rssi");

	memset(&as, 0, sizeof(as));
	as.band = 0;
	as.aid = 3;
	as.state = HSOP_ASOC_STATE_FT;	/* 3 = associated */
	rc = hsop_build_asoc_syn(wire, sizeof(wire), &len, &as);
	check_eq_u32((unsigned int)rc, 0u, "asoc_syn built");
	check_eq_u32((unsigned int)len, HSOP_ASOC_SYN_WIRE_LEN, "asoc_syn 32 B");
	check_eq_u32(wire[6] | (wire[7] << 8), HSOP_ID_CFG_EVENT,
		     "asoc_syn g0 id1");
	check_eq_u32(wire[20] | (wire[21] << 8), HSOP_CFG_CMD_ASOC_SYN,
		     "asoc_syn key 0x07d2");
	check_eq_u32(wire[24], 3u, "asoc_syn uid 3");
	check_eq_u32(wire[26], 3u, "asoc_syn state 3");
}

/* The mgmt TX carrier must carry the 30-byte auth response inline and set the
 * control-block fields the vendor helper writes. */
static void kat_tx_carrier(void)
{
	static const unsigned char frame[30] = {
		0xb0, 0x00, 0x00, 0x00,
		0x02, 0x00, 0x68, 0x69, 0x35, 0x02,
		0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
		0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
		0x00, 0x00, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00,
	};
	struct himg_tx_params p;
	unsigned char wire[HIMG_MGMT_TX_MAX_TOTAL];
	size_t len = 0;
	int rc;

	memset(&p, 0, sizeof(p));
	p.frame = frame;
	p.frame_len = sizeof(frame);
	p.band = 0;
	p.vap_id = 0;
	p.dst = 0;
	p.cookie = 5;
	p.user_id = 0;
	rc = himg_build_hcc_mgmt_tx(wire, sizeof(wire), &len, &p);
	check_eq_u32((unsigned int)rc, 0u, "mgmt tx carrier built");
	check_eq_u32((unsigned int)len, HIMG_HCC_HDR_LEN + HIMG_MGMT_TX_CTL_LEN +
		     sizeof(frame), "carrier total = 12 + 48 + 30");
	check_eq_u32(wire[0] & 0x0f, 0u, "carrier group 0");
	check_eq_u32(wire[6] | (wire[7] << 8), HIMG_HCC_ID_MGMT, "carrier g0 id6");
	check_eq_u32(wire[4] | (wire[5] << 8), (unsigned int)len,
		     "carrier total field");
	check_eq_u32(wire[10] | (wire[11] << 8), HIMG_HCC_TAG, "carrier tag");
	check_eq_u32(wire[12] | (wire[13] << 8), 6u, "ctl mpdu_len = 30 - 24");
	check_eq_u32(wire[14], 24u, "ctl frame_header_length 24");
	check_eq_u32(wire[18], 3u, "ctl flags 3");
	check_eq_u32(wire[20], 0x50, "ctl cookie 5 << 4");
	check_eq_u32(wire[21] | (wire[22] << 8), HIMG_CTL_INVALID_USER,
		     "ctl user 0x0fff (no user context)");
	check_bytes(wire + HIMG_MGMT_TX_FRAME_OFF, frame, sizeof(frame),
		    "carrier frame inline at offset 60");
}

int main(void)
{
	kat_gate();
	kat_fsm();
	kat_auth();
	kat_assoc();
	kat_rates_and_ies();
	kat_state_helpers();
	kat_station_record();
	kat_tx_carrier();
	printf("apmlme host KAT: %d passed, %d failed, %d total\n",
	       pass_n, fail_n, pass_n + fail_n);
	return fail_n ? 1 : 0;
}
