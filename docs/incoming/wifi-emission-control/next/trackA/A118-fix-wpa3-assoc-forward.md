# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round449/fix49; module 87d17b6c)

STATUS: host-only driver change (NO firmware/device/box contact; fix49 = audit-B1/B2 fix on the fix48
pre-drain timing; owner approvals D259/D261 apply).  Base tree = A118 (module 6de1b06c...).  Current
module **87d17b6c...** (2,332,360 B, **params 115**); strip-debug deploy **640d623e...** (729,192 B).
NO new params (115 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **5d4aecac...**,
206,156 B / 4890 lines / 103 hunks / 20 files, +3894/-122).

## 0. Round448 audit B1/B2 evidence and this fix

* **B1:** `l2_wh = 1` was assigned ONLY inside the pre-drain branch (WEDGE_WHEN && WEDGE_RECOVER &&
  !l2_done && g2_dfd==2), so on a boot where the early sample is dfd<2 the timing decider stayed 0
  and could not distinguish 'pre-drain selected but unarmed' from post-repost.
* **B2:** the pre-drain check read `hdtx_mirror.g2_dfd` BEFORE the outer msg1 class-5 post, but the
  only early sample was from a previous class-5 post (or zero on the first msg1), so a dfd=2 boot
  could fail to arm pre-drain at the intended first re-post.

**Fix49:**
1. **Unconditional timing decider:** at the L3' entry `hdtx_mirror.l2_wh = (u32)(hi5622_wedge_when ?
   1u : 0u);` - set regardless of arming/recovery; armed/ran/ok/fail remain the recovery deciders.
2. **Fresh early dfd sample:** new read-only helper `hdtx_read_dfd_early(ctx)` performs ONE bounded
   fresh read of the per-AC dfd (same path/word as the cls5 sampler: slot0 + mctx +0x4B8 band object,
   bandobj+0xDFC >> 8) at the pre-drain point BEFORE the first committed msg1 class-5 re-post; the
   pre-drain gate now uses this fresh value (`l2_dfd_early == 2`).  The recovery's `dfdb` is also the
   fresh sample, and the value is exposed as `dfde=%u` on the cls5p line.
3. The pre-drain branch stays bounded as designed (shared `l2_done` latch => max ONE recovery per boot
   TOTAL, signature-gated, existing 0x0516 family only, committed-safe A115, no loops/new register
   addresses); the post-repost branch behind `!hi5622_wedge_when` is unchanged.
4. Defaults WEDGE_WHEN=0 + WEDGE_RECOVER=0 are byte-identical to fix47 (KAT).  params 115.

## 1. Changed code / lines

* new `static u32 hdtx_read_dfd_early(struct hi5622_pci *ctx)` (read-only, bounded, guarded);
* new field `l2_dfd_early`; recovery `l2_dfd_before = hdtx_read_dfd_early(ctx)` (fresh before value);
* cls5_repost entry: `hdtx_mirror.l2_wh = (u32)(hi5622_wedge_when ? 1u : 0u);` +
  `hdtx_mirror.l2_dfd_early = hdtx_read_dfd_early(ctx);` then the pre-drain gate uses
  `hdtx_mirror.l2_dfd_early == 2u`;
* cls5p line: `wedge=%u/%u/%u/%u dfdb=%u dfda=%u wh=%u dfde=%u` (wh = selected timing, dfde = fresh
  early dfd used for arming).

## 2. Expected first-fire reads (round449)

* **WEDGE_WHEN=1 + WEDGE_RECOVER=1 + CLS5_MGMT_CLASS=1:** `wh=1` ALWAYS (unconditional decider).
  When the fresh early `dfde==2`: wedge armed/ran/ok with `dfdb=2 -> dfda<=1` BEFORE the first
  class-5 re-post, then cls5_rp attempts/ok>=1 with a fresh real class-5 push, then either
  **A69 eapol_to_client>=1** (handshake completes) or a new ring diagnostic.  When early `dfde<2`:
  `wh=1 armed=0` (correctly unarmed).
* **Defaults 0:** byte-identical to fix47 - `wedge=0/0/0/0 dfdb=0 dfda=0 wh=0 dfde=0`, no new frames.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=115,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   87d17b6cfa799d9a814bbb2ce629309fa89f0eb498dee37845fb19fb5cdcaf1e 2332360 B
  deploy   640d623e0e248ae9abe9e4dc104fd825edcbefc2f990b70d1d8c241ea12357c1  729192 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix49/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 106/106 (new fix49 guard: unconditional wh + fresh early dfd + inertness),
  A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 206,156 B, 4890 lines, 103 hunks, 20 files, +3894/-122; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix49/.

## 4. Pins

new module  87d17b6cfa799d9a814bbb2ce629309fa89f0eb498dee37845fb19fb5cdcaf1e 2332360 B 115 params
new deploy  640d623e0e248ae9abe9e4dc104fd825edcbefc2f990b70d1d8c241ea12357c1  729192 B
patch 0088  5d4aecac4329d3a738eb2b5c0e3fbdc060b47e4f76d359755db67b90c977e74d 206156 B
            4890 lines 103 hunks 20 files +3894/-122
KAT full 28/28 exit 0 (A68 106/106; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; A115 wedge-recovery (0x0516
family); fix43 memo sha ab0b2808; fix35 memo c5684fd2; fix38 memo dccd8830; D256/D258/D259/D261
owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
