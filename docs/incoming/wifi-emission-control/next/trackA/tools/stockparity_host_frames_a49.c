// SPDX-License-Identifier: GPL-2.0
/* A41 host (device-free) verification of the A40 notify-shape/gate changes:
 * compiles the SAME portable sources the kernel module compiles
 * (h2d_send_logic.c + h2d_frames.c + hcc_core.c).  HOST-ONLY; no device. */
#include <stdio.h>
#include <string.h>

#include "h2d_frames.h"
#include "h2d_send_logic.h"
#include "hcc_core.h"

static int checks_total;
static int checks_fail;

static void check(const char *name, int cond)
{
	checks_total++;
	if (!cond) {
		checks_fail++;
		printf("FAIL: %s\n", name);
	}
}

static void dump(const char *tag, const u8 *p, size_t n)
{
	size_t i;

	printf("  %s = ", tag);
	for (i = 0; i < n; i++)
		printf("%02x", p[i]);
	printf("\n");
}

static int build(const enum h2d_msg msg, u8 *wire, u32 *total)
{
	struct h2d_frame f;
	enum h2d_err e = H2D_OK;

	return h2d_msg_build(msg, 0u, 0u, NULL, &f, wire, 256u, total, &e);
}


static void build_alg_wire(u16 key, const u8 mac[6], u8 *wire, u32 *total)
{
	u32 t = 12u + 12u + 16u + 4u;
	u32 i;

	memset(wire, 0, 256);
	wire[0] = 0u;		/* HCC group 0 */
	wire[1] = 0x01u;	/* alloc nibble 1, dst 0 */
	wire[2] = 0u;
	wire[3] = 0u;		/* hdr[3] = vap id 0 */
	wire[4] = (u8)(t & 0xffu);
	wire[5] = (u8)(t >> 8);
	wire[6] = 2u;		/* HCC id 2 */
	wire[7] = 0u;
	wire[8] = 0u;
	wire[9] = 0u;
	wire[10] = 0x5au;
	wire[11] = 0x5au;
	wire[12 + 8] = 0x01u;	/* internal type 0x0101 */
	wire[12 + 9] = 0x01u;
	wire[12 + 0x0a] = 16u;	/* body_len */
	wire[12 + 0x0b] = 0u;
	wire[12 + 12] = (u8)(key & 0xffu);
	wire[12 + 13] = (u8)(key >> 8);
	if (key == 0x0321u)
		memcpy(wire + 12 + 12 + 0x0a, mac, 6u);
	else
		wire[12 + 12 + 0x0a] = 1u;	/* selector class 1 */
	for (i = t - 4u; i < t; i++)
		wire[i] = 0xffu;
	*total = t;
}

