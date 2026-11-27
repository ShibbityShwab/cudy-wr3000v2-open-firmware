# wifi-rx-chan-fix (host-only) - fix the g1 id13 RX parse's channel gate

**Lane:** `wifi-rx-chan-fix`. **HOST-ONLY** - this lane never contacted the
router, never flashed, never ran a network tool. The Lead fires. Write scope:
this directory + `/home/shibbityshwab/rxchanfix/`. The vendor firmware is not
read at all here; the layout is re-derived from the live telemetry + the
sibling lanes' committed decodes. The repo ledger clock's newest dated entry
is `2026-11-29 18:00`; the proof line used here is `2026-11-29 17:00`.

**Status:** the parse is fixed, built on a clean copy of the h2role tree,
pinned, KAT'd and documented; **not fired** - the Lead fires the single rung
below.

---

## THE ANSWER

The client's frame ARRIVED and **our own parser dropped it**: the 176-byte
group-1 id-13 message carries a 116-byte 802.11 MPDU (`total = 0x00b0 = 176 =
frame_len + 60`, `frame_len = info+0x11 = 0x0074 = 116` - live-confirmed,
because the refusal came from a later gate, `bad-channel`), and the 48-byte
RX-info block's **channel byte at +0x07 is `0x00`**, the firmware's *unset*
per-chip channel cache under a host-driven AP bring-up. There is no `0x06` and
no `0x2437` anywhere in that block (or the header): the channel value is not
transported in this message at all, so an unconditional "refuse anything that
is not a band-plan channel" test could only ever reject the very frame the
boot was waiting for. The ledger's two readings of the header were
mistaken - `hdr[6:7] = 0x000d` is the **message id 13**, not a length, and
`hdr[4] = 0xb0` is the **low byte of the 176-byte transport total**, not the
AUTH frame control (the AUTH's `0xb0` FC lives at payload+0x30, which the old
refusal line did not print). The fix: the channel is optional metadata, 0 is
accepted as unknown (freq 0, vendor parity), a **nonzero** out-of-band byte is
refused only in the new **strict** mode, and the new **`rx_chan_check`** param
(0=off, 1=strict, default 1) is the explicit fire bypass. The rebuilt module
is the clean h2role tree + exactly these 4 parse files: **427,868 B, sha256
`641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`,
82 parameters**, reproduced from a byte-exact re-derivation of its base
(`d27174c7`, 427,528 B, 81 params). Next fire: the H1 line + **`rx_chan_check=0`
`rx_parse=2`**, PASS = the mgmt-delivered line for the arrived auth.

---

## 1. The re-derivation (T1) - [LAYOUT.md](LAYOUT.md)

* The literal 48-byte block was re-decoded field by field; every constant in
  the corrected parse is asserted by
  [tools/decode_live.py](tools/decode_live.py) and by the C KAT.
* The header is decoded against the real frame: group 1, dst nibble 0 (host),
  total 176 = wire_len, message id 13, tag 0x5a5a. The "0x0d length" and
  "hdr[4] = the AUTH" readings are corrected with the exact offsets.
* The ch-6 value is **not in the block** (exhaustive scan: no 0x06, no u16
  2437/0x2437, no u16 6). +0x07 is the firmware channel cache = 0; the
  candidates `ff`/`a0`/`0x11`/`0x0e` are the window/class/flags bytes, not a
  channel.
* The layout is nevertheless trusted for the fields that matter because the
  `info-len` gate passed live (`info+0x00 = 92 = 116-24`, `info+0x02 = 24`,
  `info+0x11 = 116 = 176-60`, `info+0x15 = 0x0040` route host,
  `info+0x27 = 0xaa` = -86 dBm).

## 2. The fix (T2)

Delta = exactly the 4 g1-id13 parse files
([patches/0001-rx-chan-check.patch](patches/0001-rx-chan-check.patch), 435
lines, 4 files); no other source file changes.

**Note on the base (important):** the h2role tree carries the **pre-fix**
`hi5622_rx_parse*` files - the exact code that produced the 2026-11-29
`reason=bad-channel` refusal (it gates the channel unconditionally). The
wifi-rx-payload2 lane had already rewritten the decoder to treat the channel
as optional metadata, but that rewrite was **not** in the h2role tree this
lane is pinned to. This lane therefore merges the payload2 lane's corrected
decode (the live 176-byte fixture, `channel_known`, the `frame=` refusal
bytes) into the h2role tree **and adds the explicit `rx_chan_check` mode**, so
the strict check is a knob the fire can bypass rather than a hard-wired
policy. The delta is exactly those 4 files; the h2role tree's own artifact
still reproduces byte-exactly before the patch.

| file | change |
| --- | --- |
| `hi5622_rx_parse_logic.{c,h}` | add `int chan_check` to `himg2_rx_parse()`; channel 0/non-band-plan is "unknown" (freq 0, `channel_known=0`); **strict** refuses only a NONZERO out-of-band byte (`HIMG2_RX_E_CHANNEL` = `bad-channel`); re-add `channel_known` to the frame struct; keep every strict diagnostic (reason tokens, layout constants) |
| `hi5622_rx_parse.{c,h}` | new **`rx_chan_check`** module param (uint, 0644, default **1** strict; 0 = off); pass the mode to the decoder; the decode line gains `chan_known=… chan_check=…`; the refusal line keeps `hdr=… info=… frame=… avail=… wire_len=…` (the `frame=` bytes name the MPDU FC, so the subtype question is settled on the next refusal) and gains `chan_check=`; a `chan_unknown` counter |

Mode contract:

| `rx_chan_check` | channel byte behaviour |
| ---: | --- |
| **1** (default) | a NONZERO byte must be a band-plan channel (1..13, 14, 32..177, 182..196); `0` is accepted as unknown (freq 0) - **the live case**; a nonzero out-of-band byte -> `refused reason=bad-channel` |
| **0** | accept any channel byte; non-band-plan -> freq 0 / `channel_known=0` |

