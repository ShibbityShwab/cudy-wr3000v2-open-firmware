# A56 - allowlisted 0x014D rate-context-init lever (default off, RATE_VECTOR_CFG=1)

STATUS: host-only. BEHAVIOR-CHANGING PATCH, default off: only with the existing rate_vector_cfg=1. No new param (params stay 109), no bench contact, not fired. At default 0 the accepted line is byte-identical: no frames, no new reads beyond the existing witness path, no register/firmware writes.

## 1. What it does
With rate_vector_cfg=1, after the existing 0x00E3 config post and after the association/user is established (same assoc-tail point), the driver sends exactly eight allowlisted 0x014D frames once per load. Each frame is the exact 54-B artifact wire (g0/id1 fb=4 total=0x36 tag 5a5a, token, key 4d01, len 1a00, body "mac 0x<addr8> 0x<val8>"+NUL, 4-B zero tail):
| # | CPU CA | value | why |
| 1 | 0x0014BF2C | 0x0C000000 | uid1 slot record: rec[2]=0 (idx), rec[3]=0x0C (user-active+ctx-valid) |
| 2 | 0x0018B37C | 0x01000000 | ctx[0]+0x30 word: byte +0x33=1 (FUN_000E106C gate) |
| 3 | 0x0018B854 | 0x0018B80C | ctx[0]+0x508 -> fake band object at ctx+0x4C0 (u8[+2]=0 -> CF110 compact) |
| 4-7 | 0x0018B6AC/6C0/6D4/6E8 | 0x00002000 | ctx+0x360 compact entries ac0..ac3: bytes 00 20 00 (HT/20MHz/1SS/MCS0) |
| 8 | 0x0018B858 | live uid1 user CA | ctx+0x50C user binding (artifact 0x001270A0; live resolved at run time) |
Builder: hi5622_ap_mlme_logic.c hap_build_cfg_event_ex(key,fb,pad) + hap_build_ctx_init_body (26 B text+NUL); KAT builds all eight and compares byte-for-byte to the artifact hex.

## 2. Safety
- Gate: only hi5622_ap_mlme_rate_vector_cfg == 1 (existing default-off param).
- One batch per load: ctx_init_attempted set before anything; retries/reassoc never repeat.
- Read-only precheck of ALL eight targets must currently read 0; any non-zero/read failure prints `ctx-init: precheck-failed target=0x... val=0x...` and skips the WHOLE batch (no partial writes). Never retried.
- Live uid1 user CA is resolved read-only from the user table (CA 0x00171510, count/stride/base); if not sane/same band window -> `ctx-init: skipped reason=user-ca-unresolved`, no frames.
- Exactly eight hardcoded entries; no generic address/value parameter, no register-write API, no user-space write hook.

## 3. Witness row (critical block, never truncated)
`tx-witness ctx-init: state=sent|skipped|precheck-failed|post-failed posted=<n> slot=<0x0014BF2C> c33=<0x0018B37C> rate=<4 words 0x0018B6AC..6E8> b508=<0x0018B854> b50c=<0x0018B858> u328=<user+0x328 low16>`
Emitted in h2d_critical_show right after the cells row (within the 3800 B total budget).

## 4. Expected post-effects (round322)
- slot word=0x0C000000 and ctx+0x33=1 -> FUN_000E106C passes; per-uid idx=0 resolves ctx=0x0018B34C.
- class = DAT_000EE84C[5] = 1 (compact entry d0=5 HT); FUN_000D6326 class 1 -> req+0xA0 = min(u16[user+0x50],0xEFF) = 0x0EFF (user+0x32A bit2 short-circuits the preamble).
- FUN_000ED394 accepts the compact entry and packs req+0xB4 -> desc+0xE4 non-zero.
- **W-DESC2 change: the class-0 data tail should change from `ac0{... rate=0000 fmt=0000}` to `ac0{... rate=0x0EFF fmt=<nonzero>}` (and class2/ctx-init row should show the new slot/c33/rate words).**
- Risks [U]: the fake band object at ctx+0x4C0 and the rest of the init-body state (rate adaptation/PHY blocks) are not replicated; the compact entry is a fixed 1SS MCS0 HT20 vector; if the PPDU is still not decodable the next step is the F3 user-rate-info body decode, not another blind write.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 49d8e285fe34ce19cdc1051b57680eebf4cc1abb87def5a8d83446bd1a184f67 (2,079,796 B); strip-debug deploy d8f63a21c074f5c84fd0cea77ff2d7b40841b46aa38a8fc0b7666365685c9e8d (635,784 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15, A55i 10/10, A55j 12/12, A55k 18/18, A55m 9/9 + new A56 24/24 (8 frames byte-exact vs artifact, precheck/one-shot/allowlist/no-generic-write source guards); host harness 55/55; A55c guard PASS.
- Patch 0041: 13,084 B, 377 lines, 11 hunks, 5 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round322-a56) and deciders
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module. One attended cold boot, no rmmod, recovery armed.
- D-INIT: ctx-init row state=sent posted=8 + readback slot=0x0C000000/c33=0x01000000/rate words=0x2000/b508/b50c nonzero -> firmware-bus writes landed; state=precheck-failed/skipped -> NOT tested (report target/val).
- D-DESC: W-DESC2 ac0 rate=0x0EFF and fmt!=0 -> the ctx path is used; then D-AIR (own-BSSID FromDS 131-B msg1 + client EAPOL RX).
- D3: rate/fmt still 0 -> class/format gate not reached (decode the remainder; no blind retries). D4: AP-down/exception -> revert, stop.
