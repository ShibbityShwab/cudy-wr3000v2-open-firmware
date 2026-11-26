// SPDX-License-Identifier: GPL-2.0
/*
 * edca-payload-selftest.c - lane wifi-fire-prep (TASK 1) device-free host
 * selftest for the EDCA payload fix on the IMAGE #3 merged module lineage.
 *
 * Compiles the PATCHED merged-tree h2d_frames.c (the wifi-f1-from-capture
 * FIRE-RECIPE sec. 1 delta) with the host compiler and asserts, byte-exactly:
 *   - h2d_build_g0_id1d_edca_opt() succeeds with H2D_OK;
 *   - group 0 / id 0x1d / fa 0 / fb 4 / fc 0 / dst 0;
 *   - payload_len stays 0x3c (60), policy H2D_F_EXACT;
 *   - the payload is the STOCK hmac_edca_opt_timeout_fn shape:
 *     20 x 0x00 then 40 x 0xff;
 *   - the encoded wire image is 72 bytes total (0x48) with the exact
 *     12-byte header 00 01 00 04 48 00 1d 00 00 00 5a 5a and the payload
 *     on the wire at +12.
 *
 * HOST-ONLY: no kernel, no device, no firmware, no vendor artifact.
 */
#include <stdio.h>
#include <string.h>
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

int main(void)
{
	struct h2d_frame f;
	enum h2d_err err;
	u8 wire[H2D_MAX_TOTAL];
	size_t total = 0;
	size_t i;
	int rc;

	memset(&f, 0xaa, sizeof(f));
	err = (enum h2d_err)0x77;
	rc = h2d_build_g0_id1d_edca_opt(&f, 0u, 0u, 4u, 0u, &err);
	CHECK("edca builder returns 0", rc == 0);
	CHECK("edca builder err = H2D_OK", err == H2D_OK);
	CHECK("edca group 0 (chip) / id 0x1d", f.group == H2D_GROUP_CHIP &&
	      f.id == 0x1du);
	CHECK("edca fa=0 fb=4 fc=0 dst=0", f.fa == 0u && f.fb == 4u &&
	      f.fc == 0u && f.dst == 0u);
	CHECK("edca payload_len stays 0x3c (60)", f.payload_len == 0x3cu);
	CHECK("edca policy = H2D_F_EXACT", f.policy == H2D_F_EXACT);

	for (i = 0; i < 20u; i++)
		if (f.payload[i] != 0x00u)
			break;
	CHECK("edca payload[0..19] = 20 x 0x00", i == 20u);
	for (i = 20u; i < 60u; i++)
		if (f.payload[i] != 0xffu)
			break;
	CHECK("edca payload[20..59] = 40 x 0xff", i == 60u);

	memset(wire, 0xee, sizeof(wire));
	err = (enum h2d_err)0x77;
	total = 0;
	rc = h2d_frame_encode(&f, wire, sizeof(wire), &total, &err);
	CHECK("edca encode returns 0", rc == 0);
	CHECK("edca encode err = H2D_OK", err == H2D_OK);
	CHECK("edca frame total = 72 (0x48)", total == 72u);
	CHECK("edca total = 12 + payload_len", total == 12u + (size_t)f.payload_len);
	{
		static const u8 hdr[12] = {
			0x00, 0x01, 0x00, 0x04, 0x48, 0x00,
			0x1d, 0x00, 0x00, 0x00, 0x5a, 0x5a,
		};
		CHECK("edca 12-byte header byte-exact", memcmp(wire, hdr, 12u) == 0);
	}
	for (i = 12u; i < 32u; i++)
		if (wire[i] != 0x00u)
			break;
	CHECK("edca wire payload[0..19] = 20 x 0x00", i == 32u);
	for (i = 32u; i < 72u; i++)
		if (wire[i] != 0xffu)
			break;
	CHECK("edca wire payload[20..59] = 40 x 0xff", i == 72u);

	/* the delta must be exactly the tail: bytes 0..19 are untouched by the
	 * stock shape and stay zeroed by h2d_frame_zero() */
	CHECK("edca pre-tail is the zeroed area (delta is tail-only)",
	      f.payload[0] == 0x00u && f.payload[19] == 0x00u);

	printf("edca payload selftest: %d checks, %d failures\n", checks, fails);
	return fails ? 1 : 0;
}