A real ch-6 frame is accepted in both modes: if the byte is 6, the band plan
accepts it (2437 MHz); if the firmware left it 0 (exactly the live block), it
is accepted as unknown. The old code refused the second case.

## 3. Build + gates (T3)

```
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rxchanfix.sh
```

(a) clean copy of `/home/shibbityshwab/h2role/build/tree-h2role`; (b) baseline
build + strip, gated to the h2role artifact **byte-exactly**; (c) the lane
patch, gated file-for-file against `src/` and "no other source changed";
(d) rebuild against the OpenWrt 6.18.60 tree + gcc-14.4.0 cross, strip with
`strip-kmod.sh` (`NO_RENAME=1`); (e) artifact pins + host KAT. Output:
**ALL GATES PASS, 0 warnings, 0 errors**.

| item | value |
| --- | --- |
| base tree | `/home/shibbityshwab/h2role/build/tree-h2role` (H2 + doublemac/D1) |
| base re-derivation | **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**, 81 params - byte-exact (the h2role fire pin) |
| **lane artifact (installed form)** | **`/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko`**, **427,868 B**, sha256 **`641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`**, **82 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| unstripped (local) | sha256 `d6877574f9958063715c6709cf1d057ee49a3cec399eb73e04181b8b0906f4c1` |
| patch | sha256 `cba01c722400d2e7acea46e34ac9b3be887b73381f8c43debc76f2a85fd9200a` (435 lines / 4 files) |
| params delta | base 81 + **`rx_chan_check`** = 82; `rx_chan_check: (uint)`; no base param changed |
| object delta | `hi5622_hcc_deliver` (the one call site) **unchanged size 0xa8**; new globals only `hi5622_rx_chan_check`, `__param_rx_chan_check`, `__param_str_rx_chan_check` (+ compiler switch-table/unique-id numbering) |
| host KAT | **89/89 PASS**, 0 failures (the live 176-byte block decodes OK in both modes; real ch-6 accepted; nonzero out-of-band refused only in strict; all the payload2 gate/offset checks carried over) |
| live decode | `decode_live.py`: ALL ASSERTS PASS |

Evidence: [evidence/pins.txt](evidence/pins.txt),
[evidence/build-run.txt](evidence/build-run.txt),
[evidence/syms-and-params-delta.txt](evidence/syms-and-params-delta.txt),
[evidence/kat.txt](evidence/kat.txt),
[evidence/live-decode.txt](evidence/live-decode.txt),
[evidence/src-and-patch-pins.txt](evidence/src-and-patch-pins.txt),
[evidence/base-source-pins.txt](evidence/base-source-pins.txt).

Reproduce (host-only, offline):

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-chan-fix/tools/decode_live.py
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rx-chan-fix-host.sh
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rxchanfix.sh
```

## 4. The fire (T3) - [FIRE-RECIPE.md](FIRE-RECIPE.md)

The H1 rung (role-0 record + beacon + arrived frames) with **one change**:
`rx_parse=2 rx_chan_check=0`. PASS = the per-frame decode line for the arrived
frame (and its `fc=… subtype=…`) **plus** the
`hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b …` line, with
page golden / state 1 / mask 0. A `bad-channel` refusal now means the channel
layout really did change (the strict mode is still on in the default, but the
fire passes 0) - record it; it is a full datum. One boot, one load, no retry;
recovery armed, human at the bench.

## 5. Honest limits

1. **The subtype is not in the refusal line** - `hdr[4] = 0xb0` is the total's
   low byte; the MPDU FC at payload+0x30 was not printed by the pre-fix build.
   116 B is plausible for an auth with IEs but long for a bare open-auth, so
   the recipe keys PASS to the *delivered* frame's `subtype 0x0b`, and the new
   build prints `fc=`/`subtype=` (and `frame=` on refusals) either way.
2. **The channel number is not in the message** on this boot; it is inferred
   from the AP plan (hostapd ch 6) and the host scan freq 2437. The parse no
   longer needs it; `freq=0/2437` in the delivered line is telemetry, not a
   delivery gate.
3. The h2role tree's H2 delta (`role_temp_write`) is inert at 0; this fire
   omits it (H1 line), so the record is the role-0 record (0x02000009) that
   kept the beacon in the H1 fire.
4. The artifact is a **host build**; the fire must verify the sha, size and
   param count **on the box** before the load. Nothing was fired here.
5. Inherited hard rules unchanged: UART read-only, recovery physical,
   never CA `0x400392F0`, never read `0x10161000`, no `rmmod`, one coherent
   boot per tuple.

## 6. Files

| file | content |
| --- | --- |
| [README.md](README.md) | lane summary, pins, deliverables |
| [LAYOUT.md](LAYOUT.md) | the corrected 48-byte RX-info layout + header decode + the ch-6 scan |
| [REPORT.md](REPORT.md) | this report |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the exact next bench fire |
| [patches/0001-rx-chan-check.patch](patches/0001-rx-chan-check.patch) | the 4-file delta vs the h2role tree |
| [src/](src/) | the corrected parse sources |
| [tools/decode_live.py](tools/decode_live.py) | live-block decoder + assertions |
| [tools/rx_chan_fix_selftest.c](tools/rx_chan_fix_selftest.c) + [tools/build-rx-chan-fix-host.sh](tools/build-rx-chan-fix-host.sh) | device-free KAT (89 checks) |
| [tools/build-rxchanfix.sh](tools/build-rxchanfix.sh) | reproducible base+delta build, pins, gates, KAT |
| [evidence/](evidence/) | regenerable outputs / pins |
