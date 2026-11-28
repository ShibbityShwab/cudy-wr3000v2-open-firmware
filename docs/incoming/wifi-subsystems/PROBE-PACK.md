# PROBE PACK - the two rungs, as fired

These are the *probe* halves of the two decodes: what to send, and what to read back so the
fire has an answer instead of a frame count. They ride on artifacts that already exist in
`/home/shibbityshwab/firepack/` - **no new kernel module is required for either rung**.
Host-only prep; the Lead fires. Every rung: recovery door armed, human attended, one module
load per boot, never `rmmod`, page `0x86807FEF`/state 1/mask 0 checked after the boot.

Generate the readback lines for a fresh boot with:

```sh
python3 opensource/docs/incoming/wifi-subsystems/tools/readback_pack.py --ba --station-idx 0 --tid 0
python3 opensource/docs/incoming/wifi-subsystems/tools/readback_pack.py --rc --band 0
```

(`bar0read3 <phys>` is the existing on-box helper; `phys = CA + 0x406B8000`. The output lists
the CA and the expected field at each address. The comments are field expectations, not vendor
bytes. The same lines are in `tools/onbox-probe.sh` (`sh onbox-probe.sh ba|rc|rc-user`) for
copy-paste on the box.)

---

## Rung BA-B2R - the BA firmware half, no peer (safest first fire)

**Deploy:** `/home/shibbityshwab/firepack/ba-tx/hi5622_wifi.ko` (`ba_enable=1`), the R8 load
line and ladder from `../firepack/FIRE-ORDER.md`, 2.4 GHz open AP.

**Why this rung:** it proves the *firmware* BA object pool is alive and untouched before any
session exists. It cannot fail on the RX gate.

**Readback (after AP up, before ending the boot):**

```sh
bar0read3 0x40829510   # pool count/stride-low: low 16 == 0x92 (146 objects)
bar0read3 0x40829514   # pool stride == 0x388
bar0read3 0x40829524   # pool base == 0x126D18
bar0read3 0x4081DBD0   # A-MPDU aggregation number == 0 (untouched)
```

**PASS:** insmod=0, ladder rc=0, exactly one `ba: TX-direction block-ack ARMED
(ba_enable=1)`, zero BA traffic lines, `$D/cfg80211_status` `ba: peers=0 active=0
pending=0`, AP-ENABLED, the three pool words above read `0x0092 / 0x00000388 / 0x00126D18`,
aggregation number 0, page golden.
**Record:** `module[0xDA]` at `bar0read3 0x4082CCCA` (byte) - the BAW/TWT class byte before
any BA config (expected: whatever the AP start set; compare to the key-0x032C fire later).
**STOP:** pool count/stride/base not the pinned triplet (the decode's pool assumption is
wrong - re-open `../wifi-scan-full/REPORT.md` §4 before B3), any exception, page != golden.

---

## Rung BA-B3 - the real BA session (requires the RX gate closed)

**Preconditions:** a boot where a client can associate (the RX-capture gate is the known
blocker - B3 is written but not evaluable until then); one client, one TID (TID 0), one
session; `ba_enable=1` module from the firepack.

**Sequence (host side):**

1. Host completes a normal ADDBA negotiation as the TX originator (33-B ADDBA request, 33-B
   response - field maps in `../wifi-ba-agg/TABLES.md` T8).
2. On the peer's ADDBA response, post exactly one **g0 0x0A subtype 1** with the negotiated
   fields (44-B frame: type 3/subtype 1 at payload[0..1], user key at +2, TID at +7,
   status 0 at +9, BAW at +0x0C, timeout at +0x10, A-MSDU at +0x12, dialog at +0x14, policy
   at +0x15). The firmware writes the slot context and arms it (state `2`).
3. On the first TX MPDU for the session, post **g0 0x0B start** `{0, TID, seq, user key,
   flow flag, 0}` (20-B); on session end post **g0 0x0B end** `{1, TID, 0, user key, 0, 0}`.
4. Optional, exactly once while armed: **config event key 0x00D7** (send BAR) - the firmware
   gates on slot state `2` and clears its per-slot BAR bookkeeping on success.
5. Optional: **g0 0x1C** TX BA notify - any payload; the firmware ignores it and kicks its
   MAC core (this is a control poke, not a parameter carrier).

**Readback after step 2 (the core of the rung):**

```sh
bar0read3 <slot+0x10 phys>   # low u16 = BAW floor; byte 2 = count; byte 3 = STATE
bar0read3 <slot+0x18 phys>   # timeout u16 | seq/value u16
bar0read3 <slot+0x00 phys>   # byte +0x05 = role (1 or 2)
# slot address from: base (0x126D18) + obj_index*0x388 + 0xEC + tid*0x20;
# readback_pack.py prints the exact phys for idx/tid.
```

