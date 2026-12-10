/* A68 (2026-12-07) host KAT - software CCMP TX construction + known-answer.
 * Builders match net/mac80211/wpa.c; the full-frame vector is independently
 * computed with AES-CCM (python cryptography) and re-derived here with
 * OpenSSL EVP AES-128-CCM, then compared byte-for-byte. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <openssl/evp.h>
#include "hi5622_ccmp_logic.h"
#include "hi5622_mgmt_logic.h"
#include "hi5622_ap_mlme_logic.h"
#include "hi5622_key_frames.h"
#include "dp_txrx.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static void hex(const u8 *p, size_t n, char *o)
{
	static const char d[] = "0123456789abcdef";
	size_t i;

	for (i = 0; i < n; i++) { o[2*i] = d[p[i]>>4]; o[2*i+1] = d[p[i]&0xf]; }
	o[2*n] = 0;
}
static char *slurp(const char *p)
{
	FILE *f = fopen(p, "rb"); char *b; long n;
	if (!f) return NULL;
	fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
	b = malloc((size_t)n + 1);
	if (!b || fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); fclose(f); return NULL; }
	b[n] = 0; fclose(f); return b;
}
static int count_occ(const char *s, const char *sub)
{
	int n = 0;
	const char *p = s;

	while (p && (p = strstr(p, sub)) != NULL) {
		n++;
		p++;
	}
	return n;
}

/* A106c-fix (audit B1): host mirror of the kernel hdtx_idx_count() wrapper in
 * hi5622_data_tx.c (the kernel copy is pinned by the source guard below).  It
 * runs against the REAL dp_txrx_idx_count() (dp_txrx.c is linked into this
 * KAT) whose error returns are positive (DP_TXRX_EARG=2, DP_TXRX_EFORMAT=4)
 * and therefore numerically collide with valid distances 2 and 4. */
static int hdtx_idx_count_ref(u32 w, u32 r)
{
	u32 wp = w & 0x7fffu;
	u32 rp = r & 0x7fffu;
	int pending;

	if (wp >= DP_TXRX_TX_RING_DEPTH || rp >= DP_TXRX_TX_RING_DEPTH)
		return -ERANGE;
	if ((w & 0x8000u) == (r & 0x8000u)) {
		if (wp < rp)
			return -ERANGE;
	} else if (rp < wp) {
		return -ERANGE;
	}
	pending = dp_txrx_idx_count(w, r, DP_TXRX_TX_RING_DEPTH);
	if (pending < 0 || (u32)pending > DP_TXRX_TX_RING_DEPTH)
		return -ERANGE;
	return pending;
}