int main(void)
{
	u8 wire[256];
	u32 total = 0, node_len = 0;
	u8 pad = 0;
	static const u8 swant[] = { 0x01, 0x01, 0x00, 0x00 };
	static const u8 want_direct[] = { 0x00, 0x00, 0x01, 0x00, 0x01, 0x00,
					  0x00, 0x00 };
	static const u8 want_vendor[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
					  0x00, 0x00 }; /* A101: stock-exact zero body */
	struct h2d_live live;

	/* switch frame (unchanged) */
	check("switch build", build(H2D_MSG_TX_SCHED_SWITCH, wire, &total) == 0);
	check("switch total 16", total == 16u);
	check("switch id 0x23", wire[6] == 0x23u && wire[7] == 0x00u);
	check("switch dst 0", wire[9] == 0u);
	check("switch payload", memcmp(wire + 12, swant, sizeof(swant)) == 0);
	dump("switch wire", wire, total);

	/* A39 direct-shape notify (used when CA 0x1A8478 == 1) */
	check("notify direct build",
	      build(H2D_MSG_TX_SCHED_NOTIFY, wire, &total) == 0);
	check("notify direct total 20", total == 20u);
	check("notify direct id 0x22", wire[6] == 0x22u && wire[7] == 0x00u);
	check("notify direct payload",
	      memcmp(wire + 12, want_direct, sizeof(want_direct)) == 0);
	dump("notify direct wire", wire, total);

	/* A40 vendor-parity notify (default shape) */
	check("notify vendor build",
	      build(H2D_MSG_TX_SCHED_NOTIFY_VENDOR, wire, &total) == 0);
	check("notify vendor total 20", total == 20u);
	check("notify vendor id 0x22", wire[6] == 0x22u && wire[7] == 0x00u &&
	      wire[3] == 0x01u && wire[2] == 0x00u); /* A101: stock FB=1 */
	check("notify vendor payload",
	      memcmp(wire + 12, want_vendor, sizeof(want_vendor)) == 0);
	check("notify vendor emit plan",
	      h2d_msg_emit_plan(H2D_MSG_TX_SCHED_NOTIFY_VENDOR, total,
				&node_len, &pad) == 0 &&
	      node_len == total && pad == 0u);
	dump("notify vendor wire", wire, total);

	/* dst != 0 refused */
	{
		struct h2d_frame f;
		enum h2d_err e = H2D_OK;

		check("notify vendor dst1 refused",
		      h2d_msg_build(H2D_MSG_TX_SCHED_NOTIFY_VENDOR, 1u, 0u,
				    NULL, &f, wire, sizeof(wire), &total,
				    &e) == -1);
	}

	/* gate matrix (A40: absolute cap 8, switch once) */
	memset(&live, 0, sizeof(live));
	live.armed = true;
	live.released = true;
	live.boot_latched = true;
	live.phase = HCC_PHASE_ACTIVE;
	live.ctx_created = true;
	live.txq_addr_sent = true;
	live.frames_sent = 3u;
	live.budget = 8u;
	check("gate switch ok", h2d_gate_check(&live, H2D_MSG_TX_SCHED_SWITCH) ==
				H2D_GATE_OK);
	check("gate notify direct ok",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY) == H2D_GATE_OK);
	check("gate notify vendor ok",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY_VENDOR) ==
	      H2D_GATE_OK);
	live.ctx_created = false;
	check("gate needs ctx",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY_VENDOR) ==
	      H2D_GATE_NEED_TXQ_ADDR);
	live.ctx_created = true;
	live.txq_addr_sent = false;
	check("gate needs txq_addr",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY) ==
	      H2D_GATE_NEED_TXQ_ADDR);
	live.txq_addr_sent = true;
	live.tx_sched_switch_sent = true;
	live.frames_sent = 10u;   /* A101: handshake frames are excluded from the probe budget */
	live.budget = 8u;
	check("gate switch dup",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_SWITCH) ==
	      H2D_GATE_DUP_TX_SCHED_SWITCH);
	live.tx_sched_notify_sent = 2u;
	check("gate notify 2 ok (per-push mode)",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY_VENDOR) ==
	      H2D_GATE_OK);
	live.tx_sched_notify_sent = 7u;
	check("gate notify 7 ok",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY_VENDOR) ==
	      H2D_GATE_OK);
	live.tx_sched_notify_sent = H2D_TX_SCHED_MAX_NOTIFY;
	check("gate notify cap 8",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY_VENDOR) ==
	      H2D_GATE_DUP_TX_SCHED_NOTIFY);
	live.tx_sched_notify_sent = 1u;
	live.budget = 8u;
	live.frames_sent = 20u;   /* A101: probe frames alone exceed the budget */
	check("gate budget",
	      h2d_gate_check(&live, H2D_MSG_TX_SCHED_NOTIFY) ==
	      H2D_GATE_BUDGET);

	/* names (dmesg markers) */
	check("switch name", strcmp(h2d_msg_name(H2D_MSG_TX_SCHED_SWITCH),
				    "tx_kick_switch") == 0);
	check("notify direct name", strcmp(h2d_msg_name(H2D_MSG_TX_SCHED_NOTIFY),
					   "tx_kick_notify") == 0);
	check("notify vendor name",
	      strcmp(h2d_msg_name(H2D_MSG_TX_SCHED_NOTIFY_VENDOR),
		     "tx_kick_notify_vend") == 0);
	check("direct flag CA", H2D_TX_SCHED_DIRECT_FLAG_CPU == 0x001a8478u);

	/* ===== A49: HCC group 0 / id 2 host cfg-param shape allowlist ===== */
	{
		static const u8 mac[6] = { 0x14, 0xac, 0x60, 0x46, 0x83, 0x9d };
		struct h2d_frame af;
		enum h2d_err ae = H2D_OK;
		u16 key;
		u32 t;
		int k;

		for (k = 0; k < 2; k++) {
			key = (k == 0) ? 0x02bdu : 0x0321u;
			build_alg_wire(key, mac, wire, &t);
			check("alg wire total 44", t == 44u);
			ae = H2D_OK;
			check("alg decode accepts family",
			      h2d_frame_decode(wire, t, &af,
					       H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
					       H2D_VF_HANDLER, &ae) == 0);
			check("alg group/id/payload",
			      af.group == 0u && af.id == 2u &&
			      af.payload_len == 32u);
			check("alg predicate true", h2d_frame_is_alg_cfg(&af) == 1);
			check("alg not WAL", h2d_frame_is_wal_cfg(&af) == 0);
			check("alg key in body",
			      af.payload[12] == (u8)(key & 0xffu) &&
			      af.payload[13] == (u8)(key >> 8));
			if (key == 0x0321u)
				check("alg MAC in body",
				      memcmp(af.payload + 12 + 0x0a, mac, 6) == 0);
		}

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[12 + 8] = 0x02u;	/* internal type 0x0102 */
		ae = H2D_OK;
		check("alg bad type refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[12 + 0x0a] = 17u;	/* body_len 17 */
		ae = H2D_OK;
		check("alg bad body_len refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[4] = 45u;		/* declared total 45 vs 44 bytes */
		wire[5] = 0u;
		ae = H2D_OK;
		check("alg bad total refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0);

		build_alg_wire(0x0323u, mac, wire, &t);	/* unknown cfg-param */
		ae = H2D_OK;
		check("alg unknown key refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[12 + 12 + 2] = 1u;	/* 0x2BD get direction */
		ae = H2D_OK;
		check("alg get refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[12 + 12 + 0x0a] = 8u;	/* selector class 8 */
		ae = H2D_OK;
		check("alg selector 8 refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[10] = 0x5bu;	/* tag */
		ae = H2D_OK;
		check("alg bad tag refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_ETAG);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[1] = 0x02u;	/* alloc nibble != 1 */
		ae = H2D_OK;
		check("alg bad alloc refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EALLOC);

		build_alg_wire(0x02bdu, mac, wire, &t);
		wire[9] = 0x01u;	/* hdr[9] != hdr[1] >> 4 */
		ae = H2D_OK;
		check("alg bad dst refused",
		      h2d_frame_decode(wire, t, &af, H2D_VF_TRANSPORT |
				       H2D_VF_FIRMWARE | H2D_VF_HANDLER,
				       &ae) != 0 && ae == H2D_EDST);

		/* A115: the cfg 0x0516 band-teardown/flush exception (id, 32-B
		 * body_len, save/flush branch) must be ACCEPTED; the GET and
		 * restore branches and a different cfg id stay refused. */
		{
			u32 tt = 12u + 12u + 32u + 4u;
			u32 i;

			memset(wire, 0, 256);
			wire[0] = 0u;
			wire[1] = 0x01u;
			wire[3] = 0u;
			wire[4] = (u8)(tt & 0xffu);
			wire[5] = (u8)(tt >> 8);
			wire[6] = 2u;
			wire[10] = 0x5au;
			wire[11] = 0x5au;
			wire[12 + 8] = 0x01u;
			wire[12 + 9] = 0x01u;
			wire[12 + 0x0a] = 32u;
			wire[12 + 12] = 0x16u;
			wire[12 + 13] = 0x05u;
			wire[12 + 12 + 0x0a] = 1u;
			for (i = tt - 4u; i < tt; i++)
				wire[i] = 0xffu;

			ae = H2D_OK;
			check("alg 0x0516 teardown accepted",
			      h2d_frame_decode(wire, tt, &af,
					       H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
					       H2D_VF_HANDLER, &ae) == 0 &&
			      h2d_frame_is_alg_cfg(&af) == 1);

			wire[12 + 12 + 0x0a] = 0u;	/* restore branch */
			ae = H2D_OK;
			check("alg 0x0516 restore refused",
			      h2d_frame_decode(wire, tt, &af,
					       H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
					       H2D_VF_HANDLER, &ae) != 0 &&
			      ae == H2D_EALG);

			wire[12 + 12 + 0x0a] = 1u;
			wire[12 + 12 + 2] = 1u;		/* GET branch */
			ae = H2D_OK;
			check("alg 0x0516 get refused",
			      h2d_frame_decode(wire, tt, &af,
					       H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
					       H2D_VF_HANDLER, &ae) != 0 &&
			      ae == H2D_EALG);

			wire[12 + 12 + 2] = 0u;
			wire[12 + 12] = 0x17u;		/* id 0x0517 */
			wire[12 + 13] = 0x05u;
			ae = H2D_OK;
			check("alg 0x0517 refused",
			      h2d_frame_decode(wire, tt, &af,
					       H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
					       H2D_VF_HANDLER, &ae) != 0 &&
			      ae == H2D_EALG);
		}
	}


	printf("A49 host frame/gate checks: %d passed, %d failed\n",
	       checks_total - checks_fail, checks_fail);
	return checks_fail ? 1 : 0;
}
