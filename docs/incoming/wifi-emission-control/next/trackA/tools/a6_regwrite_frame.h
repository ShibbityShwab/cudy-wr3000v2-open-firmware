/* SPDX-License-Identifier: GPL-2.0 */
/*
 * a6_regwrite_frame.h - byte-exact g0/id1 H2D config-event builder for the
 *   firmware key 0x014D generic register-write primitive, plus the fail-closed
 *   allowlist gates for a one-shot bench probe.
 *
 * Lane TrackA-6 (agent a6-014d, 2026-12-02).  HOST-ONLY reference model.
 * ORIGINAL clean-room code written from the project's own decoded contract:
 *   - H2D frame geometry: h2d_frames.h / h2d_send_logic.c (12-B HCC header,
 *     8-B token, u16 key, u16 len, body, 4-B tail) and the live raw builder
 *     pattern hi5622_band_start.c bs_header() / hi5622_vap_set_mac.h.
 *   - firmware key 0x014D handler chain (decoded by this lane from the pinned
 *     FIRMWARE.bin sha256 7fc87e20...):
 *       HCC g0/id1 -> handler CA 0x43D58 -> table A (CA 0x10C23C, 217 x 8 B)
 *       entry [105] key 0x014D worker CA 0x42284 -> text parser -> store
 *       u32[addr] = value at CA 0x4237A.
 *   - body grammar: ASCII text, space-delimited:
 *       "soc|mac|phy <hex-addr> <hex-value>"
 *     (all three group words accepted and equivalent; addr 4-aligned; value
 *     low 32 bits; malformed returns 0x8B2D; refused writes return 0 with a
 *     firmware log only).
 *
 * The driver already owns h2d_build_g0_cfg_event() (h2d_frames.c); a real
 * rung must reuse it.  This file is the independent byte-exact reference and
 * the policy gate the KAT pins - it compiles unchanged as a userspace unit.
 */
#ifndef A6_REGRWITE_FRAME_H
#define A6_REGRWITE_FRAME_H

#include <stddef.h>
#include <stdint.h>

#ifndef HI5622_HOST_TYPES_DEFINED
#define HI5622_HOST_TYPES_DEFINED
typedef uint8_t  u8;
typedef uint16_t u16;
typedef uint32_t u32;
#endif

/* ---- contract constants (see A6-h2d-regwrite.md sec 1) ---------------- */
#define A6_RW_GROUP		0x00u	/* HCC group 0 (chip config events) [V] */
#define A6_RW_CARRIER_ID	0x0001u	/* HCC message id 1 = config event [V] */
#define A6_RW_TAG		0x5a5au	/* transport tag at hdr+10 [V] */
#define A6_RW_ALLOC		0x01u	/* hdr[1] low nibble = alloc 1 [V] */
#define A6_RW_HDR_LEN		12u
#define A6_RW_TOKEN_LEN		8u
#define A6_RW_TAIL_LEN		4u
#define A6_RW_KEY		0x014du	/* firmware table A key (literals 0x14d) */
#define A6_RW_MAX_TEXT		200u	/* body incl NUL; dispatcher len is a u8 */

#define A6_RW_TOTAL(text_len)	(A6_RW_HDR_LEN + A6_RW_TOKEN_LEN + 2u + 2u + \
				 (text_len) + A6_RW_TAIL_LEN)
#define A6_RW_MAX_TOTAL		A6_RW_TOTAL(A6_RW_MAX_TEXT)
#define A6_RW_MAX_MODULE	0x12u	/* module-table index bound [V] */

/* ---- v1 hard allowlist: band-0 chain address pairs ONLY --------------- *
 * Targets are firmware CPU addresses (the firmware writes them directly; the
 * firmware's own pair writers store into the same band block via
 * [bandctx+0x2A0] + idx*0x80 + 0xEC/0xF0, A6-h2d-regwrite.md sec 2).
 * Everything outside this table is refused by a6_rw_target_allowed().
 * Deliberately NOT allowlisted in v1: the RC class word 0x400002CC (its other
 * bits are unknown without a host BAR0 readback), the +0x50/+0x54 mode words,
 * and the whole band-1 block.  Adding one requires a code change + review.
 */
#define A6_RW_TARGET_PAIR_A_W0	0x400420ecu
#define A6_RW_TARGET_PAIR_A_W1	0x400420f0u
#define A6_RW_TARGET_PAIR_B_W0	0x400420f4u
#define A6_RW_TARGET_PAIR_B_W1	0x400420f8u