static int hdtx_reclaim_gate_ref(int pending, u32 live)
{
	return pending >= 0 && (u32)pending <= live;
}
int main(void)
{
	const u8 tk[16] = {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15};
	const u8 hdr[24] = {0x08,0x42,0,0, 0x00,0x11,0x22,0x33,0x44,0x55,
			    0xaa,0xbb,0xcc,0xdd,0xee,0xff,
			    0x11,0x22,0x33,0x44,0x55,0x66, 0,0};
	const u8 pt[28] = {0xaa,0xaa,0x03,0,0,0,0x08,0,
			   0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19};
	u8 aad[HCCMP_AAD_LEN], nonce[16], cch[8], got[64];
	char hx[200], *dt = slurp("hi5622_data_tx.c"), *ky = slurp("hi5622_keys.c"), *hd = slurp("h2d_send.c"), *so = slurp("hi5622_sta_ops.c"),
	     *fh = slurp("h2d_frames.h"), *fc = slurp("h2d_frames.c"),
	     *am = slurp("hi5622_ap_mlme.c"), *op8 = slurp("hi5622_cfg80211_ops.c"),
	     *dh = slurp("hi5622_driver.h"), *ka = slurp("hi5622_keepalive.c"),
	     *hck = slurp("hcc_core_kernel.c"), *dth = slurp("hi5622_data_tx.h"),
	     *dfc = slurp("h2d_frames.c"), *dfh = slurp("h2d_frames.h"),
	     *fpc = slurp("hi5622_frame_post.c"),
	     *fph = slurp("hi5622_frame_post.h"),
	     *sl = slurp("h2d_send_logic.c"), *fp = slurp("hi5622_frame_post.c"), *dt2 = slurp("hi5622_data_tx.c");
	/* A118 (WPA3-SAE + PMF) source pins: the mgmt TX bridge + portable
	 * builder, the kernel frames-API struct and the provider bridge, and the
	 * sta-ops MFP mirror. */
	char *sc = slurp("hi5622_scan.c"),
	     *mg = slurp("hi5622_mgmt.c"), *mgl = slurp("hi5622_mgmt_logic.c"),
	     *mglh = slurp("hi5622_mgmt_logic.h"), *fapi = slurp("hi5622_frames_api.h"),
	     *vsp = slurp("hi5622_vapscan_provider.c"), *soc = slurp("hi5622_sta_ops.c"),
	     *cfc = slurp("hi5622_cfg80211.c"), *aml = slurp("hi5622_ap_mlme_logic.c"),
	     *amlh = slurp("hi5622_ap_mlme_logic.h"), *amh = slurp("hi5622_ap_mlme.h"),
	     *rp = slurp("hi5622_rx_parse.c");
	int n, ok;
	EVP_CIPHER_CTX *ctx;

	check("files readable", dt && ky);
	if (!dt || !ky) { free(dt); free(ky); free(hd); free(so);
	free(fh); free(fc); free(am); free(sl); free(fp); free(dt2); return 1; }
	hccmp_header(cch, 1u, 0u);
	hex(cch, 8, hx);
	check("CCMP header pn=1 keyid0", strcmp(hx, "0100002000000000") == 0);
	hccmp_aad(aad, hdr);
	hex(aad, HCCMP_AAD_LEN, hx);
	check("AAD 32-B layout (be16 hdrlen-2, masked FC, A1A2A3, SC, qos=0)",
	      strcmp(hx, "00160842001122334455aabbccddeeff11223344556600000000000000000000") == 0);
	check("AAD buffer 32-B layout (assoc = aad+2, len 22)",
	      aad[0] == 0x00 && aad[1] == 0x16 && aad[2] == 0x08 &&
	      aad[3] == 0x42 && aad[22] == 0 && aad[23] == 0 &&
	      aad[24] == 0 && aad[25] == 0 && aad[31] == 0 &&
	      ((aad[0] << 8) | aad[1]) == 22);
	hccmp_nonce(nonce, hdr, 1u);
	hex(nonce, 16, hx);
	check("B0 nonce = 01 | flags | A2 | PN", strcmp(hx, "0100aabbccddeeff0000000000010000") == 0);
	/* independent OpenSSL AES-128-CCM over our construction */
	ctx = EVP_CIPHER_CTX_new();
	ok = ctx && EVP_EncryptInit_ex(ctx, EVP_aes_128_ccm(), NULL, NULL, NULL) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_SET_IVLEN, 13, NULL) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_SET_TAG, 8, NULL) == 1 &&
	     EVP_EncryptInit_ex(ctx, NULL, NULL, tk, nonce + 1) == 1 &&
	     EVP_EncryptUpdate(ctx, NULL, &n, NULL, 28) == 1 &&
	     EVP_EncryptUpdate(ctx, NULL, &n, aad + 2, 22) == 1 &&
	     EVP_EncryptUpdate(ctx, got, &n, pt, 28) == 1 && n == 28 &&
	     EVP_EncryptFinal_ex(ctx, got + n, &n) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_GET_TAG, 8, got + 28) == 1;
	if (ctx) EVP_CIPHER_CTX_free(ctx);
	hex(got, 36, hx);
	check("AES-CCM construction matches mac80211 fields", ok);
	check("known-answer ciphertext+MIC8 (assoc22, M=8)", ok &&
	      strcmp(hx, "1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26eddb2d00402c166d548") == 0);
	/* kernel path source guards */
	check("param default + gate", strstr(dt, "unsigned int hi5622_data_tx_ccmp;") != NULL &&
	      strstr(dt, "hi5622_data_tx_ccmp == 1u && d->eapol_mirror_protected") != NULL);
	check("ccm(aes) + authsize + assoclen",
	      strstr(dt, "crypto_alloc_aead(\"ccm(aes)\"") != NULL &&
	      strstr(dt, "crypto_aead_setauthsize(d->ccmp_tfm, HCCMP_MIC_LEN)") != NULL &&
	      strstr(dt, "aead_request_set_ad(req, assoclen)") != NULL &&
	      strstr(dt, "sg_set_buf(&sg[0], aadbuf + 2u, assoclen)") != NULL &&
	      strstr(slurp("hi5622_ccmp_logic.h"), "HCCMP_AAD_LEN\t32u") != NULL);
	check("fail-closed without key", strstr(dt, "hdtx_mirror.ccmp_fail++") != NULL &&
	      strstr(dt, "no plaintext protected frame") != NULL);
	check("key retention hooks", strstr(ky, "hi5622_ccmp_key_store") != NULL &&
	      strstr(ky, "hi5622_ccmp_key_del") != NULL &&
	      strstr(ky, "hi5622_ccmp_clear") != NULL &&
	      strstr(ky, "k->pn++") != NULL);
	check("no key bytes logged", strstr(ky, "tk, 16u") != NULL &&
	      strstr(ky, "ccmp_key_store") != NULL);
	check("CCMP-128 MIC 8", strstr(slurp("hi5622_ccmp_logic.h"), "HCCMP_MIC_LEN\t8u") != NULL &&
	      strstr(dt, "crypto_aead_setauthsize(d->ccmp_tfm, HCCMP_MIC_LEN)") != NULL &&
	      strstr(dt, "HCCMP_MIC_LEN + HCCMP_HDR_LEN") != NULL &&
	      strstr(slurp("h2d_send.c"), "mic=8") != NULL);
	check("A70/A78 mirror STA user selection", strstr(dt, "e->user = (hi5622_data_tx_user && d->peer_bound &&") != NULL &&
	      strstr(dt, "!is_multicast_ether_addr(mpdu + 4u)") != NULL &&
	      strstr(dt, "p.user_id = d->eapol_mirror_user;") != NULL);
	check("A70 witness user field", strstr(dt, "last_user") != NULL &&
	      strstr(slurp("h2d_send.c"), "user=%u") != NULL);
	check("A75 enqueue/post diag", strstr(dt, "struct hdtx_mirror_diag") != NULL &&
	      strstr(dt, "hi5622_data_tx_mirror_diag") != NULL &&
	      strstr(dt, "enq_uni_prot++") != NULL &&
	      strstr(dt, "last_enq_hdr") != NULL &&
	      strstr(dt, "build_rc = rc;") != NULL &&
	      strstr(dt, "frame_rc = rc;") != NULL &&
	      strstr(dt, "hdtx_mirror.post_ok++") != NULL &&
	      strstr(dt, "hdtx_mirror.build_fail++") != NULL &&
	      strstr(dt, "hdtx_mirror.frame_post_fail++") != NULL &&
	      strstr(hd, "enq_uni=%u") != NULL && strstr(hd, "fail_stage=%s") != NULL &&
	      strstr(hd, "last_enq_hdr=%*ph") != NULL);
	check("A84 netif_rx/dev witness", strstr(so, "nrc = netif_rx(skb)") != NULL &&
	      strstr(so, "c->rx_eth_nrc_ok++") != NULL &&
	      strstr(so, "c->rx_eth_nrc_drop++") != NULL &&
	      strstr(so, "c->rx_eth_devname") != NULL &&
	      strstr(so, "dev=%s if=%d type=%u flags=0x%x") != NULL &&
	      strstr(slurp("hi5622_cfg80211.h"), "rx_eth_nrc_ok") != NULL);
	check("A82 rx-eth witness ring", strstr(so, "c->rx_eth_ring[") != NULL &&
	      strstr(so, "c->rx_eth_ring_n++") != NULL &&
	      strstr(so, "c->rx_eth_et[bucket]++") != NULL &&
	      strstr(so, "sta-ops rx-eth-wit: n=%u") != NULL &&
	      strstr(slurp("hi5622_cfg80211.h"), "rx_eth_ring[8]") != NULL &&
	      strstr(so, "netif_rx(skb)") != NULL);
	check("A99 0x320 user-mac cfg", strstr(fh, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(fc, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(am, "ap_mlme_user_mac") != NULL &&
	      strstr(am, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(am, "band_ctx_320") != NULL);
	check("A101 notify stock-exact + budget subtract", strstr(sl, "A101/stock-exact") != NULL &&
	      strstr(sl, "0u, 0u, 1u, 0u,") != NULL &&
	      strstr(sl, "0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00") != NULL &&
	      strstr(sl, "live->frames_sent - live->tx_sched_switch_sent -") != NULL &&
	      strstr(sl, "live->tx_sched_notify_sent >= live->budget") != NULL);
	check("A102 one notify per pass + cap 32 + fw deciders", strstr(dt2, "A102: exactly ONE stock g0/id22 per work pass") != NULL &&
	      strstr(dt2, "A102 read-only deciders") != NULL &&
	      strstr(dt2, "data-tx fw-decide:") != NULL &&
	      strstr(slurp("h2d_send_logic.h"), "H2D_TX_SCHED_MAX_NOTIFY\t32u") != NULL &&
	      strstr(dt2, "d->notify_pending > 0u &&") != NULL);
	check("A106a frame-post TOCTOU", strstr(fp, "commit recheck failed") != NULL &&
	      strstr(fp, "COALESCED commit") != NULL &&
	      strstr(fp, "pub_before + 1u") != NULL &&
	      strstr(fp, "!core->mbox_pending") != NULL &&
	      strstr(fp, "coalesced=%d") != NULL &&
	      strstr(fp, "core->h2d_lane_closed") != NULL);
	check("A106c DP quarantine reclaim",
		      strstr(dt, "HDTX_QUARANTINE_MAX\tHDTX_POOL_DEPTH") != NULL &&
		      strstr(dt, "u8\t\tqcount;") != NULL &&
		      strstr(dt, "u32\treclaimed;") != NULL &&
		      strstr(dt, "u32\tdropped_quarantined;") != NULL &&
		      strstr(dt, "u32\tkick_starved;") != NULL &&
		      strstr(dt, "dp_txrx_idx_count(w, r, DP_TXRX_TX_RING_DEPTH)") != NULL &&
		      strstr(dt, "(u32)pending > bk->count") != NULL &&
		      strstr(dt, "s->quarantined = false;") != NULL &&
		      count_occ(dt, "s->quarantined = false;") == 1 &&
		      count_occ(dt, "static unsigned int hdtx_reclaim_bucket(") == 1 &&
		      count_occ(dt, "hdtx_reclaim_bucket(d, b, w, r);") == 1 &&
		      strstr(dt, "d->quarantined -= n;") != NULL &&
		      strstr(dt, "d->reclaimed += n;") != NULL &&
		      strstr(dt, "rearm = (!d->stalled && (d->in_flight > 0u || d->quarantined > 0u));") != NULL &&
		      strstr(dt, "bk->count == 0u && bk->qcount == 0u") != NULL &&
		      strstr(dt, "hdtx_reclaim_bucket(d, b, w, r);") != NULL &&
		      strstr(dt, "reclaimed=%u qcount=%u dropped_quarantined=%u u1t0_w=%u u1t0_r=%u") != NULL &&
		      strstr(dt, "d->in_flight + d->quarantined") != NULL &&
		      strstr(dt, "core.h2d_lane_closed") != NULL &&
		      strstr(dt, "return -ENETDOWN;") != NULL &&
		      strstr(dt, "d->kick_starved += d->notify_pending;") != NULL &&
		      strstr(dt, "starved=%u") != NULL &&
		      strstr(dt, "dropped_quarantined += extra") != NULL &&
		      count_occ(dt, "d->failed = true;") == 0);
	check("A106c-fix B1 idx_count wrapper + reclaim fail closed",
		      strstr(dt, "A106c-fix (audit B1)") != NULL &&
		      strstr(dt, "static int hdtx_idx_count(u32 w, u32 r)") != NULL &&
		      strstr(dt, "wp >= DP_TXRX_TX_RING_DEPTH || rp >= DP_TXRX_TX_RING_DEPTH") != NULL &&
		      strstr(dt, "pending = dp_txrx_idx_count(w, r, DP_TXRX_TX_RING_DEPTH);") != NULL &&
		      strstr(dt, "pending < 0 || (u32)pending > DP_TXRX_TX_RING_DEPTH") != NULL &&
		      strstr(dt, "pending = hdtx_idx_count(w, r);") != NULL &&
		      count_occ(dt, "static int hdtx_idx_count(u32 w, u32 r)") == 1 &&
		      count_occ(dt, "dp_txrx_idx_count(w, r, DP_TXRX_TX_RING_DEPTH)") == 1 &&
		      count_occ(dt, "pending = hdtx_idx_count(w, r);") == 1 &&
		      count_occ(dt, "return -ERANGE;") == 4 &&
		      count_occ(dt, "s->quarantined = false;") == 1);
	{
		/* the B1 trap, computed: the pre-fix predicate (pending < 0 ||
		 * (u32)pending > live) accepted the positive EFORMAT return as a
		 * distance when live >= 4; the wrapper refuses that same input. */
		int old_gate4 = !(DP_TXRX_EFORMAT < 0 || (u32)DP_TXRX_EFORMAT > 4u);

		check("A106c-fix B1 error domain: positive codes collide with distances",
			      DP_TXRX_EARG == 2 && DP_TXRX_EFORMAT == 4 &&
			      dp_txrx_idx_count(0u, 0u, 0u) == DP_TXRX_EARG &&
			      dp_txrx_idx_count(0x0040u, 0x0000u, DP_TXRX_TX_RING_DEPTH) == DP_TXRX_EFORMAT &&
			      dp_txrx_idx_count(0x0002u, 0x0000u, DP_TXRX_TX_RING_DEPTH) == DP_TXRX_EARG &&
			      dp_txrx_idx_count(0x0004u, 0x0000u, DP_TXRX_TX_RING_DEPTH) == DP_TXRX_EFORMAT);
		check("A106c-fix B1 error vectors: never reclaim on a count error",
			      old_gate4 == 1 &&
			      hdtx_idx_count_ref(0x0040u, 0x0000u) < 0 &&
			      hdtx_idx_count_ref(0x0001u, 0x0003u) < 0 &&
			      hdtx_idx_count_ref(0x8003u, 0x0000u) < 0 &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x0040u, 0x0000u), 4u) == 0 &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x0001u, 0x0003u), 4u) == 0 &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x8003u, 0x0000u), 16u) == 0);
		check("A106c-fix B1 valid distances still reclaim (incl. 2 and 4)",
			      hdtx_idx_count_ref(0x0000u, 0x0000u) == 0 &&
			      hdtx_idx_count_ref(0x0002u, 0x0000u) == 2 &&
			      hdtx_idx_count_ref(0x0004u, 0x0000u) == 4 &&
			      hdtx_idx_count_ref(0x8000u, 0x0000u) == 64 &&
			      hdtx_idx_count_ref(0x8002u, 0x8000u) == 2 &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x0002u, 0x0000u), 2u) &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x0004u, 0x0000u), 4u) &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x0002u, 0x0000u), 1u) == 0 &&
			      hdtx_reclaim_gate_ref(hdtx_idx_count_ref(0x8000u, 0x0000u), 16u) == 0);
	}
	check("A106c-ii cap relax (pool-depth bound, lane never failed)",
		      strstr(dt, "HDTX_QUARANTINE_MAX\tHDTX_POOL_DEPTH") != NULL &&
		      strstr(dt, "A106c-ii cap relax") != NULL &&
		      strstr(dt, "dropped_quarantined += extra") != NULL &&
		      strstr(dt, "keeping every buffer tracked") != NULL &&
		      count_occ(dt, "d->failed = true;") == 0);
	check("A106c-ii AUTHORIZED hook witness + second trigger",
		      strstr(am, "u32 hi5622_ap_mlme_hook_change_calls") != NULL &&
		      strstr(am, "u32 hi5622_ap_mlme_hook_change_auth") != NULL &&
		      strstr(am, "u32 hi5622_ap_mlme_hook_change_on") != NULL &&
		      strstr(am, "u32 hi5622_ap_mlme_hook_change_found") != NULL &&
		      strstr(am, "u32 hi5622_ap_mlme_hook_republish_calls") != NULL &&
		      strstr(am, "u32 hi5622_ap_mlme_staflip_republish_calls") != NULL &&
		      strstr(am, "hook{change=%u auth=%u on=%u found=%u repost=%u staflip=%u}") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_hook_change_calls++") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_hook_change_auth++") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_hook_change_on++") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_hook_change_found++") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_hook_republish_calls++") != NULL &&
		      strstr(op8, "hi5622_ap_mlme_authorized_republish(c, mac, st->aid)") != NULL &&
		      strstr(so, "hi5622_ap_mlme_staflip_republish_calls++") != NULL &&
		      strstr(so, "!was_authorized && s->authorized && s->aid") != NULL &&
		      strstr(so, "hi5622_ap_mlme_authorized_republish(c, mac, repost_aid)") != NULL);
	check("A107 H2D priority window (enter/leave symmetry + skips)",
		      strstr(dh, "atomic_t\t\th2d_priority;") != NULL &&
		      strstr(dh, "u32\t\t\tprio_skipped_mirror;") != NULL &&
		      strstr(dh, "void hi5622_h2d_priority_enter(struct hi5622_pci *ctx, const char *reason);") != NULL &&
		      strstr(dh, "bool hi5622_h2d_priority_active(struct hi5622_pci *ctx);") != NULL &&
		      count_occ(am, "void hi5622_h2d_priority_enter(") == 1 &&
		      count_occ(am, "void hi5622_h2d_priority_leave(") == 1 &&
		      count_occ(am, "hi5622_h2d_priority_enter(hap.ctx, \"ap-mlme-auth-repost\");") == 1 &&
		      count_occ(am, "hi5622_h2d_priority_leave(hap.ctx);") == 2 &&
		      strstr(am, "hap_auth_repost_subframes(mac, aid, &mask)") != NULL &&
		      strstr(am, "schedule_delayed_work(&hap.auth_repost_work, 0);") != NULL &&
		      strstr(am, "HAP_PRIO_MAX_MS\t\t500u") != NULL &&
		      strstr(am, "prio_skipped_probe++") != NULL &&
		      strstr(am, "prio=0x%x entries=%u long=%u skip{mirror=%u ka=%u probe=%u}") != NULL &&
		      strstr(dt, "hi5622_h2d_priority_active(ctx)") != NULL &&
		      strstr(dt, "prio_skipped_mirror++") != NULL &&
		      strstr(ka, "prio_skipped_keepalive++") != NULL);
	check("A108 resume-only repost + fault-PC decider",
		      strstr(am, "u8\tfw_keying_mask;") != NULL &&
		      count_occ(am, "fw_keying_mask |= 0x") == 3 &&
		      strstr(am, "s->fw_keying_mask = 0u;") != NULL &&
		      strstr(am, "stored = st->fw_keying_mask & 0x7u;") != NULL &&
		      strstr(am, "if (stored == 0x7u) {") != NULL &&
		      strstr(am, "station keying already posted at assoc (mask=0x7); no duplicate user_add") != NULL &&
		      strstr(am, "hap.auth_repost_mask = stored;") != NULL &&
		      strstr(hck, "static void hcc_kernel_vector_warn(struct hcc_kernel *k, hcc_u32 mask)") != NULL &&
		      strstr(hck, "FATAL VECTOR mask=0x%08x PC=0x%08x SPSR=0x%08x") != NULL &&
		      strstr(hck, "k->core.vector_frame[15]") != NULL &&
		      strstr(hck, "if (ev == HCC_EVENT_VECTOR_CAPTURE)") != NULL);
	check("A109 record-witness addressing + peer-gate witness",
		      strstr(dt, "helper = hi5622_fw_ram_read(d->c->ctx, mctx + 0x4ACu);") != NULL &&
		      strstr(dt, "off = 4u * (idx + 0x54u);") != NULL &&
		      strstr(dt, "rec190 = hi5622_fw_ram_read(") != NULL &&
		      strstr(dt, "mctx=0x%08x bandobj=0x%08x perlink_a=0x%08x") != NULL &&
		      strstr(dt, "peer_drop_da_last") != NULL &&
		      strstr(dt, "peer_gate_find_ok++") != NULL &&
		      strstr(dt, "peer_gate_find_fail++") != NULL &&
		      strstr(dt, "peer_gate_unauth++") != NULL &&
		      strstr(dt, "peer_gate{find_ok=%u find_fail=%u unauth=%u aid=%u bound=%u user=%u lastda=%pM}") != NULL &&
		      strstr(dt, "peer gate drop DA %pM") != NULL);
	check("A110 corrected mctx witness + DP-push deciders D1/D2/D3",
		      strstr(dt, "slot0 = hi5622_fw_ram_read(d->c->ctx, 0x00171458u);") != NULL &&
		      strstr(dt, "base = hi5622_fw_ram_read(d->c->ctx, 0x00172504u) & 0xffffu;") != NULL &&
		      strstr(dt, "mctx = slot0 + base;") != NULL &&
		      strstr(dt, "perlink_b = hi5622_fw_ram_read(d->c->ctx,") != NULL &&
		      strstr(dt, "slot0=0x%08x base=0x%08x mctx=0x%08x bandobj=0x%08x perlink_a=0x%08x perlink_b=0x%08x") != NULL &&
		      strstr(dt, "rec190(slot0x40)=") != NULL &&
		      strstr(dt, "data-tx fw-push: D1 d6d=%u sched=0x%08x dSched=%u") != NULL &&
		      strstr(dt, "0x001675ACu") != NULL &&
		      strstr(dt, "bandobj + 0xD6Cu") != NULL &&
		      strstr(dt, "band14=%u perlink_pub=0x%08x") != NULL &&
		      strstr(dt, "0x01060850u + 96u") != NULL &&
		      strstr(dt, "d2_delta = (u16)(prod - (u16)d->d2_prod_prev);") != NULL &&
		      strstr(dt, "d3_delta = m2 - d->d3_rptr_prev;") != NULL &&
		      count_occ(dt, "0x00119758u") == 0);
	check("A111 ctrl-pointer consumer witness + class-node/ring deciders",
		      strstr(dt, "db_ptr = hi5622_reg_read_ca(d->c->ctx, db_ca);") != NULL &&
		      strstr(dt, "st_ptr = hi5622_reg_read_ca(d->c->ctx, st_ca);") != NULL &&
		      strstr(dt, "drained = ((st_ptr & 0xffffu) == prod) ? 1u : 0u;") != NULL &&
		      strstr(dt, "data-tx fw-node: dfd=%u node=0x%08x") != NULL &&
		      strstr(dt, "0x004164CCu") != NULL &&
		      strstr(dt, "0x004164D0u") != NULL &&
		      strstr(dt, "0x004164D4u") != NULL &&
		      strstr(dt, "0x004164D8u") != NULL &&
		      strstr(dt, "head >= 0x01000000u && head < 0x01200000u") != NULL &&
		      strstr(dt, "n33 = (w30 >> 24) & 0xffu;") != NULL &&
		      strstr(dt, "ne8 = hi5622_reg_read_ca(d->c->ctx, head + 0xE8u);") != NULL &&
		      strstr(dt, "db=0x%08x st=0x%08x drained=%u litdb=0x%08x litst=0x%08x") != NULL);
	check("A112 witness-gated DP probe + firmware 2-node in-flight cap",
		      strstr(dth, "hi5622_data_tx_dp_probe_kick(struct hi5622_pci *ctx, const u8 *mac,") != NULL &&
		      strstr(am, "hi5622_data_tx_dp_probe_kick(c->ctx, mac, aid);") != NULL &&
		      strstr(dt, "#define HDTX_DP_PROBE_CAP\t2u") != NULL &&
		      strstr(dt, "#define HDTX_DP_PROBE_DELAY_MS\t300u") != NULL &&
		      strstr(dt, "#define HDTX_DP_PROBE_POST_TRIES\t3u") != NULL &&
		      strstr(dt, "bool is_probe = diagnostic == 2;") != NULL &&
		      strstr(dt, "(diagnostic == 1 || is_probe) ? 0u :") != NULL &&
		      strstr(dt, "if (!is_probe && hi5622_data_tx_user &&") != NULL &&
		      strstr(dt, "d->in_flight >= HDTX_DP_PROBE_CAP") != NULL &&
		      strstr(dt, "d->dp_probe_cap_drop++") != NULL &&
		      strstr(dt, "d->dp_probe_drop++") != NULL &&
		      strstr(dt, "if (db >= HDTX_DP_PROBE_CAP)") != NULL &&
		      strstr(dt, "d->dp_probe_state = HDTX_DP_PROBE_PASSED;") != NULL &&
		      strstr(dt, "d->dp_probe_state = HDTX_DP_PROBE_FAILED;") != NULL &&
		      count_occ(dt, "hdtx_dp_probe_post(d)") == 1 &&
		      strstr(dt, "hdtx_dp_probe_snapshot(d, &rb, &db, &pb, &sb)") != NULL &&
		      strstr(dt, "hi5622_data_tx_notify_mode == 2u && !hi5622_mgmt_ctl_parity") != NULL &&
		      strstr(dt, "data-tx fw-probe: state=%u") != NULL &&
		      strstr(dt, "data-tx fw-push2:") != NULL &&
		      strstr(dt, "data-tx fw-node2:") != NULL &&
      strstr(dt, "bool posted = false, after_ok = false,") != NULL &&
      strstr(dt, "ra = rb;") != NULL &&
      strstr(dt, "da = db;") != NULL &&
      strstr(dt, "pa = pb;") != NULL &&
      strstr(dt, "sa = sb;") != NULL &&
      strstr(dt, "after_ok = true;") != NULL &&
      strstr(dt, "posted && after_ok && (u16)(ra - rb) >= 1u && da == 0u &&") != NULL &&
      strstr(dt, "if (is_probe)\n\t\tdec.protect = 0u;") != NULL);
	check("A113-1 AP-MLME ingress depth + split drop counters",
		      strstr(am, "#define HAP_QUEUE_DEPTH\t\t32u") != NULL &&
		      strstr(am, "u32\trxq_full, rx_auth_drop, rx_auth_ing;") != NULL &&
		      strstr(am, "bool is_auth = false;") != NULL &&
		      strstr(am, "if (typ == 0u && sub == (u8)HAP_ST_AUTH)") != NULL &&
		      strstr(am, "hap.rx_auth_ing++") != NULL &&
		      strstr(am, "hap.rxq_full++") != NULL &&
		      strstr(am, "if (is_auth)\n\t\t\thap.rx_auth_drop++;") != NULL &&
		      strstr(am, "hap.rx_dropped++;\t/* printed as rx_parse_drop */") != NULL &&
		      strstr(am, "rxq_full=%u rx_parse_drop=%u rx_auth_drop=%u rx_auth=%u rx_auth_ing=%u") != NULL);
	check("A114 second (EAPOL 4-way completion) one-shot probe kick",
		      strstr(dt, "static void hdtx_dp_probe_kick_locked(struct hi5622_data_tx *d, const u8 *mac,") != NULL &&
		      strstr(dt, "hdtx_dp_probe_kick_locked(d, mac, user);") != NULL &&
		      strstr(dt, "if (!d || !mac || !hi5622_data_tx_enable || !hi5622_data_tx_user)") != NULL &&
		      count_occ(dt, "if (d->eapol_4_4_like == 1u)") == 2 &&
		      count_occ(dt, "hdtx_dp_probe_kick_locked(d, slot->da,") == 2 &&
		      count_occ(dt, "|| !user ||") == 0 &&
		/* A114-fix (audit round388 B1): probe skips ONLY authorization; the
		 * peer must exist/bind and normal data keeps peer_required. */
      strstr(dt, "if (is_probe && (!peer_found || !d->peer_bound))") != NULL &&
      strstr(dt, "is_eapol || is_probe") != NULL &&
      strstr(dt, "hi5622_data_tx_peer, is_mcast,") != NULL);
	check("A115 default-off cfg 0x0516 wedge recovery (one-shot)",
		      strstr(dfh, "#define H2D_ALG_CFG_TEARDOWN\t0x0516u") != NULL &&
		      strstr(dfh, "#define H2D_ALG_TEARDOWN_BODY_LEN 32u") != NULL &&
		      strstr(dfh, "int h2d_build_cfg_0516(struct h2d_frame *f, u8 dst, u8 fa, u8 fb,") != NULL &&
		      strstr(dfc, "int h2d_build_cfg_0516(") != NULL &&
		      strstr(dfc, "body[2] = 0u;\t\t/* never the GET branch */") != NULL &&
		      strstr(dfc, "body[0x0au] = 1u;\t/* save/flush branch only (restore never used) */") != NULL &&
		      strstr(dfc, "if (f->payload[H2D_ALG_PREFIX_LEN + 0x0au] != 1u)") != NULL &&
		      strstr(dt, "int hi5622_wedge_recover;") != NULL &&
		      strstr(dt, "module_param_named(wedge_recover, hi5622_wedge_recover, int, 0644);") != NULL &&
		      strstr(dt, "hdtx_dp_recover_snapshot(d, &b146c") != NULL &&
		      strstr(dt, "d->wedge_recover_done = 1;") != NULL &&
		      strstr(dt, "d->dp_probe_reprobe = 1;") != NULL &&
		      strstr(dt, "HDTX_DP_PROBE_REPROBE_MS") != NULL &&
		      strstr(dt, "h2d_build_cfg_0516(pf, 0u, 0u, 0u, &herr)") != NULL &&
		      strstr(dt, "wedge_recover=%d recov_sent=%u recov_ok=%u recov_fail=%u") != NULL &&
		      strstr(dt, "restart{b146c=%u/%u pl1a00=0x%08x/0x%08x") != NULL &&
		      count_occ(dt, "0x0515") == 0 &&
		/* A115-fix (audit round389 B1): the dfd>=cap pre-wedge classification
		 * is independent of the later -EALREADY rc. */
      strstr(dt, "bool pre_wedge = false;") != NULL &&
      strstr(dt, "if (db >= HDTX_DP_PROBE_CAP)\n\t\tpre_wedge = true;") != NULL &&
      strstr(dt, "wedge = !pass && (pre_wedge ||") != NULL &&
		/* A115-fix (audit N1): a body_len outside the two decoded lengths is an
		 * EALG refusal before the envelope check (legacy A49 vector stays 55/55;
		 * the updated vector adds the 0x0516 accept/GET/restore/id checks). */
      strstr(dfc, "if (body_len != H2D_ALG_BODY_LEN &&") != NULL &&
      strstr(dfc, "body_len != H2D_ALG_TEARDOWN_BODY_LEN)") != NULL &&
		/* A115-fix2 (fire round389 attempt1 -EBUSY): wire-ready before the cfg
		 * 0x0516 post + bounded retry, and a refused-after-retries attempt is
		 * recorded as recov_fail while the clean A112 fail path stays. */
      strstr(dt, "#define HDTX_WEDGE_POST_TRIES\t3u") != NULL &&
      strstr(dt, "static bool hdtx_wire_ready(struct hi5622_pci *ctx)") != NULL &&
      strstr(dt, "if (ctx->hcc->hcc.core.h2d_lane_closed)") != NULL &&
      strstr(dt, "HI5622_CA_H2D_PENDING)) == 0u;") != NULL &&
      strstr(dt, "static int hdtx_wait_wire_ready(struct hi5622_pci *ctx)") != NULL &&
      strstr(dt, "wrc = hdtx_wait_wire_ready(d->c->ctx);") != NULL &&
      count_occ(dt, "!prc && attempt") == 0 &&
      strstr(dt, "for (attempt = 0u; attempt < HDTX_WEDGE_POST_TRIES;") != NULL &&
      strstr(dt, "if (wrc == -ENETDOWN)") != NULL &&
		/* A115-fix4 (audit round389 verify4 B1/B2): a wire-ready -EBUSY is a
		 * NO-POST retry (never a post attempt); the phase-aware post forbids any
		 * retry after the cfg 0x0516 frame was committed (D183: one frame). */
      strstr(dt, "if (wrc != 0)") != NULL &&
      strstr(dt, "built_ok = (prc == 0);") != NULL &&
      strstr(dt, "committed = false;") != NULL &&
      strstr(dt, "hi5622_frame_post_phase(d->c->ctx,") != NULL &&
      strstr(dt, "if (prc == 0 || committed)") != NULL &&
      strstr(dt, "d->recov_committed = 1;") != NULL &&
      strstr(dt, "recov_wait=%d recov_wait_notready=%u recov_committed=%u") != NULL &&
      strstr(fph, "int hi5622_frame_post_phase(struct hi5622_pci *ctx") != NULL &&
      strstr(fpc, "if (committed)\n\t\t*committed = true;") != NULL &&
      strstr(fpc, "return hi5622_frame_post_impl(ctx, wire, len, what, out0_after, NULL);") != NULL &&
      strstr(fpc, "if (!committed)\n\t\treturn -EINVAL;") != NULL &&
		/* A115-fix5 (round389 recovery fire: backoff 10 ms < frame_gap_ms 20):
		 * the retry backoff must exceed the fire-line gap pacing and the failed
		 * post records the last_post_ms delta for the next fire. */
      strstr(dt, "#define HDTX_WEDGE_RETRY_MS\t30u") != NULL &&
      strstr(dt, "#define HDTX_WEDGE_GAP_MS\t20u") != NULL &&
      strstr(dt, "hi5622_frame_post_last_gap_ms();") != NULL &&
      strstr(dt, "d->recov_gap_ms = gap_last;") != NULL &&
      strstr(dt, "recov_gap=%u/%u") != NULL &&
      strstr(fph, "u32 hi5622_frame_post_last_gap_ms(void);") != NULL &&
      strstr(fpc, "u32 hi5622_frame_post_last_gap_ms(void)") != NULL &&
      strstr(dt, "prc != -EBUSY && prc != -EAGAIN &&") != NULL &&
      strstr(dt, "d->recov_retries = wretries;") != NULL &&
      strstr(dt, "d->recov_ret = prc;") != NULL &&
      strstr(dt, "recov_retries=%u recov_ret=%d") != NULL);
	/* ---- A118 (WPA3-SAE + PMF) guards: the IGTK/default-mgmt wire
	 * mapping (item 1), the robust-mgmt Protected-bit construction (item
	 * 2) and the source-level hooks (SAE auth forwarding / PMF mirror /
	 * the protect request crossing the kernel frames-API provider
	 * boundary).  Host-only; no tree change is made here. */
	{
		static const u8 deauth_fc[26] = {
			0xc0, 0x00, 0x00, 0x00,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x02,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x00, 0x00, 0x07, 0x00
		};
		static const u8 action_fc[26] = {
			0xd0, 0x00, 0x00, 0x00,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x02,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x08, 0x00, 0x01, 0x00
		};
		static const u8 assoc_req[28] = {
			0x00, 0x00, 0x00, 0x00,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x02,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x00, 0x00, 0x01, 0x00, 0x00, 0x00
		};
		static const u8 data_fc[28] = {
			0x08, 0x01, 0x00, 0x00,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x02,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
			0x00, 0x00, 0xaa, 0xaa, 0x03, 0x00
		};
		u8 auth_fc[26], wire[HIMG_MGMT_TX_MAX_TOTAL];
		struct hkf_key_params kp;
		struct hkf_default_key_params dp;
		struct hkf_frame kf;
		struct himg_tx_params hp;
		size_t wl = 0;
		u32 u;

		memcpy(auth_fc, deauth_fc, sizeof(auth_fc));
		auth_fc[0] = 0xb0;	/* authentication: not a robust frame */

		/* (1) IGTK install: NL80211 NEW_KEY idx 4/5, cipher
		 * BIP-CMAC-128 (6) / BIP-CMAC-256 (13) -> firmware worker
		 * 0xA5825's mgmt class mask 0x3840, 0x0078 body 0x44. */
		memset(&kp, 0, sizeof(kp));
		kp.key_index = 4u;
		kp.pairwise = 0u;
		kp.cipher = 0x000fac06u;	/* WLAN_CIPHER_SUITE_AES_CMAC */
		kp.key_len = 16u;
		kp.seq_len = 6u;
		memset(kp.key, 0x11, sizeof(kp.key));
		memset(kp.seq, 0x22, sizeof(kp.seq));
		check("A118 IGTK idx4 BIP-CMAC-128(6) -> mgmt class 0x3840 + 0x0078 body",
		      hkf_cipher_classify(0x000fac06u) == HKF_CIPHER_MGMT &&
		      hkf_cipher_classify(0x000fac0du) == HKF_CIPHER_MGMT &&
		      hkf_cipher_classify(0x000fac0bu) == HKF_CIPHER_MGMT &&
		      hkf_cipher_classify(0x000fac04u) == HKF_CIPHER_DATA &&
		      hkf_key_params_validate(&kp) == 0 &&
		      hkf_build_add_key(&kf, 0u, 0u, &kp) == 0 &&
		      kf.cmd == 0x0078u && kf.len == 96u &&
		      kf.buf[24] == 4u && kf.buf[25] == 0u &&
		      kf.buf[24 + 8] == 0x11u &&
		      kf.buf[24 + 0x28] == 0x22u &&
		      (u = (u32)kf.buf[24 + 0x38] |
			   ((u32)kf.buf[24 + 0x39] << 8), u) == 16u &&
		      (u = (u32)kf.buf[24 + 0x3c] |
			   ((u32)kf.buf[24 + 0x3d] << 8), u) == 6u &&
		      kf.buf[24 + 0x40] == 0x06u);
		kp.key_index = 5u;
		kp.cipher = 0x000fac0du;	/* BIP-CMAC-256 */
		check("A118 IGTK idx5 BIP-CMAC-256(13) accepted; data cipher on idx4 refused",
		      hkf_key_params_validate(&kp) == 0 &&
		      hkf_build_add_key(&kf, 0u, 0u, &kp) == 0 &&
		      kf.buf[24] == 5u && kf.buf[24 + 0x40] == 0x0du &&
		      (kp.key_index = 4u, kp.cipher = 0x000fac04u,
		       hkf_key_params_validate(&kp) != 0));
		/* (2) default management key: NL80211 SET_KEY DEFAULT_MGMT ->
		 * 0x0079 mgmt body (idx, class flag, cipher byte at +0x04). */
		memset(&dp, 0, sizeof(dp));
		dp.key_index = 4u;
		dp.mgmt = 1u;
		dp.unicast = 0u;
		dp.multicast = 1u;
		dp.cipher = 0x000fac06u;
		check("A118 default-mgmt 0x0079 body: idx4, class flag, cipher byte 6",
		      hkf_default_key_params_validate(&dp) == 0 &&
		      hkf_build_default_key(&kf, 0u, 0u, &dp) == 0 &&
		      kf.cmd == 0x0079u && kf.len == 68u &&
		      kf.buf[24] == 4u && kf.buf[25] == 0u &&
		      kf.buf[26] == 1u && kf.buf[28] == 0x06u);
		dp.cipher = 0x000fac04u;
		check("A118 default-mgmt refuses a data cipher (worker 0x520b class gate)",
		      hkf_default_key_params_validate(&dp) == -EOPNOTSUPP);
		/* (3) robust-mgmt classification + Protected-bit stamp. */
		check("A118 robust mgmt = deauth/disassoc/action only",
		      himg_mgmt_is_robust(deauth_fc, sizeof(deauth_fc)) == 1 &&
		      himg_mgmt_is_robust(action_fc, sizeof(action_fc)) == 1 &&
		      himg_mgmt_is_robust(assoc_req, sizeof(assoc_req)) == 0 &&
		      himg_mgmt_is_robust(auth_fc, sizeof(auth_fc)) == 0 &&
		      himg_mgmt_is_robust(data_fc, sizeof(data_fc)) == 0 &&
		      himg_mgmt_is_robust(NULL, 26) == 0 &&
		      himg_mgmt_is_robust(deauth_fc, 10) == 0);
		memset(&hp, 0, sizeof(hp));
		hp.frame = deauth_fc;
		hp.frame_len = (u16)sizeof(deauth_fc);
		hp.cookie = 1u;
		hp.user_id = 1u;
		hp.protect = 1u;
		check("A118 builder stamps the 802.11 Protected bit on a robust frame",
		      himg_build_hcc_mgmt_tx(wire, sizeof(wire), &wl, &hp) == 0 &&
		      wl == (size_t)HIMG_MGMT_TX_FRAME_OFF + sizeof(deauth_fc) &&
		      wire[HIMG_MGMT_TX_FRAME_OFF] == 0xc0u &&
		      (wire[HIMG_MGMT_TX_FRAME_OFF + 1u] & 0x40u) != 0u);
		hp.protect = 0u;
		check("A118 builder leaves the Protected bit clear when not requested",
		      himg_build_hcc_mgmt_tx(wire, sizeof(wire), &wl, &hp) == 0 &&
		      wl == (size_t)HIMG_MGMT_TX_FRAME_OFF + sizeof(deauth_fc) &&
		      (wire[HIMG_MGMT_TX_FRAME_OFF + 1u] & 0x40u) == 0u);
		hp.protect = 1u;
		hp.frame = assoc_req;
		hp.frame_len = (u16)sizeof(assoc_req);
		check("A118 builder fail-closed: no Protected bit on a non-robust mgmt frame",
		      himg_build_hcc_mgmt_tx(wire, sizeof(wire), &wl, &hp) == -EINVAL);
		hp.frame = data_fc;
		hp.frame_len = (u16)sizeof(data_fc);
		check("A118 builder fail-closed: no Protected bit on a data frame",
		      himg_build_hcc_mgmt_tx(wire, sizeof(wire), &wl, &hp) == -EINVAL);
		/* (4) source hooks: SAE auth forwarding, PMF mirror, protect
		 * request across the kernel frames-API provider boundary. */
		check("A118 source hooks (SAE fwd + PMF mirror + protect bridge)",
		      mg && mgl && mglh && fapi && vsp && soc &&
		      strstr(am, "hap.rx_auth_fwd++;") != NULL &&
		      strstr(am, "hap_forward_to_host(f);") != NULL &&
		      strstr(am, "hap_auth_add(req.sa);") != NULL &&
		      strstr(am, "ap-mlme fwd: rx_auth_fwd=%u") != NULL &&
		      strstr(soc, "hsop_flag_mfp") != NULL &&
		      strstr(soc, "s->mfp = (int)hsop_flag_mfp") != NULL &&
		      strstr(mg, "robust = himg_mgmt_is_robust(params->buf, params->len) != 0;") != NULL &&
		      strstr(mg, "p.protect = (himg_u8)((robust && st && st->mfp) ? 1u : 0u);") != NULL &&
		      strstr(mg, "| robust_tx=%u protected_tx=%u") != NULL &&
		      strstr(mglh, "int himg_mgmt_is_robust(const himg_u8 *frame, size_t len);") != NULL &&
		      strstr(mgl, "wire[HIMG_MGMT_TX_FRAME_OFF + 1u] |= 0x40u;") != NULL &&
		      strstr(fapi, "u8\tprotect;") != NULL &&
		      strstr(vsp, "hp.protect = p->protect;") != NULL);
	}
	/* ---- A118-fix (WPA3-SAE association) guards: ap_mlme=2 host
	 * userspace AP-SME mode - pure mode gate, the wiphy-capability split,
	 * the never-claim delivery, the assoc-IE cache + .add_station firmware
	 * provisioning, and the unchanged ap_mlme=1 (WPA2 accepted line) path. */
	check("A118-fix host-SME mode gate is exactly ap_mlme=2 and WPA2 gate is exactly 1",
	      hap_mlme_gate(0u) == 0u && hap_mlme_gate(1u) == 1u &&
	      hap_mlme_gate(2u) == 0u && hap_mlme_gate(3u) == 0u &&
	      hap_mlme_host_sme(0u) == 0u && hap_mlme_host_sme(1u) == 0u &&
	      hap_mlme_host_sme(2u) == 1u && hap_mlme_host_sme(3u) == 0u &&
	      strstr(aml, "return ap_mlme == HAP_MLME_ON ? 1u : 0u;") != NULL &&
	      strstr(aml, "return ap_mlme == HAP_MLME_HOST_SME ? 1u : 0u;") != NULL &&
	      amlh && strstr(amlh, "#define HAP_MLME_HOST_SME\t2u") != NULL);
	check("A118-fix wiphy: device AP SME only at ap_mlme=1; host-SME keeps FULL_AP_CLIENT_STATE",
	      cfc && strstr(cfc, "if (hap_mlme_gate(hi5622_ap_mlme)) {") != NULL &&
	      strstr(cfc, "wiphy->flags |= WIPHY_FLAG_HAVE_AP_SME;") != NULL &&
	      strstr(cfc, "} else if (hap_mlme_host_sme(hi5622_ap_mlme)) {") != NULL &&
	      strstr(cfc, "DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode)") != NULL &&
	      strstr(cfc, "nl80211_mgmt_subscribe_ap_dev_sme") != NULL &&
	      count_occ(cfc, "wiphy->flags |= WIPHY_FLAG_HAVE_AP_SME;") == 1 &&
	      strstr(cfc, "wiphy->features |= NL80211_FEATURE_FULL_AP_CLIENT_STATE;") != NULL);
	check("A118-fix AP MLME never claims frames in host-SME mode",
	      strstr(am, "if (hap_mlme_host_sme(hi5622_ap_mlme)) {\n\t\thap.rx_host_sme++;\n\t\treturn 0;") != NULL &&
	      strstr(am, "if (!hap_mlme_gate(hi5622_ap_mlme)) {\n\t\thap.rx_rj_gate++;") != NULL &&
	      strstr(am, "if (!hap_mlme_gate(hi5622_ap_mlme) &&\n\t    !hap_mlme_host_sme(hi5622_ap_mlme))") != NULL);
	check("A118-fix forwarded assoc request is cached then provisioned on .add_station",
	      mg && strstr(mg, "if (hap_mlme_host_sme(hi5622_ap_mlme) &&\n\t    (rx.subtype == 0u || rx.subtype == 2u))\n\t\thi5622_ap_mlme_host_sme_cache(rx.frame") != NULL &&
	      strstr(mg, "hi5622_ap_mlme_host_sme_fwd++;") != NULL &&
	      strstr(am, "int hi5622_ap_mlme_host_sme_sta_add(struct hi5622_cfg80211 *c, u16 aid,") != NULL &&
	      strstr(am, "RESUME-ONLY") != NULL &&
	      strstr(am, "no assoc response and no cfg80211_new_sta") != NULL &&
	      strstr(am, "hi5622_data_tx_peer_set(hap.ctx, aid);") != NULL &&
	      strstr(am, "ap-mlme host-sme: mode=%u") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_sta_add(c, params->aid, mac)") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_flush()") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_sta_del(mac)") != NULL &&
	      rp && strstr(rp, "if (!hap_mlme_host_sme(hi5622_ap_mlme))\n\t\t\trx_parse_deliver_mgmt(ctx, &f);") != NULL);
	check("A118-fix ap_mlme=1 (WPA2 accepted line) path unchanged",
	      strstr(am, "hap.assoc_rsp_tx++;") != NULL &&
	      strstr(am, "hap_host_station_add(req.sa, aid, req.ies, req.ies_len);") != NULL &&
	      soc && strstr(soc, "hsop_post_user_add(c, band, vap_id, params->aid, mac)") != NULL &&
	      soc && strstr(soc, "hsop_post_asoc_syn(c, band, vap_id, params->aid,") != NULL &&
	      soc && strstr(soc, "hsop_mirror_flags(existing, params);") != NULL &&
	      amlh && strstr(amlh, "HAP_MLME_OFF\t\t0u") != NULL &&
	      strstr(amlh, "HAP_MLME_ON\t\t1u") != NULL);
	/* ---- A118-fix2 guards (round391 root cause): hostapd's
	 * FULL_AP_CLIENT_STATE auth-time station PRE-ADD must be accepted
	 * host-only (no cached assoc IEs required), and the firmware context is
	 * provisioned at the assoc-time .change_station (SET_STATION with the
	 * ASSOCIATED flag) - never a status-17 auth reject. */
	check("A118-fix2 auth-time pre-add accepted host-only (no cache demand)",
	      soc && strstr(soc, "!(params->sta_flags_set & (1u << NL80211_STA_FLAG_ASSOCIATED))") != NULL &&
	      soc && strstr(soc, "accepted host-only (hostapd FULL_AP_CLIENT_STATE pre-add") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_unassoc_add++;") != NULL &&
	      soc && strstr(soc, "AP_UNABLE_TO_HANDLE_NEW_STA") != NULL &&
	      soc && strstr(soc, "status 17") != NULL);
	check("A118-fix2 assoc-time .change_station provisions the fw context",
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_has_ctx(mac)") != NULL &&
	      soc && strstr(soc, "host-SME firmware context NOT provisioned (%d) - accepting a degraded host-only update") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_assoc_prov++;") != NULL &&
	      soc && strstr(soc, "NL80211_STA_FLAG_ASSOCIATED") != NULL &&
	      am && strstr(am, "int hi5622_ap_mlme_host_sme_has_ctx(const u8 *mac)") != NULL &&
	      am && strstr(am, "unassoc_add=%u assoc_prov=%u") != NULL &&
	      am && strstr(am, "hi5622_ap_mlme_host_sme_unassoc_add;") != NULL);
	/* ---- A118-fix3 guards (round392): the mgmt_tx pre-commit retry /
	 * failure-class deciders and the host-SME forwarded-frame witness that
	 * make the next fire localise an SAE response drop to the driver. */
	check("A118-fix3 mgmt_tx retries only pre-commit refusals and records the failure class",
	      mg && strstr(mg, "A115: never retry a committed post") != NULL &&
	      mg && strstr(mg, "hi5622_frame_post_phase(c->ctx, wire, wire_len,") != NULL &&
	      mg && strstr(mg, "mgmt_state.tx_post_errors++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.tx_build_errors++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.tx_err_committed = committed;") != NULL &&
	      mg && strstr(mg, "txerr{build=%u post=%u retries=%u retry_ok=%u last_sub=0x%02x last_len=%u last_rc=%d committed=%u}") != NULL &&
	      mg && strstr(mg, "usleep_range(2000, 5000);") != NULL);
	check("A118-fix3 host-SME forwarded-frame witness (commit/confirm/assoc classes)",
	      mg && strstr(mg, "host-SME mgmt RX witness %u/8") != NULL &&
	      mg && strstr(mg, "mgmt_state.rx_sme_auth_commit++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.rx_sme_auth_confirm++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.rx_sme_assoc++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.rx_sme_dumps < 8u") != NULL &&
	      mg && strstr(mg, "host_sme_rx{commit=%u confirm=%u assoc=%u other=%u dumps=%u}") != NULL &&
	      amh && strstr(amh, "extern unsigned int hi5622_ap_mlme_verbose;") != NULL);
	/* ---- A118-fix4 guards (round393): the ap_mlme=2 station lifecycle must
	 * always succeed across hostapd's remove/re-add churn - fast resume of a
	 * complete context, pre-commit retries, host-only del keeping the cache
	 * and firmware user, and the always-success add/change with degraded
	 * fallbacks instead of -ENOENT. */
	check("A118-fix4 host-SME station lifecycle always succeeds (fast resume + retry)",
	      am && strstr(am, "A118-fix4: a transient frame-post refusal") != NULL &&
	      am && strstr(am, "re-add resumed (context already complete, mask=0x7)") != NULL &&
	      am && strstr(am, "if (attempt < 2 && rc == -EBUSY)") != NULL &&
	      am && strstr(am, "add_fast=%u add_retries=%u") != NULL &&
	      soc && strstr(soc, "accepting a degraded host-only entry so hostapd's station lifecycle continues") != NULL &&
	      soc && strstr(soc, "accepting a degraded host-only update so hostapd's lifecycle continues") != NULL &&
	      soc && strstr(soc, "sta-ops host-sme: add_ok=%u add_dup=%u add_degraded=%u last_add_rc=%d") != NULL &&
	      soc && strstr(soc, "sta_ops_sme_change_autocreate++;") != NULL &&
	      soc && strstr(soc, "hi5622_ap_mlme_host_sme_sta_add(c, aid, mac);") != NULL);
	check("A118-fix4 hostapd remove/re-add churn keeps the cache and firmware user",
	      am && strstr(am, "A118-fix4: this is a PEEK, not a consume") != NULL &&
	      am && strstr(am, "A118-fix4: the cached (Re)Assoc Request IEs are KEPT") != NULL &&
	      soc && strstr(soc, "host-only remove (firmware context + assoc IEs kept for hostapd's re-add)") != NULL &&
	      soc && strstr(soc, "sta_ops_sme_del_hostonly++;") != NULL);
	/* ---- A118-fix5 guards (round394): the 0x00E3 rate-vector config must be
	 * retryable (a transient commit-recheck -EBUSY must NOT consume the
	 * one-shot), applied PER STATION in host-SME mode, and re-applied by the
	 * fast-path re-add / AUTHORIZED republish; without user+0x32A bits0/2 and
	 * u16 user+0x328=0x0EFF the TX descriptor rate word is 0 and the MAC
	 * completes frames without a PPDU (EAPOL msg1 never radiates). */
	check("A118-fix5 rate-vector 0x00E3 retryable + per-station in host-SME",
	      am && strstr(am, "A118-fix5: one 0x00E3 post sequence with pre-commit retries") != NULL &&
	      am && strstr(am, "hap_post_rate_vector_cfg_sta") != NULL &&
	      am && strstr(am, "s->rate_cfg_done = true;") != NULL &&
	      am && strstr(am, "hap.assoc_rate_cfg_retries++;") != NULL &&
	      am && strstr(am, "rate_cfg_ok=%u rate_cfg_fail=%u rate_cfg_retries=%u") != NULL &&
	      am && strstr(am, "one-shot is consumed only on SUCCESS") != NULL &&
	      am && strstr(am, "re-add also applies the per-station rate-vector") != NULL &&
	      am && strstr(am, "last chance to apply the per-station rate-vector") != NULL &&
	      am && strstr(am, "hap_rate_vector_cfg_gate(hi5622_ap_mlme_rate_vector_cfg, &sent)") != NULL);
	/* ---- A118-fix6 guards (round395): the per-user config family must be
	 * retried on a transient pre-commit refusal (known-good fires post all
	 * bodies: A37 cfg_posts=6 cfg_refused=0; round395 refused 2 and the MAC
	 * fetched/consumed the EAPOL nodes without a PPDU), the band-ctx family
	 * must use the same retry, and an INCOMPLETE family must be repaired by
	 * the fast-path re-add from the cached assoc IEs. */
	check("A118-fix6 per-user cfg family retried + repaired on re-add",
	      am && strstr(am, "A118-fix6: a pre-commit refusal") != NULL &&
	      am && strstr(am, "hap_post_cfg_frame_retry") != NULL &&
	      am && strstr(am, "cfg_posts=%u cfg_refused=%u cfg_retries=%u") != NULL &&
	      am && strstr(am, "cfg_retries=%u cfg_rescue=%u") != NULL &&
	      am && strstr(am, "A118-fix6: repair an INCOMPLETE per-user config family") != NULL &&
	      am && strstr(am, "A118-fix6: same pre-commit retry as the per-user cfg family") != NULL &&
	      am && strstr(am, "bool\tuser_cfg_done;") != NULL &&
	      am && strstr(am, "hi5622_ap_mlme_host_sme_cfg_rescue++") != NULL &&
	      am && strstr(am, "hap_post_cfg_frame_retry(\"ap_mlme_user_cfg\"") != NULL &&
	      am && strstr(am, "hap_post_cfg_frame_retry(\"ap_mlme_sta_vap_info\"") != NULL);
	/* ---- A118-fix6b (audit B1): a band-ctx body lost after the pre-commit
	 * retries must fail the WHOLE per-user family, otherwise the callers set
	 * user_cfg_done and the fast-path/AUTHORIZED repair is skipped exactly in
	 * the no-PPDU case (the 0x320 TX-user-MAC / 0x322 TID-validity bodies
	 * missing).  This KAT case models the retry-exhausted branch by pinning:
	 * all four band-ctx failure sites -> hap_band_ctx_note_fail(&first_err,...);
	 * the helper's *first_err write; the incomplete counter; the success-only
	 * user_cfg_done gates (3 x "s->user_cfg_done = true;"); the fast-path
	 * repair gate (!user_cfg_done) and the AUTHORIZED repair gate. */
	check("A118-fix6b retry-exhausted band-ctx failure fails the family + triggers the rescue",
	      am && strstr(am, "static void hap_band_ctx_note_fail(int *first_err, int brc)") != NULL &&
	      am && strstr(am, "*first_err = brc;") != NULL &&
	      am && count_occ(am, "hap_band_ctx_note_fail(&first_err, brc);") == 4 &&
	      am && strstr(am, "if (first_err)") != NULL &&
	      am && strstr(am, "hap.assoc_user_cfg_incomplete++;") != NULL &&
	      am && count_occ(am, "per-user family marked INCOMPLETE") == 4 &&
	      am && count_occ(am, "s->user_cfg_done = true;") == 3 &&
	      am && strstr(am, "A118-fix6: repair an INCOMPLETE per-user config family") != NULL &&
	      am && strstr(am, "!st->user_cfg_done") != NULL &&
	      am && strstr(am, "A118-fix6b: AUTHORIZED-edge repair of an INCOMPLETE per-user cfg") != NULL &&
	      am && strstr(am, "incomplete=%u band_ctx=%u/%u") != NULL);
	/* ---- A118-fix7 guards (round397): the class-5 direct EAPOL mirror - the
	 * only carrier proven to reach a client on this line (A59b/A60) - must
	 * retry a transient pre-commit H2D refusal (round397: post_fail=2
	 * fail_rc=-16 fail_stage=post) and never retry a committed post (A115);
	 * the EAPOL post's TXQ key (user/tid/ring wptr) is a first-class decider. */
	check("A118-fix7 direct-EAPOL mirror pre-commit retry + EAPOL TXQ decider",
	      dt && strstr(dt, "A118-fix7/9/10: the class-5 direct mirror is the EAPOL msg1") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.post_retries++;") != NULL &&
	      dt && strstr(dt, "hi5622_frame_post_phase(ctx, wire, wire_len,") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.post_committed++;") != NULL &&
	      dt && strstr(dt, "A118-fix7: the EAPOL post's TXQ key/position") != NULL &&
	      dt && strstr(dt, "d->eapol_tx_user = tx_user;") != NULL &&
	      dt && strstr(dt, "eapol{user=%u tid=%u wptr=%u") != NULL &&
	      dt && strstr(dt, "eapol{user=%u tid=%u wptr=%u") != NULL &&
	      hd && strstr(hd, "post_retries=%u post_committed=%u") != NULL);
	/* ---- A118-fix9 guards (round400): the class-5 EAPOL mirror must NEVER be
	 * dropped early when the A107 H2D priority window is active - it waits
	 * (bounded 20 x 2 ms) and posts normally; only a window held past the
	 * bound falls back to the counted skip with a rate-limited diagnostic.
	 * The pre-commit retry budget is raised to 5 attempts; a COMMITTED post
	 * is still never retried (A115). */
	check("A118-fix9 mirror bounded-prio-wait (never early drop) + 5-attempt committed-safe retry",
	      dt && strstr(dt, "A118-fix9: bounded wait for the A107 H2D priority window") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_PRIO_WAIT_MS") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_PRIO_SLEEP_MS") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.prio_waits++;") != NULL &&
	      dt && strstr(dt, "while (waited < HDTX_MIRROR_PRIO_WAIT_MS &&") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.prio_wait_ms += waited;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.prio_skips++;") != NULL &&
	      dt && strstr(dt, "EAPOL mirror dropped - A107 H2D priority window still active after") != NULL &&
	      /* fix10 superseded the fix9 5-attempt budget with an 8-attempt
	       * budget that keeps the same A115 committed-post rule (pinned by
	       * the A118-fix10 guard below). */
	      dt && strstr(dt, "A115: a COMMITTED post is never retried") != NULL &&
	      hd && strstr(hd, "prio_waits=%u prio_wait_ms=%u prio_skips=%u") != NULL);
	/* ---- A118-fix10 guards (round401): the class-5 direct EAPOL mirror must
	 * carry a read-only direct-leg TX-status witness (D2H 0x01F3 proxy: base at
	 * each committed post + delta/seen/ms), a longer bounded pre-commit budget
	 * (8 attempts, 3-8 ms) with committed-post-never-retried (A115), and a
	 * bounded deterministic fallback: re-post the same direct frame once when
	 * no 0x01F3 event follows a committed unicast unprotected EAPOL post. */
	check("A118-fix10 direct-EAPOL TX-status witness + 8-attempt retry + 0x01F3 fallback",
	      dt && strstr(dt, "A118-fix10: one bounded pre-commit post sequence") != NULL &&
	      dt && strstr(dt, "hdtx_mirror_post_wire") != NULL &&
	      dt && strstr(dt, "for (attempt = 0; attempt < 8u; attempt++)") != NULL &&
	      dt && strstr(dt, "u32 txbase = hi5622_mgmt_tx_status_count();") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txdone_base = txbase;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txdone_seen++;") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_TXDONE_WAIT_MS") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_FALLBACK_MAX") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.fallback_reposts++;") != NULL &&
	      /* fix11 refined the fix10 global-proxy fallback into a per-frame
	       * cookie match + always-fire 2b fallback (pinned by the
	       * A118-fix11 guard); the API now comes from hi5622_mgmt.h. */
	      dt && strstr(dt, "#include \"hi5622_mgmt.h\"") != NULL &&
	      hd && strstr(hd, "txdone_posts=%u txdone_total=%u txdone_base=%u txdone_after=%u txdone_seen=%u txdone_ms=%u fallback_reposts=%u") != NULL);
	/* ---- A118-fix11 guards (round402): the 0x01F3 completion body is decoded
	 * ({u32 frame_id; u8 cookie; u16 user}); the direct-EAPOL mirror stamps a
	 * rotating 4-bit cookie and matches the per-frame event; the bounded
	 * fallback fires on every committed unicast unprotected EAPOL post (2b);
	 * and the mirror diag struct has a SINGLE shared definition (the fix10
	 * duplicate drifted and corrupted round402's last_enq_/txdone_ deciders). */
	check("A118-fix11 per-frame 0x01F3 decode + cookie match + shared diag struct",
	      mg && strstr(mg, "A118-fix11: decode the 8-byte body") != NULL &&
	      /* fix11b moved the body decode into the portable, host-KATed
	       * himg_decode_tx_status() and corrected the body offset (syn_id +
	       * u16 len) and the cookie/user positions. */
	      mg && strstr(mg, "himg_decode_tx_status(body, HIMG_TX_STATUS_BODY_LEN") != NULL &&
	      mg && strstr(mg, "payload + HIMG_SYN_OFF + 4u") != NULL &&
	      mg && strstr(mg, "hi5622_mgmt_tx_status_snapshot") != NULL &&
	      dt && strstr(dt, "A118-fix11: stamp a rotating 4-bit cookie") != NULL &&
	      dt && strstr(dt, "p.cookie = (u16)(d->mirror_cookie++ & 0x0fu);") != NULL &&
	      dt && strstr(dt, "A118-fix12: the direct class-5 DATA EAPOL post has") != NULL &&
	      dt && strstr(dt, "hi5622_mgmt_tx_status_snapshot(ev, 8)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txframe_match++;") != NULL &&
	      /* fix12 made the fallback unconditional/bounded; the message is
	       * pinned by the A118-fix12 guard below. */
	      dt && strstr(dt, "bounded extra transmission") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_FALLBACK_MAX") != NULL &&
	      dth && strstr(dth, "A118-fix7/9/10/11: read-only direct-path") != NULL &&
	      dth && strstr(dth, "txframe_cookie") != NULL &&
	      hd && strstr(hd, "txframe_cookie=%u txframe_events=%u txframe_match=%u txframe_lastid=%08x txframe_users=%u txframe_ms=%u") != NULL &&
	      dth && count_occ(dth, "struct hdtx_mirror_diag {") == 1 &&
	      dt && count_occ(dt, "struct hdtx_mirror_diag {") == 0 &&
	      hd && count_occ(hd, "struct hdtx_mirror_diag {") == 0);
	/* ---- A118-fix11b (audit B1): exact 0x01F3 8-byte body decode vector.
	 * Source: A27 vendor completion builder (CA 0x91CD6-0x91D0A: ldrb
	 * cookie,[cb+8]; ldrh user,[cb+9]) and the captured live bodyprefix
	 * "... f3 01 08 00 02 00 00 00": body = {u32 frame_id; u8 cookie in the
	 * HIGH nibble; u16 user at body+5}.  A stamped 4-bit cookie must match
	 * the decoded high-nibble cookie (the B1 bug compared the low nibble). */
	{
		const u8 b1[HIMG_TX_STATUS_BODY_LEN] =
			{ 0x02, 0x00, 0x00, 0x00, 0x50, 0xff, 0x0f, 0x00 };
		/* body[4] = (cookie 0x0e << 4) | 0x7: only the HIGH nibble is
		 * the cookie, the low nibble is junk and must be ignored. */
		const u8 b2[HIMG_TX_STATUS_BODY_LEN] =
			{ 0x44, 0x33, 0x22, 0x11, 0xe7, 0x01, 0x00, 0x00 };
		struct himg_tx_status ts;
		u8 stamped1 = 5u, stamped2 = 0x0eu;
		int ok1, ok2, ok3, ok4;

		memset(&ts, 0, sizeof(ts));
		ok1 = himg_decode_tx_status(b1, sizeof(b1), &ts) == 0 &&
		      ts.frame_id == 0x00000002u && ts.cookie == 5u &&
		      ts.user == 0x0fffu;
		ok2 = himg_decode_tx_status(b2, sizeof(b2), &ts) == 0 &&
		      ts.frame_id == 0x11223344u && ts.cookie == 0x0eu &&
		      ts.user == 0x0001u;
		ok3 = himg_decode_tx_status(b1, 7u, &ts) != 0;
		ok4 = himg_decode_tx_status(b1, sizeof(b1), &ts) == 0 &&
		      (ts.cookie & 0x0fu) == (stamped1 & 0x0fu) &&
		      himg_decode_tx_status(b2, sizeof(b2), &ts) == 0 &&
		      (ts.cookie & 0x0fu) == (stamped2 & 0x0fu);
		check("A118-fix11b 0x01F3 body decode (cookie high nibble, user +5, frame_id) + stamped match",
		      ok1 && ok2 && ok3 && ok4);
	}
	/* ---- A118-fix12 guards (round403): the direct class-5 DATA EAPOL post has
	 * no demonstrated per-frame 0x01F3 completion (round403 decoded an event with
	 * frame_id 0 / user 0 / a non-matching cookie), so 0x01F3 is diagnostic only
	 * (labelled event stream + newest cookie/user/frame_id), the fallback is
	 * UNCONDITIONAL and bounded (re-post once, max 4/fire), and the second
	 * carrier's DP gate state (A112 probe state / peer-gate drops) is a decider. */
	check("A118-fix12 0x01F3 diagnostic-only + unconditional bounded fallback + DP deciders",
	      mg && strstr(mg, "A118-fix12: label the decoded stream") != NULL &&
	      mg && strstr(mg, "0x01F3 direct-leg TX-status: frame_id=%u") != NULL &&
	      dt && strstr(dt, "A118-fix12: the direct class-5 DATA EAPOL post has") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txframe_nomatch++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txframe_lastcookie =") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.txframe_uid = p.user_id;") != NULL &&
	      dt && strstr(dt, "if (hdtx_mirror.fallback_reposts <") != NULL &&
	      dt && strstr(dt, "bounded extra transmission") != NULL &&
	      dt && strstr(dt, "probe_state=%u peer_drop=%u") != NULL &&
	      dth && strstr(dth, "txframe_nomatch") != NULL &&
	      hd && strstr(hd, "txframe_lastcookie=%u txframe_lastuser=%u txframe_uid=%u txframe_fc=0x%02x txframe_nomatch=%u") != NULL);
	/* ---- A118-fix13 guards (round404): the fallback re-post of a unicast
	 * unprotected EAPOL direct mirror carries the vendor g0-id6 ctl fill
	 * ctl[4]=1 / ctl[5]=frame class (A27) as a bounded alternate-class
	 * experiment (host-SME mode only; Protected bit untouched); the DP-path
	 * EAPOL posts that arm the A38 kick are counted. */
	check("A118-fix13 alternate-class ctl fill on fallback re-post + EAPOL kick decider",
	      dt && strstr(dt, "rp < HDTX_MIRROR_REPOST_PER_FRAME") != NULL &&
	      dt && strstr(dt, "hap_mlme_host_sme(hi5622_ap_mlme)") != NULL &&
	      dt && strstr(dt, "ctl2[HIMG_CTL_TYPE_CLASS] = 0x01u;") != NULL &&
	      dt && strstr(dt, "ctl2[HIMG_CTL_FRAME_CLASS] =") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ctlfill_posts++;") != NULL &&
	      dt && strstr(dt, "ctlfill=%u events=%u match=%u") != NULL &&
	      dt && strstr(dt, "d->eapol_kick_posts++;") != NULL &&
	      dt && strstr(dt, "eapol{user=%u tid=%u wptr=%u kick=%u}") != NULL &&
	      dt && strstr(dt, "#include \"hi5622_ap_mlme.h\"") != NULL &&
	      dth && strstr(dth, "ctlfill_posts") != NULL &&
	      hd && strstr(hd, "txframe_nomatch=%u ctlfill_posts=%u") != NULL);
	/* ---- A118-fix14 guards (round405): the A27 g0-id6 vendor class fill
	 * (ctl[4]=0x01 / ctl[5]=(frame[0]>>4)&0x0f) that made the FALLBACK re-post
	 * radiate is now applied to the INITIAL direct EAPOL mirror post too
	 * (host-SME mode only; mgmt_ctl_parity stays 0), with separate
	 * ctlfill_posts/ctlfill_initial/ctlfill_fallback deciders and a
	 * fill-vs-frame sanity check that must not disturb the 802.11 body. */
	check("A118-fix14 initial-post vendor class fill + fill/body sanity + deciders",
	      dt && strstr(dt, "A118-fix14 (round405): the A27 g0-id6 vendor class fill") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ctlfill_posts++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ctlfill_initial++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ctlfill_fallback++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.fill_body_mismatch++;") != NULL &&
	      dt && strstr(dt, "direct EAPOL initial post ctlfill=%u") != NULL &&
	      dt && strstr(dt, "himg_tx_ctl_fill_body_ok(wire, wire_len, snap,") != NULL &&
	      dth && strstr(dth, "ctlfill_initial") != NULL &&
	      dth && strstr(dth, "fill_body_mismatch") != NULL &&
	      hd && strstr(hd, "ctlfill_posts=%u ctlfill_initial=%u ctlfill_fallback=%u ctlfill_body_bad=%u") != NULL);
	/* ---- A118-fix14b (audit B1): the A27 ctl fill may only touch the 48-byte
	 * vendor TX control block; the frame region must equal the host MPDU
	 * snapshot.  The LLC/SNAP 0xaaaa of a data EAPOL MPDU is at frame offset
	 * 24 (after the 24-byte 802.11 header) - NOT at +6/+7 (addr1 bytes), the
	 * fix14 check bug that false-positived. */
	{
		const size_t foff = 12u + 48u;	/* HIMG_HCC_HDR_LEN + ctl len */
		u8 wire[12u + 48u + 40u];
		u8 snap[40];
		int ok_pos, ok_hdr_bad, ok_llc_bad;

		memset(wire, 0, sizeof(wire));
		memset(snap, 0, sizeof(snap));
		/* real data MPDU prefix: FC 08 02 (data, FromDS), addrs, seq,
		 * then LLC/SNAP aa aa 03 00 00 00 88 8e at offset 24. */
		snap[0] = 0x08; snap[1] = 0x02;
		snap[4] = 0x14; snap[5] = 0xac; snap[6] = 0x60;
		snap[10] = 0x02; snap[16] = 0x02;
		snap[22] = 0x60;
		snap[24] = 0xaa; snap[25] = 0xaa; snap[26] = 0x03;
		snap[29] = 0x88; snap[30] = 0x8e;
		memcpy(wire + foff, snap, sizeof(snap));
		ok_pos = himg_tx_ctl_fill_body_ok(wire, sizeof(wire), snap,
						  sizeof(snap), foff) == 0;
		/* negative 1: a wire byte in the frame region differs (as if the
		 * fill or a bug touched the body) */
		wire[foff + 10u] ^= 0xff;
		ok_hdr_bad = himg_tx_ctl_fill_body_ok(wire, sizeof(wire), snap,
						      sizeof(snap), foff) != 0;
		wire[foff + 10u] ^= 0xff;
		/* negative 2: LLC corrupted in the snapshot (wrong offset would
		 * also be caught: snap[+6] is addr1, not the LLC) */
		snap[24] = 0x00;
		ok_llc_bad = himg_tx_ctl_fill_body_ok(wire, sizeof(wire), snap,
						      sizeof(snap), foff) != 0;
		check("A118-fix14b fill/body sanity guard (LLC 0xaaaa at frame offset 24)",
		      ok_pos && ok_hdr_bad && ok_llc_bad &&
		      HIMG_EAPOL_LLC_OFF == 24u);
	}
	/* ---- A118-fix17 guards: the direct class-5 EAPOL radiation is boot-dependent
	 * (radiating 398/405/407 vs silent 400/401/402/404/406/408), so the bounded
	 * extra transmission is extended to 2-3 re-posts per frame (20/50/50 ms) with
	 * a hard per-fire cap of 6, plus read-only post-time state deciders (frame-post
	 * coalescing state, wire-ready poll ms, AP-ready-to-post ms, 4-deep outcome
	 * ring).  A115 semantics kept: committed posts are never "retried". */
	check("A118-fix17 extended bounded re-posts + post-time state correlation deciders",
	      dt && strstr(dt, "A118-fix17: the direct class-5 EAPOL radiation is boot-dependent") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_REPOST_PER_FRAME	3u") != NULL &&
	      dt && strstr(dt, "HDTX_MIRROR_REPOST_LATER_MS	50u") != NULL &&
	      /* A118-fix32 raised the per-fire bounded extra-transmission cap to
	       * 12 (the msg1 burst coverage); fix17's schedule/loop is unchanged. */
	      dt && strstr(dt, "HDTX_MIRROR_FALLBACK_MAX	12u") != NULL &&
	      dt && strstr(dt, "hd tx_mirror.repost_later++") == NULL &&
	      dt && strstr(dt, "hdtx_mirror.repost_later++;") != NULL &&
	      dt && strstr(dt, "hi5622_frame_post_state_snapshot(&fst)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.post_ring[") != NULL &&
	      dt && strstr(dt, "post_state_ap_ms") != NULL &&
	      fph && strstr(fph, "hi5622_frame_post_state_snapshot") != NULL &&
	      fph && strstr(fph, "last_wait_ms") != NULL &&
	      dth && strstr(dth, "post_state_inflight") != NULL &&
	      dth && strstr(dth, "post_ring[HDTX_MIRROR_EV_RING]") != NULL &&
	      hd && strstr(hd, "post_state{inflight=0x%x pending=0x%x out0=0x%08x ready_ms=%u ap_ms=%u} ring=%08x,%08x,%08x,%08x") != NULL);
	/* ---- A118-fix21 guards (round412): the A69 census showed the host-SME
	 * MGMT TX path is lossy in the same way the EAPOL mirror was
	 * (auth_to_client=2 vs auth_from_client=20), so the same A27 g0-id6 vendor
	 * class fill (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f) is now applied to
	 * host-SME MGMT frames (ap_mlme=2 only; mgmt_ctl_parity/params unchanged)
	 * with a body-sanity guard and mgmt_fill deciders.  Both the builder
	 * (parity OR per-frame ctl_fill) and the kernel gate are pinned. */
	{
		u8 mframe[HIMG_MGMT_TX_MIN_FRAME + 6u];
		u8 mwire[HIMG_MGMT_TX_MAX_TOTAL];
		struct himg_tx_params hp;
		size_t mlen = 0;
		int ok_fill, ok_plain, ok_parity;

		memset(mframe, 0, sizeof(mframe));
		mframe[0] = 0xb0u;	/* auth response subtype 11, version 0 */
		mframe[4] = 0x14u; mframe[10] = 0x02u;
		memset(&hp, 0, sizeof(hp));
		hp.frame = mframe;
		hp.frame_len = (u16)sizeof(mframe);
		hp.dst = 0u;
		hp.band = 0u;
		hp.cookie = 1u;
		hi5622_mgmt_ctl_parity = 0u;
		hp.ctl_fill = 1u;
		ok_fill = himg_build_hcc_mgmt_tx(mwire, sizeof(mwire), &mlen,
						 &hp) == 0 &&
			  mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS] == 0x01u &&
			  mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_FRAME_CLASS] ==
				  (u8)((mframe[0] >> 4) & 0x0fu) &&
			  memcmp(mwire + HIMG_MGMT_TX_FRAME_OFF, mframe,
				 sizeof(mframe)) == 0;
		/* same builder, no per-frame fill and parity 0: ctl stays 0
		 * (accepted-line wire unchanged) */
		hp.ctl_fill = 0u;
		ok_plain = himg_build_hcc_mgmt_tx(mwire, sizeof(mwire), &mlen,
						  &hp) == 0 &&
			   mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS] == 0x00u &&
			   memcmp(mwire + HIMG_MGMT_TX_FRAME_OFF, mframe,
				  sizeof(mframe)) == 0;
		/* the existing parity path still works (param semantics kept) */
		hi5622_mgmt_ctl_parity = 1u;
		ok_parity = himg_build_hcc_mgmt_tx(mwire, sizeof(mwire), &mlen,
						   &hp) == 0 &&
			    mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS] == 0x01u;
		hi5622_mgmt_ctl_parity = 0u;
		mg = mg;	/* keep the slurp used by the guard below */
		check("A118-fix21 host-SME MGMT class fill (builder vector: fill on/plain/parity; body unchanged)",
		      ok_fill && ok_plain && ok_parity &&
		      mg && strstr(mg, "A118-fix21: in host userspace AP-SME mode") != NULL &&
		      mg && strstr(mg, "mgmt_state.mgmt_fill_posts++") != NULL &&
		      /* fix21b: own short line (the long mgmt row is truncated in the
	       * A28 capture) */
	      mg && strstr(mg, "mgmt_fill: posts=%u initial=%u body_bad=%u") != NULL &&
	      /* fix21c: the short fill line is emitted BEFORE the long mgmt row */
	      mg && strstr(mg, "A118-fix21c: emit the short fill line FIRST") != NULL &&
	      mg && strstr(mg, "mg = mg;") == NULL &&
		      mg && strstr(mg, "hi5622: mgmt_tx host-SME vendor class fill") != NULL &&
		      mgl && strstr(mgl, "hi5622_mgmt_ctl_parity || p->ctl_fill") != NULL &&
		      fapi && strstr(fapi, "ctl_fill") != NULL);
	}
	/* ---- A118-fix21d guards: the fix21 body-sanity counter had ONE false
	 * positive in the fix21c smoke (posts=14 initial=14 body_bad=1): a
	 * PROTECTED robust mgmt frame where the builder legitimately sets the
	 * Protected bit (frame[1] |= 0x40).  The guard now allows exactly that
	 * bit for protect=1 frames (MMIE appended later by the MAC, not in the
	 * wire copy), still rejects any body/length mismatch, and the short status
	 * line carries per-subtype fill counters (auth/assoc/action/other). */
	{
		const size_t foff = (size_t)HIMG_MGMT_TX_FRAME_OFF;
		u8 mf[30];
		u8 mw[foff + 30u];
		int ok_unprot, ok_prot, ok_unprot_protbit_bad, ok_body_bad,
		    ok_short_bad;

		memset(mf, 0, sizeof(mf));
		mf[0] = 0xc0u;	/* deauth subtype 12 (robust mgmt) */
		mf[1] = 0x00u;
		mf[4] = 0x14u; mf[10] = 0x02u;
		memset(mw, 0, sizeof(mw));
		memcpy(mw + foff, mf, sizeof(mf));
		ok_unprot = himg_mgmt_fill_body_ok(mw, sizeof(mw), mf,
						   sizeof(mf), foff, 0u) == 0;
		/* protected: builder sets frame[1] |= 0x40 in the wire copy */
		mw[foff + 1u] |= 0x40u;
		ok_prot = himg_mgmt_fill_body_ok(mw, sizeof(mw), mf,
						 sizeof(mf), foff, 1u) == 0;
		/* the same bit set without protect=1 must be rejected */
		ok_unprot_protbit_bad = himg_mgmt_fill_body_ok(mw, sizeof(mw), mf,
							       sizeof(mf), foff,
							       0u) != 0;
		mw[foff + 1u] &= (u8)~0x40u;
		mw[foff + 10u] ^= 0xffu;
		ok_body_bad = himg_mgmt_fill_body_ok(mw, sizeof(mw), mf,
						     sizeof(mf), foff, 0u) != 0;
		mw[foff + 10u] ^= 0xffu;
		ok_short_bad = himg_mgmt_fill_body_ok(mw, sizeof(mw), mf, 24u,
						      foff, 0u) != 0;
		check("A118-fix21d mgmt fill body guard (protected-bit allowance + body/length negatives) + per-subtype counters",
		      ok_unprot && ok_prot && ok_unprot_protbit_bad &&
		      ok_body_bad && ok_short_bad &&
		      mg && strstr(mg, "A118-fix21d: fill body-sanity guard") != NULL &&
		      mg && strstr(mg, "himg_mgmt_fill_body_ok(wire, wire_len, params->buf") != NULL &&
		      mg && strstr(mg, "mgmt_state.mgmt_fill_auth++") != NULL &&
		      mg && strstr(mg, "body_bad=%u auth=%u assoc=%u action=%u other=%u") != NULL &&
		      mgl && strstr(mgl, "A118-fix21d: MGMT-TX fill body-sanity guard") != NULL);
	}
	/* ---- A118-fix22: the host-SME EAPOL msg1 data MPDU is posted through the
	 * PROVEN g0-id6 MGMT TX builder/poster (A27 ctl fill) as an additional
	 * carrier.  Vector: a real 153-byte FromDS EAPOL data MPDU builds with the
	 * fill on, keeps every frame byte (LLC 0xaaaa at offset 24), and the data
	 * ctl class stays 0; source pins: host-SME gate in data_tx, bounded
	 * pre-commit retries, committed-safe, deciders. */
	{
		u8 mpdu[153];
		u8 mwire[HIMG_HCC_HDR_LEN + HIMG_MGMT_TX_CTL_LEN + 153u];
		struct himg_tx_params hp;
		size_t mlen = 0u;
		int ok_build, ok_body, ok_plain;

		memset(mpdu, 0, sizeof(mpdu));
		mpdu[0] = 0x08u; mpdu[1] = 0x02u;	/* data, FromDS */
		mpdu[4] = 0x14u; mpdu[5] = 0xacu; mpdu[6] = 0x60u;
		mpdu[4 + 3] = 0x80u;
		mpdu[10] = 0x02u; mpdu[16] = 0x02u;
		mpdu[22] = 0x40u;
		mpdu[24] = 0xaau; mpdu[25] = 0xaau; mpdu[26] = 0x03u;
		mpdu[29] = 0x88u; mpdu[30] = 0x8eu;
		mpdu[31] = 0x02u; mpdu[32] = 0x03u; mpdu[33] = 0x00u;
		mpdu[34] = 0x75u; mpdu[35] = 0x02u; mpdu[36] = 0x00u;
		mpdu[37] = 0x88u; mpdu[38] = 0x00u;
		memset(&hp, 0, sizeof(hp));
		hp.frame = mpdu;
		hp.frame_len = (u16)sizeof(mpdu);
		hp.dst = 0u;
		hp.band = 0u;
		hp.cookie = 1u;
		hp.ctl_fill = 1u;
		ok_build = himg_build_hcc_mgmt_tx_data(mwire, sizeof(mwire), &mlen, &hp) == 0;
		ok_body = ok_build &&
			  memcmp(mwire + HIMG_MGMT_TX_FRAME_OFF, mpdu,
				 sizeof(mpdu)) == 0 &&
			  himg_tx_ctl_fill_body_ok(mwire, mlen, mpdu,
						   sizeof(mpdu),
						   HIMG_MGMT_TX_FRAME_OFF) == 0 &&
			  mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS] == 0x01u &&
			  mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_FRAME_CLASS] == 0x00u;
		hp.ctl_fill = 0u;
		ok_plain = himg_build_hcc_mgmt_tx_data(mwire, sizeof(mwire), &mlen, &hp) == 0 &&
			   mwire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS] == 0x00u;
		check("A118-fix22 host-SME EAPOL via MGMT TX path (data builder fill + frame bytes intact + host-SME gated call)",
		      ok_build && ok_body && ok_plain &&
		      dt && strstr(dt, "A118-fix22 (round413)") != NULL &&
		      dt && strstr(dt, "hi5622_mgmt_tx_eapol_host_sme(ctx, frame, len") != NULL &&
		      mg && strstr(mg, "hi5622_mgmt_tx_eapol_host_sme") != NULL &&
		      mg && strstr(mg, "hp.ctl_fill = 1u;") != NULL &&
		      mg && strstr(mg, "himg_build_hcc_mgmt_tx_data(wire, sizeof(wire), &wire_len, &hp)") != NULL &&
		      mg && strstr(mg, "mgmt_state.eapol_retries++;") != NULL &&
		      mg && strstr(mg, "if (committed) {") != NULL &&
		      mg && strstr(mg, "mgmt_eapol: posts=%u ok=%u committed=%u fail=%u retries=%u body_bad=%u") != NULL);
	}
	/* ---- A118-fix23: the WPA2 accepted line's radiated msg1 went through the DP
	 * path queued on the STATION's firmware user (attempt7 user=2); the host-SME
	 * class-5 mirror used user 0 (0x0fff, no user context) and the MAC does not
	 * emit DATA-class frames without it.  Attach the bound station user to the
	 * unprotected unicast EAPOL mirrors and to the mgmt-path EAPOL carrier. */
	/* A118-fix23 tried attaching the station firmware user to both EAPOL
	 * carriers; the post-level comparison showed user=AID only in the SILENT
	 * boots, so fix24 REVERTED it to user=0 (0x0fff, the fix17/fix21d carrier
	 * that radiated in rounds 405/407/409) while keeping the user decider. */
	check("A118-fix23/24 station-user decider kept, carriers reverted to user=0",
	      dt && strstr(dt, "A118-fix24 (controlled revert of fix23)") != NULL &&
	      dt && strstr(dt, "hi5622_mgmt_tx_eapol_host_sme(ctx, frame, len, 0u)") != NULL &&
	      dt && strstr(dt, "dec.protect &&") != NULL &&
	      mg && strstr(mg, "A118-fix24 (controlled revert of fix23)") != NULL &&
	      mg && strstr(mg, "hp.user_id = user_id;") != NULL &&
	      mg && strstr(mg, "mgmt_state.eapol_last_user = user_id;") != NULL &&
	      mg && strstr(mg, "body_bad=%u user=%u") != NULL);
	/* ---- A118-fix26 guards: (A) bounded start_ap G18 ap_cfg retry (max 2
	 * explicit retransmissions, counters exposed); (B) the compact txclass
	 * boot-class deciders (the direct-eapol deciders are identical between
	 * radiating and silent boots). */
	check("A118-fix26 bounded start_ap G18 retry + txclass boot-class deciders",
	      sc && strstr(sc, "A118-fix26: bounded G18 ap_cfg retry deciders") != NULL &&
	      sc && strstr(sc, "for (rtry = 0u; rtry < 2u; rtry++)") != NULL &&
	      sc && strstr(sc, "hi5622_scan_g18_retries++") != NULL &&
	      sc && strstr(sc, "hi5622_scan_g18_last_rc = rrc") != NULL &&
	      sc && strstr(sc, "start_ap G18 retry %u/2") != NULL &&
	      dt && strstr(dt, "A118-fix26: compact boot-class deciders") != NULL &&
	      dt && strstr(dt, "txclass: prb=%u ring=%u/%u done=%u ev=%u prio=%u g18r=%u g18rc=%d") != NULL &&
	      dt && strstr(dt, "hi5622_scan_g18_retries_get()") != NULL);
	/* ---- A118-fix27 guards: bounded DELIVERY DUPLICATION of the host-SME mgmt
	 * frames that decide a first association (auth resp 0x0b, assoc resp
	 * 0x00/0x01/0x10) - up to 2 extra committed-safe posts of the same wire
	 * copy/seq, host-SME + subtype gated, no re-commit after A115 committed. */
	check("A118-fix27 bounded host-SME mgmt delivery duplication (2/frame, gated, deciders)",
	      mg && strstr(mg, "A118-fix27: bounded DELIVERY DUPLICATION") != NULL &&
	      mg && strstr(mg, "for (dup = 0u; dup < 2u; dup++)") != NULL &&
	      mg && strstr(mg, "hap_mlme_host_sme(hi5622_ap_mlme)") != NULL &&
	      mg && strstr(mg, "mgmt_state.mgmt_dup_posts++") != NULL &&
	      mg && strstr(mg, "mgmt_state.mgmt_dup_skip++") != NULL &&
	      mg && strstr(mg, "mgmt_state.mgmt_dup_fail++") != NULL &&
	      mg && strstr(mg, "\"mgmt_tx_dup\"") != NULL &&
	      mg && strstr(mg, "host-SME mgmt delivery duplication subtype=0x%02x") != NULL &&
	      mg && strstr(mg, "mgmt_dup: posts=%u skip=%u fail=%u") != NULL);
	/* ---- A118-fix28 guards: CLASS A MAC-arm detection in start_ap - when the
	 * beaconvar2g band-0 green_ap step did not run (B5/+0x64 counter 0,
	 * state[1]!=2) the driver posts the stock key-0x0242 sync-start arm
	 * ONCE (bounded, fail-closed, verified by a re-read). */
	check("A118-fix28 CLASS A green_ap MAC arm (once per start_ap, bounded, fail-closed, deciders)",
	      sc && strstr(sc, "A118-fix28 (round419 CLASS A)") != NULL &&
	      sc && strstr(sc, "hi5622_scan_green_ap_class_a_arm") != NULL &&
	      sc && strstr(sc, "hi5622_scan_green_ap_posts++") != NULL &&
	      sc && strstr(sc, "green_ap CLASS A arm posted ONCE") != NULL &&
	      sc && strstr(sc, "bounded once/fail-closed") != NULL &&
	      sc && strstr(sc, "gst.counter != 0u") != NULL &&
	      sc && strstr(sc, "return -EALREADY;") != NULL &&
	      dt && strstr(dt, "A118-fix28: CLASS A green_ap MAC-arm deciders") != NULL &&
	      dt && strstr(dt, "gap=%u gaprc=%d gapv=%u") != NULL);
	/* ---- A118-fix30 guards: the CLASS A arm gate can refuse early with
	 * -EAGAIN/-ENODATA (band object/VAP not valid yet) on the dud boots;
	 * attempts are bounded to 2 per start_ap (early attempt + settled-point
	 * retry) and the point is recorded (gapa decider + gate-refusal log). */
	check("A118-fix30 bounded CLASS A arm retry (2 attempts/start_ap, gate-refusal decider)",
	      sc && strstr(sc, "A118-fix30: bounded attempts (max 2 per start_ap)") != NULL &&
	      sc && strstr(sc, "hi5622_scan_green_ap_attempts++") != NULL &&
	      sc && strstr(sc, "hi5622_scan_green_ap_attempts < 2u") != NULL &&
	      sc && strstr(sc, "green_ap CLASS A arm attempt %u: gate not ready") != NULL &&
	      sc && strstr(sc, "A118-fix30: FIRST bounded CLASS A arm attempt") != NULL &&
	      sc && strstr(sc, "A118-fix28/30: CLASS A MAC-arm detection") != NULL &&
	      dt && strstr(dt, "gapa=%u") != NULL &&
	      dt && strstr(dt, "hi5622_scan_green_ap_attempts_get()") != NULL);
	/* ---- A118-fix32 guards: the EAPOL msg1/msg3 data-class carrier radiates
	 * boot-dependently although the post deciders are identical; the bounded
	 * extra-transmission budget is 12/fire and the direct post now samples the
	 * DATA-class TX state (bound-user DP ring rptr/wptr, TX-done, 0x01F3) into
	 * the direct-eapol row (e2e{...}) for radiating-vs-silent separation. */
	check("A118-fix32 12/fire bounded EAPOL re-post budget + e2e DATA-class TX-state deciders",
	      dt && strstr(dt, "A118-fix32: the EAPOL msg1/msg3 data-class carrier") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.post_ring_rptr = d->ub[1].last_rptr;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.post_done = d->completed;") != NULL &&
	      dth && strstr(dth, "post_ring_rptr") != NULL &&
	      hd && strstr(hd, "e2e{ring=%u/%u done=%u ev=%u}") != NULL);
	/* ---- A118-fix33 guards: READ-ONLY MAC DATA-class emission-gate sample
	 * (boot-class blocker instrumentation) - mctx+0x0C gate word, G12 byte,
	 * bandobj+0x14D0 ARM state/counter sampled at the direct post and exposed
	 * in the direct-eapol row mac{...}; no writes, no polling. */
	check("A118-fix33 read-only MAC emission-gate sample at the direct post",
	      sc && strstr(sc, "A118-fix33: READ-ONLY MAC DATA-class emission-gate sample") != NULL &&
	      sc && strstr(sc, "hi5622_scan_gate_sample") != NULL &&
	      sc && strstr(sc, "out->gate_c = hi5622_fw_ram_read(ctx, mctx + 0x0cu);") != NULL &&
	      dt && strstr(dt, "A118-fix33: read-only MAC emission-gate snapshot") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.gate_arm = g.arm;") != NULL &&
	      dth && strstr(dth, "gate_c") != NULL &&
	      hd && strstr(hd, "mac{arm=%u g12=%u gate=0x%08x cnt=%u}") != NULL);
	/* ---- A118-fix34 guards: READ-ONLY downstream MAC/DDM emission-gate
	 * sampler (the fix33 bandobj/mctx gate is NOT the silent-boot
	 * discriminator - silent boots show arm=2 g12=1 armed - so sample the
	 * next layer: perlink/publish, per-band scheduler stats, MAC ring
	 * consumer/producer + drained, AC0 dfd/node status, DP cell).  One
	 * read-only snapshot per committed direct post. */
	check("A118-fix34 read-only downstream mac2 sampler (A110/A111 words, one sample per direct post)",
	      dt && strstr(dt, "A118-fix34: READ-ONLY downstream MAC/DDM emission-gate sample") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_sch0 = hi5622_fw_ram_read(ctx, saddr);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_drn =") != NULL &&
	      dt && strstr(dt, "hdtx_gate2_sample(d);") != NULL &&
	      dt && strstr(dt, "data-tx mac2: per=0x%08x pub=0x%08x sch=0x%08x/0x%02x cons/prod=%u/%u drn=%u dfd=%u st=0x%08x db=0x%08x n33=%u m1=0x%08x m2=0x%08x") != NULL);
	/* ---- A118-fix36 guards: READ-ONLY scheduler-submit gate classification at
	 * the committed direct post (fix35 cases 1 vs 2): vap+0xDF0/0xDF1 enable/
	 * count (id 0x23), per-(uid,TID) pending bytes + per-TID validity + class
	 * selector + direct flag as the host-visible proxy for the HAL request gate
	 * (*(u16*)(req+0x22) & 0x3f80); own "data-tx gate2:" short line. */
	check("A118-fix36 read-only scheduler-submit gate classification (gate2 line)",
	      dt && strstr(dt, "A118-fix36: scheduler-submit gate classification") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_en = vw & 0xffu;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_val =") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_df = hi5622_fw_ram_read(ctx, 0x1A8478u);") != NULL &&
	      dt && strstr(dt, "data-tx gate2: en=%u cnt=%u vw=0x%08x mctx=0x%08x vap=0x%08x") != NULL);
	/* ---- A118-fix36b guards: emit the short read-only instrumentation lines
	 * FIRST (the round427 capture lost gate2 to the long explanatory
	 * suffixes), and add the LAST-SCHED snapshot at the msg1/TX-done point. */
	check("A118-fix36b gate2/schedlast emitted first + last-sched snapshot",
	      dt && strstr(dt, "A118-fix36b/c: the short read-only instrumentation lines go FIRST") != NULL &&
	      dt && strstr(dt, "data-tx schedlast: n=%u sch=0x%08x/0x%02x cons/prod=%u/%u drn=%u dfd=%u m1=0x%08x m2=0x%08x ev=%u ms=%u diff=0x%x fin=%u") != NULL &&
	      dt && strstr(dt, "A118-fix36b: second read-only scheduler snapshot") != NULL &&
	      dt && strstr(dt, "hdtx_schedlast_sample(d);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2s_n++;") != NULL);
	/* ---- A118-fix36c guards: the gate2 VAP path is fixed to the tx_kick CA
	 * (0x0015D7F8) with raw mctx/vap evidence, and the last-sched snapshot is
	 * refreshed ONCE on a later status read (>=100 ms) with a direct-vs-late
	 * difference mask.  Read-only, bounded. */
	check("A118-fix36c gate2 vapsched CA + late last-sched refresh with diff mask",
	      dt && strstr(dt, "A118-fix36c: the scheduler's schedule enable/count word lives at") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015D7F8u)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2_vw = vw;") != NULL &&
	      dt && strstr(dt, "A118-fix36c: ONE bounded late refresh") != NULL &&
	      dt && strstr(dt, "hdtx_schedlast_late_refresh(d);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.g2s_diff = diff;") != NULL);
	/* ---- A118-fix37 guards (approved CASE-2 behavior fix): publish-first
	 * ordering for the direct EAPOL posting window - one per-TID0 validity
	 * re-post (existing cfg 0x322 frame family) BEFORE one g0 id 0x22 trigger,
	 * then the read-only val/cls sample and the ord trace.  Bounded: one
	 * validity post + one trigger per committed direct EAPOL post. */
	check("A118-fix37 publish-first ordering (0x322 validity re-post before one id 0x22 trigger) + ord deciders",
	      am && strstr(am, "A118-fix37 (approved CASE-2 behavior fix, option A publish-first)") != NULL &&
	      am && strstr(am, "hi5622_ap_mlme_republish_valid_0x322") != NULL &&
	      am && strstr(am, "H2D_ALG_CFG_VALID, body, H2D_ALG_BODY_LEN") != NULL &&
	      dt && strstr(dt, "A118-fix37/37b (approved CASE-2 fix, option A: PUBLISH-FIRST ORDERING)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_pub++;") != NULL &&
	      dt && strstr(dt, "h2d_post_tx_sched_notify(ctx);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_trig_after_pub++;") != NULL &&
	      dt && strstr(dt, "data-tx ord: pub_before=%u trig=%u trig_after_pub=%u val_at_trig=0x%02x cls_at_trig=0x%02x") != NULL);
	/* ---- A118-fix37b guards: the approved publish-first ordering is wired to
	 * the MGMT-PATH EAPOL carrier too (it is the carrier that posts host-SME
	 * msg1 - round430 evidence), with entry counters (ord_seen/mirror/mgmt) and
	 * a (user, seq_ctrl) dedupe so the id 0x22 trigger stays bounded once per
	 * committed frame. */
	check("A118-fix37b ord wired to mgmt-path carrier + dedupe/carrier counters",
	      dt && strstr(dt, "A118-fix37b: callable from BOTH carriers") != NULL &&
	      dt && strstr(dt, "void hi5622_data_tx_ord_publish_trigger(struct hi5622_pci *ctx, u16 user,") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_seen_mgmt++") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_dedup++") != NULL &&
	      dt && strstr(dt, "seen=%u seen_m=%u seen_g=%u dedup=%u") != NULL &&
	      mg && strstr(mg, "A118-fix37b: the MGMT-PATH carrier is the one that actually posts msg1") != NULL &&
	      mg && strstr(mg, "hi5622_data_tx_ord_publish_trigger(ctx, user_id,") != NULL);
	/* ---- A118-fix37c guards: the two carriers pass DIFFERENT user values
	 * (mirror = AID, mgmt carrier = 0 by fix24), so the ordering dedupe key is
	 * carrier-independent: (seq_ctrl, frame_key) with frame_key packing the
	 * 802.11 fc bytes + MPDU length, identical at both call sites.  Audited B1
	 * fix: the ordering must run exactly ONCE per committed MPDU. */
	check("A118-fix37c carrier-independent dedupe key (seq_ctrl + frame_key)",
	      dt && strstr(dt, "A118-fix37c dedupe: the two carriers pass DIFFERENT user values") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_last_key == frame_key") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.ord_last_key = frame_key;") != NULL &&
	      dt && strstr(dt, "((u32)snap[0] << 16)") != NULL &&
	      mg && strstr(mg, "((u32)mpdu[0] << 16)") != NULL);
	/* ---- A118-fix39 guards (fix38 Test A): READ-ONLY in-window class-5 carrier
	 * sampler - D1 anchor 0x0015D860 + data tail 0x0015D800 + qual gate, D2
	 * node +0x33/+0x28/+0x2C, D3 class-ring cons/prod/doorbell/status/drained,
	 * D4 per-AC dfd, D6 txdone/kick/ctl class.  Sampled at each committed direct
	 * EAPOL post + on the bounded late refresh; no writes, no polling loops. */
	check("A118-fix39 read-only in-window class-5 carrier sampler (cls5 deciders)",
	      dt && strstr(dt, "A118-fix39 (fix38 Test A): READ-ONLY class-5 carrier sampler") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_sample(ctx, d, wire, (u16)len);") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_sample(d->c->ctx, d, NULL, 0u);") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015D860u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015D800u)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_qual = 1u;") != NULL &&
	      dt && strstr(dt, "data-tx cls5: node=0x%08x head=0x%08x tailp=0x%08x dt=0x%08x") != NULL);
	/* ---- A118-fix39b guards (audit B1): the class-5 ANCHOR is firmware RAM
	 * (0x0015D860: head/tail via hi5622_fw_ram_read); the node pointer is a
	 * PKTRAM CA (0x01000000..0x011DFFFF) read via hi5622_reg_read_ca, exactly
	 * like the proven A59 sampler hap_mgmt_desc_sample().  Undecodable anchors
	 * now mark dec=0 / nd++ instead of silently zero-filling. */
	check("A118-fix39b fw-RAM anchor + PKTRAM node decode with dec/nd marker",
	      dt && strstr(dt, "A118-fix39b, audit B1") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015D864u)") != NULL &&
	      dt && strstr(dt, "if (t >= 0x01000000u && t <= 0x011DFFFFu)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_dec = 1u;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_nd++;") != NULL &&
	      dt && strstr(dt, "qual=%u dec=%u nd=%u drn=%u") != NULL);
	/* ---- A118-fix39c guards (round435 audit NO-GO B2/B3): the class-5 line is
	 * emitted FIRST (before gate2/schedlast/ord), and the sampling contract is
	 * literal - the sampler is called ONLY once per committed direct EAPOL post
	 * (wire != NULL, np++) and once on the bounded late-refresh path (wire ==
	 * NULL, nl++); n = np + nl is exposed for verification. */
	check("A118-fix39c cls5 emitted first + literal sampling contract (np/nl)",
	      dt && strstr(dt, "A118-fix39c: the class-5 carrier line is emitted FIRST") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_np++") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_nl++") != NULL &&
	      dt && strstr(dt, "n=%u np=%u nl=%u") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_sample(ctx, d, wire, (u16)len);") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_sample(d->c->ctx, d, NULL, 0u);") != NULL);
	/* ---- A118-fix39d guards: the data tail u32[0x0015D800] is ALSO a node
	 * pointer candidate (round436: dt=0x0101cf48 in PKTRAM CA range); the node
	 * decode tries dt -> tailp -> head (PKTRAM CA 0x01000000..0x011DFFFF) and
	 * exposes cand (0=none,1=dt,2=tailp,3=head) for unambiguous classification.
	 * Read-only, A59-matched addressing. */
	check("A118-fix39d dt node candidate + cand marker (A59-matched addressing)",
	      dt && strstr(dt, "A118-fix39d: the data tail u32[0x0015D800] is ALSO a node-pointer") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_cand = 1u;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_cand = 2u;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_cand = 3u;") != NULL &&
	      dt && strstr(dt, "cand=%u") != NULL);
	/* ---- A118-fix39e guards (round437 audit B1): the cand=1 (dt) candidate is
	 * the selected node and must be decoded - the node != datalast guard now
	 * only excludes the data-tail for the tailp/head fallbacks (cand 2/3).
	 * For cand=1 the qual gate still requires node != dt (qual stays 0 by
	 * design) but dec=1 and the D2 markers are reported for Test A. */
	check("A118-fix39e cand=1 dt node decoded (audit B1 guard fix)",
	      dt && strstr(dt, "A118-fix39e (round437 audit B1)") != NULL &&
	      dt && strstr(dt, "node != datalast || hdtx_mirror.c5_cand == 1u") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.c5_dec = 1u;") != NULL);
	/* ---- A118-fix39f guards (round438 audit B1): cand=1 (node == dt) is NEVER
	 * qual=1 - the qualification gate is only meaningful for the tailp/head
	 * fallbacks (cand 2/3), matching the documented Test-A semantics. */
	check("A118-fix39f cand=1 always qual=0 (qual gate excludes dt candidate)",
	      dt && strstr(dt, "A118-fix39f (round438 audit B1)") != NULL &&
	      dt && strstr(dt, "if (hdtx_mirror.c5_cand != 1u &&") != NULL);
	/* ---- A118-fix40 guards: P2 desc decode - raw descriptor-builder words for
	 * the decoded node (0x00/0x04/0x08/0x10/0x1C/0x40 + f28/f2c) plus a bounded
	 * ONE-STEP class-5 ring walk (anchor 0x0015D860 head/tail via fw_ram_read,
	 * node via PKTRAM CA) so P2 (MAC processed/rejected) vs P3 (never processed)
	 * vs P4 (host ring) is decidable.  Read-only; np/nl contract kept. */
	check("A118-fix40 P2 desc decode + bounded class-5 ring walk (cls5d line)",
	      dt && strstr(dt, "A118-fix40: P2 desc decode - raw descriptor-builder words") != NULL &&
	      dt && strstr(dt, "A118-fix40: bounded ONE-STEP class-5 ring walk") != NULL &&
	      dt && strstr(dt, "data-tx cls5d: w00=0x%08x w04=0x%08x w08=0x%08x w10=0x%08x w1c=0x%08x w40=0x%08x") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.d5_ran = hi5622_fw_ram_read(ctx, 0x0015D860u);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.d5_rw = 1u;") != NULL);
	/* ---- A118-fix41 guards (L3 bounded class experiment, PARAM-GATED DEFAULT
	 * OFF): CLS5_MGMT_CLASS=0 / CLS5_MGMT_CLS=0 are zero-initialised (default
	 * inert - wire byte-identical), and only when enabled does the fix22
	 * mgmt-path EAPOL carrier override the A27 fill class bytes ctl[4]=0x01 /
	 * ctl[5]=CLS5_MGMT_CLS with the EAPOL DATA bytes intact.  The read-only
	 * cls5p deciders expose the class-5 submit-path/ring words. */
	check("A118-fix41 L3 default-off class experiment + cls5p deciders",
	      mg && strstr(mg, "module_param_named(CLS5_MGMT_CLASS, hi5622_cls5_mgmt_class, uint, 0644);") != NULL &&
	      mg && strstr(mg, "module_param_named(CLS5_MGMT_CLS, hi5622_cls5_mgmt_cls, uint, 0644);") != NULL &&
	      mg && strstr(mg, "if (hi5622_cls5_mgmt_class) {") != NULL &&
	      mg && strstr(mg, "mgmt_state.cls5_applied++;") != NULL &&
	      mg && strstr(mg, "wire[HIMG_HCC_HDR_LEN + HIMG_CTL_FRAME_CLASS] =") != NULL &&
	      mg && strstr(mg, "cls5=%u/%u") != NULL &&
	      dt && strstr(dt, "A118-fix41: class-5 direct ring submit-path deciders") != NULL &&
	      dt && strstr(dt, "data-tx cls5p: ctrl=0x%08x/0x%08x/0x%08x/0x%08x/0x%08x anchor=0x%08x/0x%08x/0x%08x") != NULL &&
	      dt && strstr(dt, "hi5622_mgmt_cls5_counts(&posts, &applied);") != NULL);
	/* ---- A118-fix42 guards: READ-ONLY firmware->host mgmt delivery classifier -
	 * per-frame delivery counters (seen/auth/ok/drop/count-only) next to the
	 * g1-id13 census (id13/a30/p191) and the cached RX mgmt filter state
	 * programmed at AP start; emitted FIRST on a short mgmt_del: line.  This
	 * is the boot-to-boot auth(0x0b) delivery variability decider. */
	check("A118-fix42 mgmt_del delivery classifier line (read-only)",
	      mg && strstr(mg, "A118-fix42: firmware->host mgmt delivery census") != NULL &&
	      mg && strstr(mg, "mgmt_state.del_seen++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.del_auth++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.del_ok++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.del_drop++;") != NULL &&
	      mg && strstr(mg, "mgmt_state.del_count_only++;") != NULL &&
	      mg && strstr(mg, "mgmt_del: seen=%u ok=%u drop=%u cntonly=%u auth=%u rx_ev=%u id13=%u a30=%u p191=%u") != NULL);
	/* ---- A118-fix43 guards: capture the ACTUAL submitted mgmt-carrier ctl
	 * bytes (host-buffer copy) after the L3 override - the cls5p ctl= fields
	 * sample the class-5 MIRROR wire, never this carrier's wire, which is why
	 * round442 read ctl[5]=0x00 despite CLS5_MGMT_CLS=1.  Read-only. */
	check("A118-fix43 actual mgmt-carrier ctl capture (fix-staleness decider)",
	      mg && strstr(mg, "A118-fix43: capture the ACTUAL submitted ctl bytes") != NULL &&
	      mg && strstr(mg, "mgmt_state.cls5_ctl4 = wire[HIMG_HCC_HDR_LEN + HIMG_CTL_TYPE_CLASS];") != NULL &&
	      mg && strstr(mg, "mgmt_state.cls5_ctl5 = wire[HIMG_HCC_HDR_LEN + HIMG_CTL_FRAME_CLASS];") != NULL &&
	      mg && strstr(mg, "ctl=%02x/%02x/%02x ap_posts=%u ap_applied=%u") != NULL);
	/* ---- A118-fix44 guards (L3', owner approval D258): behind the existing
	 * default-OFF CLS5_MGMT_CLASS flag, a committed msg1 post ALSO runs the
	 * EXISTING class-5 DIRECT carrier mirror post once (bounded, seq/key
	 * deduped, committed-safe A115, existing frame family only); default 0 =
	 * byte-identical to fix43.  cls5_rp counters exposed on mgmt_del. */
	check("A118-fix44 L3' bounded class-5 direct re-post (default-off)",
	      mg && strstr(mg, "A118-fix44 (L3', owner approval D258)") != NULL &&
	      mg && strstr(mg, "hi5622_data_tx_cls5_repost(ctx, mpdu, len);") != NULL &&
	      mg && strstr(mg, "if (hi5622_cls5_mgmt_class && (!last || committed) && len >= 24u)") != NULL &&
	      mg && strstr(mg, "cls5_rp=%u/%u/%u/%u") != NULL &&
	      dt && strstr(dt, "int hi5622_data_tx_cls5_repost(struct hi5622_pci *ctx, const u8 *mpdu,") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_rp++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_rp_dedup++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror_post_one(d);") != NULL);
	/* ---- A118-fix45 guards (round444 audit B1): during the L3' class-5
	 * DIRECT re-post, hdtx_mirror_post_one() must NOT re-enter the fix22 mgmt
	 * carrier (no duplicate msg1 post, no recursion) - the hdtx_cls5_repost_active
	 * guard makes the re-post a class5-only emission.  One committed msg1 =>
	 * exactly one outer mgmt post + one class-5 re-post; cls5_rp=1/1/0/0. */
	check("A118-fix45 class5-only re-post guard (audit B1 recursion fix)",
	      dt && strstr(dt, "A118-fix45 (round444 audit B1)") != NULL &&
	      dt && strstr(dt, "static bool hdtx_cls5_repost_active;") != NULL &&
	      dt && strstr(dt, "if (!hdtx_cls5_repost_active && is_uni_eapol && hi5622_ap_mlme &&") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_repost_active = true;") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_repost_active = false;") != NULL);
	/* ---- A118-fix46 guards (L2, owner approval D259): NEW default-OFF param
	 * WEDGE_RECOVER gates ONE bounded one-shot cfg 0x0516 wedge recovery when
	 * the read-only cls5 sample shows the A112 signature (dfd==2 && rw==0)
	 * after a committed msg1 + L3' re-post.  Existing 0x0516 family only, one
	 * attempt per boot (latch), committed-safe A115, no new register addresses;
	 * deciders wedge=armed/ran/ok/fail + dfdb/dfda on the cls5p line. */
	check("A118-fix46 L2 one-shot WEDGE_RECOVER (default-off, latch, signature-gated)",
	      dt && strstr(dt, "module_param_named(WEDGE_RECOVER, hi5622_l2_wedge_recover, int, 0644);") != NULL &&
	      dt && strstr(dt, "A118-fix46 (L2, OWNER-APPROVED D259)") != NULL &&
	      dt && strstr(dt, "if (!hi5622_l2_wedge_recover || hdtx_mirror.l2_done)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.l2_done = 1u;") != NULL &&
	      dt && strstr(dt, "if (!hi5622_wedge_when && hdtx_mirror.g2_dfd == 2u &&") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.d5_rw == 0u") != NULL &&
	      dt && strstr(dt, "h2d_build_cfg_0516(pf, 0u, 0u, 0u, &herr)") != NULL &&
	      dt && strstr(dt, "wedge=%u/%u/%u/%u dfdb=%u dfda=%u") != NULL);
	/* ---- A118-fix47 guards (round446 audit B1): the deliberate L3' class-5
	 * re-post must bypass the normal 40 ms mirror dedup (the outer post_one
	 * already latched the same MPDU hash) via a scoped hdtx_repost_bypass_dedup
	 * flag; ok/fail counters are honest (post_ok advanced, dup not); the
	 * cls5/cls5d + gate2 samples are refreshed AFTER the re-post and BEFORE
	 * the L2 signature check.  Defaults 0 stay byte-identical. */
	check("A118-fix47 scoped dedup bypass + post-repost sampling (audit B1)",
	      dt && strstr(dt, "A118-fix47 (round446 audit B1)") != NULL &&
	      dt && strstr(dt, "static bool hdtx_repost_bypass_dedup;") != NULL &&
	      dt && strstr(dt, "if (!hdtx_repost_bypass_dedup &&") != NULL &&
	      dt && strstr(dt, "hdtx_repost_bypass_dedup = true;") != NULL &&
	      dt && strstr(dt, "hdtx_repost_bypass_dedup = false;") != NULL &&
	      dt && strstr(dt, "if (hdtx_mirror.post_ok > post_ok0 && hdtx_mirror.dup == dup0)") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_sample(ctx, d, NULL, 0u);") != NULL);
	/* ---- A118-fix48 guards (D261): NEW default-OFF WEDGE_WHEN selector
	 * (0 = fix46/47 post-repost ordering; 1 = PRE-DRAIN before the first msg1
	 * class-5 re-post), same one-shot 0x0516 family, SHARED l2_done latch
	 * (still max ONE recovery per boot), l2_wh decider exposed on cls5p. */
	check("A118-fix48 WEDGE_WHEN pre-drain selector (shared one-shot latch)",
	      dt && strstr(dt, "module_param_named(WEDGE_WHEN, hi5622_wedge_when, int, 0644);") != NULL &&
	      dt && strstr(dt, "A118-fix48 (OWNER-APPROVED D261, default-off selector)") != NULL &&
	      dt && strstr(dt, "if (hi5622_wedge_when && hi5622_l2_wedge_recover &&") != NULL &&
	      dt && strstr(dt, "if (!hi5622_wedge_when && hdtx_mirror.g2_dfd == 2u &&") != NULL &&
	      dt && strstr(dt, "wh=%u") != NULL);
	/* ---- A118-fix49 guards (round448 audit B1/B2): the timing decider is set
	 * UNCONDITIONALLY to the selected WEDGE_WHEN at the L3' entry (independent
	 * of arming); the pre-drain gate uses a FRESH bounded read-only early dfd
	 * sample (hdtx_read_dfd_early) taken before the first msg1 class-5 re-post;
	 * the recovery's dfdb is also the fresh sample.  Shared latch/0x0516 family
	 * unchanged. */
	check("A118-fix49 unconditional wh + fresh early dfd sample (audit B1/B2)",
	      dt && strstr(dt, "A118-fix49 (audit B1): the timing decider is the SELECTED timing") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.l2_wh = (u32)(hi5622_wedge_when ? 1u : 0u);") != NULL &&
	      dt && strstr(dt, "static u32 hdtx_read_dfd_early(struct hi5622_pci *ctx)") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.l2_dfd_early = hdtx_read_dfd_early(ctx);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.l2_dfd_early == 2u") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.l2_dfd_before = hdtx_read_dfd_early(ctx);") != NULL &&
	      dt && strstr(dt, "dfde=%u") != NULL);
	/* ---- A118-fix50 guards: READ-ONLY class-5 submit-chain stop deciders -
	 * bounded PAIRED pre/post samples of the class-5 ring ctrl literal
	 * 0x001750C8 words, anchor 0x0015D860/+4, class-ring doorbell/status and
	 * 0x01F3 count around the L3' mirror re-post, plus the mirror post_ok
	 * delta; no writes/loops, one read set per sample. */
	check("A118-fix50 class-5 submit-chain stop deciders (cls5q pre/post)",
	      dt && strstr(dt, "A118-fix50 (READ-ONLY): bounded class-5 submit-chain stop sampler") != NULL &&
	      dt && strstr(dt, "hdtx_cls5q_sample(ctx, 0u);") != NULL &&
	      dt && strstr(dt, "hdtx_cls5q_sample(ctx, 1u);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.q_pok += hdtx_mirror.post_ok - post_ok0;") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x001750C8u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015D860u)") != NULL &&
	      dt && strstr(dt, "data-tx cls5q: n=%u pok=%u ev=%u/%u ctlpre=0x%08x/0x%08x/0x%08x/0x%08x/0x%08x") != NULL);
	/* ---- A118-fix51 guards: READ-ONLY cls5h line captures the EXACT posted H2D
	 * header/ctl words of the mirror direct post (family/id at wire[4..7],
	 * ctl[4]/[5]/[7]) so the g0-id6 class selector is provable from box-out. */
	check("A118-fix51 cls5h actual H2D header/ctl capture (read-only)",
	      dt && strstr(dt, "A118-fix51: exact H2D header/ctl words of the MIRROR direct post") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_w4 = (u32)wire[4]") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_ctl7 = c0[7u];") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_rc = rc;") != NULL &&
	      dt && strstr(dt, "data-tx cls5h: n=%u nrp=%u nout=%u st=%u rp=%u len=%u w4=0x%08x") != NULL);
	/* ---- A118-fix52 guards (D264): NEW default-OFF param CLS5_CTL7 gates the V2
	 * test - host-stamp ctl[7]=0x50 on the deliberate L3' class-5 mirror re-post
	 * wire ONLY (scoped by hdtx_cls5_repost_active, requires CLS5_MGMT_CLASS);
	 * normal mirror posts / the mgmt carrier keep ctl[7]=0; one bounded frame per
	 * committed msg1, existing g0-id6 family, committed-safe A115. */
	check("A118-fix52 V2 ctl[7]=0x50 stamp scoped to the L3' re-post (default-off)",
	      dt && strstr(dt, "module_param_named(CLS5_CTL7, hi5622_cls5_ctl7, uint, 0644);") != NULL &&
	      dt && strstr(dt, "A118-fix52 (D264, V2 default-off)") != NULL &&
	      dt && strstr(dt, "if (hdtx_cls5_repost_active && hi5622_cls5_ctl7 &&") != NULL &&
	      dt && strstr(dt, "hi5622_mgmt_cls5_enabled())") != NULL &&
	      dt && strstr(dt, "ctl0[7u] = 0x50u;") != NULL &&
	      mg && strstr(mg, "int hi5622_mgmt_cls5_enabled(void)") != NULL);
	/* ---- A118-fix53 guards (round452 V2 evidence): the ctl[7]=0x50 stamp path
	 * is now counted/tagged (hh_st, hh_rp, hh_n_rp/hh_n_out) and the L3'
	 * re-post ctl bytes are kept in dedicated fields (rpctl) so a later normal
	 * post cannot hide the stamped sample; cls5h shows n/nrp/nout/st/rp +
	 * ctl + rpctl. */
	check("A118-fix53 cls5h stamp-path tag/counters + dedicated rpctl",
	      dt && strstr(dt, "A118-fix53: tag the sample with the path") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_st++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_n_rp++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_rp = hdtx_cls5_repost_active ? 1u : 0u;") != NULL &&
	      dt && strstr(dt, "rpctl=%02x/%02x/%02x") != NULL &&
	      dt && strstr(dt, "n=%u nrp=%u nout=%u st=%u rp=%u") != NULL);
	/* ---- A118-fix54 guards (V1 cadence): NEW default-OFF param
	 * CLS5_RP_DELAY_MS defers the L3' class-5 re-post to ONE bounded work item
	 * (payload copied, no lifetime race) after min(delay,20) ms as an
	 * independent g0-id6 invocation; 0 = fix53 inline path byte-identical.
	 * cls5h keeps st/nrp/rpctl and gains dfr=scheduled/run. */
	check("A118-fix54 V1 deferred class-5 re-post work item (default-off)",
	      dt && strstr(dt, "module_param_named(CLS5_RP_DELAY_MS, hi5622_cls5_rp_delay_ms, uint, 0644);") != NULL &&
	      dt && strstr(dt, "static void hdtx_cls5_rp_workfn(struct work_struct *work)") != NULL &&
	      dt && strstr(dt, "INIT_WORK(&d->cls5_rp_work, hdtx_cls5_rp_workfn);") != NULL &&
	      dt && strstr(dt, "cancel_work_sync(&d->cls5_rp_work);") != NULL &&
	      dt && strstr(dt, "if (hi5622_cls5_rp_delay_ms) {") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_rp_defer++;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_rp_defer_run++;") != NULL &&
	      dt && strstr(dt, "dfr=%u/%u") != NULL);
	/* ---- A118-fix55 guards (round454 audit B1): with CLS5_RP_DELAY_MS>0 the
	 * L3' re-post is NEVER run inline from the msg1 carrier - a new committed
	 * msg1 while the worker is busy is stored as ONE latest-wins follow-up
	 * (max 2 bounded passes per work item, no loops, no silent drops: follow
	 * counter).  Inline path only when the delay param is 0 (fix53 semantics). */
	check("A118-fix55 busy-path latest-wins (no inline re-post when deferred)",
	      dt && strstr(dt, "A118-fix54/55 V1 deferred path ONLY: NO inline re-post") != NULL &&
	      dt && strstr(dt, "if (hi5622_cls5_rp_delay_ms) {") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_rp_follow++;") != NULL &&
	      dt && strstr(dt, "for (pass = 0u; pass < 2u; pass++)") != NULL &&
	      dt && strstr(dt, "dfr=%u/%u/%u") != NULL);
	/* ---- A118-fix57 guards (D267, V5 route test): NEW default-1 param
	 * CLS5_CTL4 - when 0 the DELIBERATE L3' class-5 re-post clears
	 * ctl[4]=0x00 so the firmware g0-id6 handler takes the CA 0x60860 fallback
	 * -> class 5 -> queue manager CA 0xBFE54; normal posts + mgmt carrier keep
	 * the A27 fill ctl[4]=0x01.  Default 1 (and/or CLS5_MGMT_CLASS=0) is
	 * byte-identical to fix55. */
	check("A118-fix57 V5 ctl[4]=0 re-post route (default-1 inert)",
	      dt && strstr(dt, "int hi5622_cls5_ctl4 = 1;") != NULL &&
	      dt && strstr(dt, "module_param_named(CLS5_CTL4, hi5622_cls5_ctl4, uint, 0644);") != NULL &&
	      dt && strstr(dt, "if (hdtx_cls5_repost_active && !hi5622_cls5_ctl4)") != NULL &&
	      dt && strstr(dt, "ctl0[HIMG_CTL_TYPE_CLASS] = 0x00u;") != NULL &&
	      dt && strstr(dt, "A118-fix57/D267 V5 route test") != NULL);
	/* ---- A118-fix59 guards: READ-ONLY cls5qd fallback-route queue sampler -
	 * band object u32[mctx+0x4B8], per-class queue words bandobj+0xD78..0xD84,
	 * credit byte bandobj+0xE61, per-link window perlink+0x115 + staged desc
	 * perlink+0x40, 0x01F3 count; paired pre/post the L3' re-post; no writes. */
	check("A118-fix59 cls5qd fallback-route queue deciders (read-only)",
	      dt && strstr(dt, "A118-fix59 (READ-ONLY): class-5 fallback-route queue sampler") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, bandobj + 0xD78u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, bandobj + 0xE61u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, perlink + 0x115u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, perlink + 0x40u)") != NULL &&
	      dt && strstr(dt, "hdtx_cls5qd_sample(ctx, 0u);") != NULL &&
	      dt && strstr(dt, "hdtx_cls5qd_sample(ctx, 1u);") != NULL &&
	      dt && strstr(dt, "data-tx cls5qd: n=%u band=0x%08x q=0x%08x/0x%08x/0x%08x/0x%08x") != NULL);
	/* ---- A118-fix60 guards (D270 Option A): NEW default-0 CLS5_LANE selector -
	 * when 1 (and CLS5_MGMT_CLASS=1) the committed msg1 is re-posted through the
	 * PROVEN fix37c publish-first mgmt-class carrier (round437 radiation path),
	 * one bounded additional frame per committed msg1, existing carrier call
	 * only, committed-safe A115; cls5h tags the lane (ln=0 mirror / 1 carrier).
	 * Default 0 stays byte-identical to fix59. */
	check("A118-fix60 Option-A carrier lane (default-off, scoped)",
	      dt && strstr(dt, "int hi5622_cls5_lane;") != NULL &&
	      dt && strstr(dt, "module_param_named(CLS5_LANE, hi5622_cls5_lane, uint, 0644);") != NULL &&
	      dt && strstr(dt, "A118-fix60 (D270 Option A): OPTION A carrier lane") != NULL &&
	      dt && strstr(dt, "if (hi5622_cls5_lane) {") != NULL &&
	      dt && strstr(dt, "hi5622_mgmt_tx_eapol_host_sme(ctx, mpdu, len, 0u);") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.cls5_lane_posts++;") != NULL &&
	      dt && strstr(dt, "ln=%u") != NULL);
	/* ---- A118-fix61 guards (round458 audit B1): the CLS5_LANE carrier-lane call
	 * invokes the fix37c mgmt carrier whose fix44 post-commit hook re-enters the
	 * L3' lane entry; a file-scope lane-active guard makes the nested entry return
	 * immediately => exactly ONE bounded additional carrier frame per committed
	 * msg1, no recursion/loops.  Sticky hh_lane_sticky tag for the verdict. */
	check("A118-fix61 lane re-entry guard (one additional frame, no recursion)",
	      dt && strstr(dt, "static bool hdtx_cls5_lane_active;") != NULL &&
	      dt && strstr(dt, "A118-fix61 (round458 audit B1)") != NULL &&
	      dt && strstr(dt, "if (hdtx_cls5_lane_active)") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_lane_active = true;") != NULL &&
	      dt && strstr(dt, "hdtx_cls5_lane_active = false;") != NULL &&
	      dt && strstr(dt, "hdtx_mirror.hh_lane_sticky = 1u;") != NULL &&
	      dt && strstr(dt, "hls=%u") != NULL);
	/* ---- A118-fix62 guards (R1 re-arm, default-off): NEW param MGMT_REARM -
	 * ONE bounded per-boot re-arm of the RX mgmt filter through the SAME
	 * existing g0 id1 key 0x02EA path when the mgmt_del classifier reads
	 * fv=0/filt=0; rearm_done latch, counters attempts/ok/fail/done exposed on
	 * the mgmt_del line; default 0 = no behavior change. */
	check("A118-fix62 MGMT_REARM R1 one-shot filter re-arm (default-off)",
	      mg && strstr(mg, "static uint hi5622_mgmt_rearm;") != NULL &&
	      mg && strstr(mg, "module_param_named(MGMT_REARM, hi5622_mgmt_rearm, uint, 0644);") != NULL &&
	      mg && strstr(mg, "A118-fix62 (R1): bounded ONE-SHOT mgmt RX filter re-arm") != NULL &&
	      mg && strstr(mg, "if (!hi5622_mgmt_rearm || mgmt_state.rearm_done)") != NULL &&
	      mg && strstr(mg, "mgmt_state.rearm_done = 1u;") != NULL &&
	      mg && strstr(mg, "hi5622_mgmt_rearm_try(ctx);") != NULL &&
	      mg && strstr(mg, "rearm=%u/%u/%u/%u") != NULL);
	/* ---- A118-fix63 guards (round460 audit B1): the R1 re-arm post must be
	 * REACHABLE on the intended fv=0/filt=0 boot - the post condition requires
	 * only a usable cached bitmap (not filter_valid, which is false exactly when
	 * the re-arm is supposed to fire); healthy fv=1 boot keeps the early-out;
	 * one-shot latch/counters unchanged; default 0 inert. */
	check("A118-fix63 R1 re-arm post reachable on invalid-state boot",
	      mg && strstr(mg, "A118-fix63 (round460 audit B1)") != NULL &&
	      mg && strstr(mg, "if (!ctx || !hi5622_mgmt_filter || !mgmt_state.filter_last_bitmap) {") != NULL &&
	      mg && strstr(mg, "if (mgmt_state.filter_valid && mgmt_state.filter_last_bitmap)") != NULL &&
	      mg && strstr(mg, "mgmt_state.rearm_done = 1u;") != NULL);
	/* ---- A118-fix64 guards (D279): the R1 re-arm one-shot latch must not be
	 * consumed before the AP start sequence has cached the filter bitmap - an
	 * eligibility gate (AP ready && cached bitmap != 0) returns WITHOUT touching
	 * rearm_done/attempts; the healthy early-out stays after it. */
	check("A118-fix64 R1 re-arm eligibility gate (no latch before AP start cache)",
	      mg && strstr(mg, "A118-fix64 (D279): ELIGIBILITY GATE") != NULL &&
	      mg && strstr(mg, "if (!hi5622_data_tx_ap_ready || !mgmt_state.filter_last_bitmap)") != NULL &&
	      mg && strstr(mg, "if (mgmt_state.filter_valid && mgmt_state.filter_last_bitmap)") != NULL &&
	      mg && strstr(mg, "mgmt_state.rearm_done = 1u;") != NULL);
	/* ---- A118-fix65 guards (R3, default-off): NEW param MGMT_R3 - ONE bounded
	 * H2D mgmt-family liveness kick after AP start (himg_build_hcc_mgmt_tx +
	 * frame post, the keepalive family) plus a READ-ONLY A27 routing-state
	 * sample (perlink+0x115/+0x40, 0x01F3 count); r3_done latch, ap_ready gate,
	 * deciders r3=attempts/ok/fail/done w=w115/w40; default 0 inert. */
	check("A118-fix65 MGMT_R3 one-shot liveness kick + read-only A27 state",
	      mg && strstr(mg, "static uint hi5622_mgmt_r3;") != NULL &&
	      mg && strstr(mg, "module_param_named(MGMT_R3, hi5622_mgmt_r3, uint, 0644);") != NULL &&
	      mg && strstr(mg, "A118-fix65 (R3): ONE bounded H2D mgmt-family liveness kick") != NULL &&
	      mg && strstr(mg, "if (!hi5622_mgmt_r3 || mgmt_state.r3_done)") != NULL &&
	      mg && strstr(mg, "if (!hi5622_data_tx_ap_ready)") != NULL &&
	      mg && strstr(mg, "mgmt_state.r3_done = 1u;") != NULL &&
	      mg && strstr(mg, "hi5622_frame_post(ctx, wire, wire_len, \"mgmt_r3_kick\", NULL)") != NULL &&
	      mg && strstr(mg, "hi5622_fw_ram_read(ctx, perlink + 0x115u)") != NULL &&
	      mg && strstr(mg, "hi5622_mgmt_r3_try(ctx);") != NULL &&
	      mg && strstr(mg, "r3=%u/%u/%u/%u w=0x%02x/0x%08x") != NULL);
	/* ---- A118-fix68 guards (fix67b B1 read-only confirm): compact class-object
	 * line - existing verified mctx words only: pointer mctx, class TYPE at
	 * mctx+0x04, class STATE at mctx+0x0E (the fix67 FC 0xB0 forward-flag
	 * source); sampled once per status read; strictly read-only, params 121. */
	check("A118-fix68 class-object confirm read-only sampler (params unchanged)",
	      dt && strstr(dt, "A118-fix68 (READ-ONLY): bounded class-object confirm sampler") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, mctx + 0x04u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, mctx + 0x0Eu)") != NULL &&
	      dt && strstr(dt, "hdtx_mgmt_cls_sample(c->ctx);") != NULL &&
	      dt && strstr(dt, "data-tx mgmt_cls: p=0x%08x w04=0x%08x w0e=0x%08x n=%u") != NULL);
	/* ---- A118-fix70 guards (fix69 SPLIT-route confirm, READ-ONLY): compact
	 * split_confirm line - chip+0x501 authgate mirror CA 0x171329, band0
	 * lastauth band+0x1AC4.., band-VAP list u8[0x15CA1A], band counts
	 * band+0xCC5/+0xCCC/+0xCCD/+0xCCE; g1 item[20]/[21] NOT read (item-array
	 * base [U]) and shown as NA; sampled once per status read; params 121. */
	check("A118-fix70 SPLIT-route confirm line (read-only, verified sets)",
	      dt && strstr(dt, "A118-fix70 (READ-ONLY): bounded SPLIT-route confirm sampler") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x00171329u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, band + 0x1AC4u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x001758B0u)") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x0015CA1Au)") != NULL &&
	      dt && strstr(dt, "hdtx_split_confirm_sample(c->ctx);") != NULL &&
	      dt && strstr(dt, "data-tx split_confirm: chip501=0x%02x la=0x%08x/0x%08x/0x%08x vlist=%u") != NULL &&
	      dt && strstr(dt, "hi5622_fw_ram_read(ctx, 0x00171FC4u)") != NULL &&
	      dt && strstr(dt, "iarr + 20u * 16u + 8u") != NULL &&
	      dt && strstr(dt, "gbase <= 0x0217FFECu") != NULL &&
	      dt && strstr(dt, "iarr <= 0x0217FEA4u") != NULL &&
	      dt && strstr(dt, "A118-fix71b (audit B1)") != NULL &&
	      dt && strstr(dt, "A118-fix71b (audit B2)") != NULL &&
	      dt && strstr(dt, "g1=0x%08x i20=0x%08x i21=0x%08x n=%u") != NULL);
	check("no writes", strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(ky, "hi5622_fw_ram_write(") == NULL);
	free(dt); free(ky);
	printf("A68 CCMP-TX KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
