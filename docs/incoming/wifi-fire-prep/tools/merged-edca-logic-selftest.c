// SPDX-License-Identifier: GPL-2.0
/*
 * merged-edca-logic-selftest.c - lane wifi-fire-prep (TASK 1) device-free
 * host selftest for the EDCA case of the MERGED IMAGE #3 lineage's H2D send
 * logic, with the FIRE-RECIPE sec. 1 payload delta applied.
 *
 * Covers the wifi-h2d-send h2d_logic_selftest EDCA case adapted to the merged
 * lineage: strict grammar parse ("edca", "edca dst=N"), the h2d_msg_build()
 * dispatch through h2d_build_g0_id1d_edca_opt(), the 72-byte wire image with
 * the STOCK payload shape (20 x 0x00 then 40 x 0xff), the emit-plan
 * node_len == frame_total == 72, and the gate precondition for the live
 * steady-state EDCA frame (READY_TXQ_SYNC or later).
 *
 * Compiled host-side against the patched merged tree (h2d_send_logic.c +
 * h2d_frames.c + hcc_core.c).  No kernel, no device, no firmware, no vendor
 * artifact.
 */
#include <stdio.h>
#include <string.h>
#include "h2d_send_logic.h"
#include "h2d_frames.h"

static int checks, fails;

#define CHECK(name, cond) do {						\
	checks++;							\
	if (cond) {							\
		printf("ok   %s\n", name);				\
	} else {							\
		fails++;						\
		printf("FAIL %s\n", name);				\
	}								\
} while (0)

static void expected_edca(u8 out[72])
{
	static const u8 hdr[12] = {
		0x00, 0x01, 0x00, 0x04, 0x48, 0x00,
		0x1d, 0x00, 0x00, 0x00, 0x5a, 0x5a,
	};

	memset(out, 0, 72);
	memcpy(out, hdr, sizeof(hdr));
	/* stock hmac_edca_opt_timeout_fn payload: 20 x 00 then 40 x ff */
	memset(out + 12 + 20, 0xff, 40);
}

static void expect_bytes(const char *name, const u8 *got, u32 n,
			 const u8 *want, u32 want_n)
{
	u32 i;

	if (n != want_n) {
		CHECK(name, 0);
		printf("  (length %u != %u)\n", n, want_n);
		return;
	}
	for (i = 0; i < n; i++)
		if (got[i] != want[i])
			break;
	if (i == n) {
		CHECK(name, 1);
	} else {
		CHECK(name, 0);
		printf("  (first diff at byte %u: got 0x%02x want 0x%02x)\n",
		       i, got[i], want[i]);
	}
}

int main(void)
{
	struct h2d_frame f;
	struct h2d_req req;
	enum h2d_err err;
	u8 wire[H2D_MAX_TOTAL];
	u8 want[72];
	u32 total = 0;
	u32 node_len = 0;
	u8 pad_byte = 0x55;
	int rc;

	/* -- grammar: strict "edca" parse --------------------------------- */
	memset(&req, 0, sizeof(req));
	rc = h2d_req_parse("edca", &req);
	CHECK("parse 'edca'", rc == 0 && req.msg == H2D_MSG_EDCA_OPT);
	CHECK("parse 'edca': no user/addr fields", !req.has_user && !req.has_addr);

	memset(&req, 0, sizeof(req));
	rc = h2d_req_parse("edca dst=7", &req);
	CHECK("parse 'edca dst=7'", rc == 0 && req.msg == H2D_MSG_EDCA_OPT &&
	      req.dst == 7u);

	CHECK("parse rejects 'edca junk'", h2d_req_parse("edca junk", &req) != 0);

	/* -- build + wire image (the FIRE-RECIPE sec. 1 delta) ------------- */
	memset(&f, 0xaa, sizeof(f));
	memset(wire, 0xee, sizeof(wire));
	err = (enum h2d_err)0x77;
	rc = h2d_msg_build(H2D_MSG_EDCA_OPT, 0u, 0u, NULL, &f, wire,
			   sizeof(wire), &total, &err);
	CHECK("edca builds", rc == 0);
	CHECK("edca build err = H2D_OK", err == H2D_OK);
	CHECK("edca total = 0x48 (72)", total == 0x48u);
	expected_edca(want);
	expect_bytes("edca 72-byte wire image", wire, total, want, 72);
	CHECK("edca frame struct: group 0 id 0x1d fb 4",
	      f.group == 0u && f.id == 0x1du && f.fb == 4u);
	CHECK("edca payload_len stays 0x3c", f.payload_len == 0x3cu);

	/* -- emit plan: node_len == frame_total for the EDCA frame --------- */
	rc = h2d_msg_emit_plan(H2D_MSG_EDCA_OPT, 72u, &node_len, &pad_byte);
	CHECK("edca emit plan accepts frame_total 72", rc == 0);
	CHECK("edca emit plan node_len == 72", node_len == 72u);
	CHECK("edca emit plan pads with 0x00 (only txq_sync72 uses 0xff)",
	      pad_byte == 0x00u);

	/* -- gate: the EDCA frame needs READY_TXQ_SYNC or later ------------ */
	{
		struct h2d_live l;
		enum h2d_gate g;

		memset(&l, 0, sizeof(l));
		l.armed = 1; l.released = 1; l.boot_latched = 1;
		l.budget = 10;	/* the bench h2d_send_budget=10 profile */
		l.phase = HCC_PHASE_READY_TXQ_SYNC;
		g = h2d_gate_check(&l, H2D_MSG_EDCA_OPT);
		CHECK("gate: READY_TXQ_SYNC + preconditions -> ok (edca)",
		      g == H2D_GATE_OK);

		memset(&l, 0, sizeof(l));
		l.armed = 1; l.released = 1; l.boot_latched = 1;
		l.budget = 10;
		l.phase = HCC_PHASE_ACTIVE;
		g = h2d_gate_check(&l, H2D_MSG_EDCA_OPT);
		CHECK("gate: ACTIVE -> edca ok", g == H2D_GATE_OK);

		memset(&l, 0, sizeof(l));
		l.armed = 1; l.released = 1; l.boot_latched = 1;
		l.budget = 10;
		l.phase = HCC_PHASE_ACTIVE;
		l.frames_sent = 10;
		g = h2d_gate_check(&l, H2D_MSG_EDCA_OPT);
		CHECK("gate: budget exhausted -> edca refused",
		      g == H2D_GATE_BUDGET);

		memset(&l, 0, sizeof(l));
		l.armed = 1; l.released = 1; l.boot_latched = 1;
		l.budget = 10;
		l.phase = HCC_PHASE_BOOT;
		g = h2d_gate_check(&l, H2D_MSG_EDCA_OPT);
		CHECK("gate: BOOT -> edca refused (phase)",
		      g == H2D_GATE_PHASE);
	}

	printf("merged edca logic selftest: %d checks, %d failures\n",
	       checks, fails);
	return fails ? 1 : 0;
}