/* Known-good chain-pair words recorded by the decisive-boot BAR0 readback
 * (MASS-ULTRAWORK sec "CORRECTIONS" item 1; MAC 02:00:68:69:35:01). */
#define A6_RW_PAIR_W0_KNOWN	0x00000200u
#define A6_RW_PAIR_W1_KNOWN	0x68693501u

/* ---- errors ----------------------------------------------------------- */
enum a6_rw_err {
	A6_RW_OK = 0,
	A6_RW_EARG,		/* NULL/bad argument */
	A6_RW_ETARGET,		/* target not on the v1 allowlist */
	A6_RW_EFORBID,		/* target is in a never-write window */
	A6_RW_EMODULE,		/* hdr[3] outside the module-table bound */
	A6_RW_ETEXT,		/* body text malformed / too long */
	A6_RW_EBOUNDS,		/* frame total outside the HCC bounds */
	A6_RW_EBUFFER,		/* caller buffer too small */
	A6_RW_EPOLICY,		/* fail-closed gate refused the rung */
};

const char *a6_rw_strerror(enum a6_rw_err err);

/* ---- targets ---------------------------------------------------------- */
int a6_rw_target_allowed(u32 target);
int a6_rw_target_forbidden(u32 target);

/* Host-side check of the firmware worker's body grammar.  Returns A6_RW_OK
 * only for "<soc|mac|phy> <hex> <hex>\0" with a 4-aligned address; recovers
 * the two values.  a6_rw_frame_build() re-runs it so no unparsable text can
 * ever be emitted. */
int a6_rw_text_validate(const char *text, u16 len, u32 *addr, u32 *value);
u32 a6_rw_mac_word0(const u8 mac[6]);
u32 a6_rw_mac_word1(const u8 mac[6]);

/* ---- plan + text ------------------------------------------------------ */
struct a6_rw_plan {
	u32 target;
	u32 value;
	u8  module;		/* HCC hdr[3]: AP VAP module/ctx index */
	u16 text_len;		/* rendered text length INCLUDING the NUL */
	char text[A6_RW_MAX_TEXT];
};

/* Validate target/value/module and render the exact body text
 * "mac 0x%08x 0x%08x" (NUL included in text_len). */
int a6_rw_plan_init(struct a6_rw_plan *p, u32 target, u32 value, u8 module);

/* The one v1 probe: restore the band-0 chain pair B with the known-good
 * words (two frames; one logical shot). */
int a6_rw_pair_b_plans(struct a6_rw_plan out[2], u8 module);

/* ---- frame ------------------------------------------------------------ */
/* Build the exact HCC g0/id1 config-event frame for one plan:
 *   hdr[0]=0, hdr[1]=0x01, hdr[2]=0, hdr[3]=module,
 *   hdr[4..5]=total, hdr[6..7]=1, hdr[8]=0, hdr[9]=0, hdr[10..11]=0x5a5a,
 *   payload = token[8] (word32 at +4 = 1, the inherited live pattern)
 *             | u16 key 0x014D | u16 text_len | text[text_len] | tail 0.
 */
int a6_rw_frame_build(const struct a6_rw_plan *p, u8 *wire, size_t cap,
		      size_t *out_len);

/* Independent structural re-check of a built frame (decode + invariants).
 * Returns A6_RW_OK only if every byte is consistent with the contract. */
int a6_rw_frame_check(const u8 *wire, size_t len);

/* ---- one-shot fail-closed rung state --------------------------------- */
#define A6_RW_PARM_OFF		0u	/* no read, no frame, byte-identical boot */
#define A6_RW_PARM_PAIR_B	1u	/* v1: the known-good pair-B restore */
#define A6_RW_PARM_MAX		1u	/* >1 is refused before any frame */

struct a6_rw_shot {
	unsigned int parm;	/* module param value this boot */
	unsigned int armed;	/* 1 = this boot is a probe boot */
	unsigned int used;	/* 1 = the shot already ran */
	unsigned int posted; 	/* frames posted in this shot (0..2) */
	u32 bar0_pair[4];	/* optional read-only BAR0 snapshot for dmesg */
	unsigned int have_bar0;
};

/* Gate the parameter: parm>1 -> A6_RW_EPOLICY; parm==1 -> armed. */
int a6_rw_shot_begin(struct a6_rw_shot *s, unsigned int parm);
/* Claim the shot: returns A6_RW_EPOLICY when off/used. */
int a6_rw_shot_claim(struct a6_rw_shot *s);
/* Record one posted frame (max 2 in the v1 shot). */
int a6_rw_shot_note(struct a6_rw_shot *s);

#endif /* A6_REGRWITE_FRAME_H */