**PASS (step 2 readback):** slot state byte == **2**, BAW floor == the negotiated BAW,
timeout == the negotiated timeout, role in {1,2}; AP stays up; page golden; no exception.
Then step 4/5 must not change the page/state; a BAR request while state != 2 must be refused
(firmware log only, no frame).
**PASS (session-level, when frames flow):** the host session mirror shows active session,
D2H BA events (ids 2/3/0x0F/0x1D) may appear, and no `0x8B2D` gate sign occurs.
**STOP:** slot state != 2 after the relay (wrong user key or the message did not land),
any firmware exception / OAM line, the page not golden, a second relay/session attempt on the
same boot, or `key 0x032C`/`key 0x035D` (TWT) fired on the same boot (shared `module[0xDA]`).
**Rollback:** power-cycle; redeploy the firepack module.

---

## Rung RC-R6R - the rate-control firmware half re-confirm (exists, R6)

**Deploy:** `/home/shibbityshwab/firepack/rc2/hi5622_wifi.activity.ko` with
`h2d_send_budget=8 rate_ctl=1 rate_ctl_fb=4 rate_ctl_arbitrary=0`, the corrected C2 (TYPE 1),
`txq_sync72`, 2.4 GHz open AP - exactly `../firepack/FIRE-ORDER.md` R6.

**Send:** `echo auto > $D/rc_rate_mode` (SET 401 auto, 39-B frame),
then `echo 1 > $D/rc_rate_mode_get` (GET 401).

**Readback (new, from this decode):**

```sh
bar0read3 0x40843184   # byte +0x02 of the u32 = ar ctx band0 RATE MODE (expect 0 = auto)
cat $D/rc_status ; cat $D/rc_log
```

**PASS:** the existing R6 markers (one `RATE_CTL rsp`, `g1 id3` syn 0x0101, cfg 401,
dev_ret 0, value_len 1, `last_blob=91 01 00 0d 00 00 00 00 01 00 00`, page golden) **plus**
ar ctx band0 mode byte 0. **STOP:** a second rate message class on the same boot, a stalled
frame is never re-sent, page != golden, or the ar ctx mode does not match the SET.

---

## Rung RC-R6b - the rate-selection readback (the new capability)

**Same load as R6R**, AP up, exactly one more rate message (the boot budget is 8; still, one
class per message family is the discipline).

**Send (already implemented in the rc2 artifact):**

```sh
echo <client-mac> > $D/rc_ration_get      # cfg 421 GET, 30-byte blob, MAC in value[0..5]
cat $D/rc_status ; cat $D/rc_log
```

**Expected answer** (`g1 id3`, syn 0x0101, body = the 30-byte blob with dev_ret updated):

| value off | field | expected |
| ---: | --- | --- |
| 0..5 | MAC echo | the MAC sent |
| 6..10 | TX report: phy, bw, nss, mcs, gi | non-zero, plausible for the band/peer |
| 11..15 | RX report: phy, bw, nss, mcs, gi | non-zero, plausible |
| 16..17 | status | 0 when both records exist |
| 18..19 | - | 0 |
| dev_ret | header | 0 |

**Negative control (no client, or an unassociated MAC):** the firmware returns
`dev_ret = 0x8B2D` (and/or value[16..17] = `2D 8B`) - that is the decoded "user not exist"
refusal, not a wire error. Send it once; record it; do not retry the class on the same boot.

**Optional fixed-mode cross-check (fresh boot):** `echo 1 > $D/rc_rate_mode`,
`echo 1 > $D/rc_rate_mode_get`; expect `GET` value 1 and ar ctx band0 `+0x02` = 1; then the
421 report source switches to the rate table (documented in RATE-CONTROL.md §6) - record
both reports and compare.

**PASS:** one `g1 id3` 0x0101 answer with a well-formed 30-B body; with a client:
`dev_ret=0` and value[16..17]=0 with non-zero TX/RX fields; without: the `0x8B2D` marker;
page golden; AP still up.
**STOP:** the answer never arrives, a second POST of the same frame, any exception, or page
!= golden. **Never** post before the corrected C2 attestation; never `h2d_ctx_create=3`;
never expect the rc2 parser to print a decoded rate struct - the raw `last_blob` **is** the
readback (the field map above decodes it).

---

## Never-do (both rungs, inherited)

1. Never write CA `0x400392F0`; never read the RC misc window `0x10161000..0x1016FFFF`.
2. Never `rmmod` after the CPU release; one module load per boot; a reload is a reboot.
3. Never re-post a consumed frame; never a second `0x0065`; never `h2d_ctx_create=3`.
4. Never use the 0x0242 forced start, the retired bar0write3 sub-base flip, or the
   `/dev/mem` alias class write.
5. Never type to the UART tty; capture read-only to an absolute path.
6. Never flash, never write a kernel slot, never touch the vendor endpoint beyond the
   runbook.
7. Do not read a *runtime* BSS observable before the AP is up (a zero is not a negative).
