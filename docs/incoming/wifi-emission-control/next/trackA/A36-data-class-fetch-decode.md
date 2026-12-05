# A36 - the DATA-CLASS fetch gate decoded: the class-control instrument, the mgmt-vs-data comparison, and the per-STA TX-context fix

**Lane:** wifi-emission-control (bench reversal, track A), task A36 - **Phase-8 decoder for the
DATA-CLASS FETCH / PER-USER CONFIG wall** (after the A35 fire refuted the queue-key-only hypothesis).
**Host-only, read-only:** no router/SSH/fire/device contact, no driver-tree or fire-script edits,
no commit. This file is the only write.
**Date:** 2026-12-05 (capture: round291-a35, attended fire; plus round290-a33 and the 2026-11-28
dp-tuning fire for the cross-boot comparison).
**Evidence class:** box-side counters + firmware/pinned-artifact disassembly + the client's own
kernel/supplicant log; no on-air capture on this single-radio host.
**Markers:** [V] = verified against a named file/command/artifact (exact path/CA given);
[V*] = device-measured in an earlier attended lane and cited in the project reports;
[I] = inference from those facts; [U] = unknown (fail-closed, not guessed).

---

## 0. Answer in one paragraph

The A35 class control is **not a valid data-class probe as fired**: it uses the correct entry
encoding and publish sequence, but it was posted on user 0 with a **broadcast** frame at **t~58.4 s**,
i.e. *before* the client's AUTH (58.768 s), before user_add (58.990 s), before the STA user ring was
bound (61.479 s) and before the STA associated (61.569 s) - so the firmware's AP data-TX pump, which
schedules only queues already present in the VAP's per-peer/multi-user lists, had no reason to
schedule it; the result therefore cannot separate "data-class fetch is broken" from "the data path
was not live yet", and the historical 11-28 management-class COMPLETED datum is a different module
lineage/firmware/boot, not a same-boot control. The *valid* data-class failures are the post-assoc
unicast EAPOL entries (A33: user-0 cell `{0x8356f000, wptr=4, rptr=0}`; A35: user-1 cell
`{0x84007000, wptr=4, rptr=0}`), and the firmware decode shows the fetch decision happens **before
the ring is ever touched**: the AP TX pump (firmware CA 0x61F1C) reads the host TXQ count for each
(peer user, TID) and then submits a per-(user,TID) SMAC request through CA 0x8DB28, whose submission
is gated on the HAL having built a per-STA TX context; with the per-STA context absent the request
never reaches the MAC, so the 12-byte cell's device-consumed rptr never advances - this is upstream
of the entry class bits, of the TXQ bitmaps and of the completion consumer. The per-STA context is
exactly the vendor's post-assoc config family (H2D g0 id1 keys **0x07D1 / 0x07D3 / 0x07D4 / 0x07D5 /
0x07D7**) that our line never sends (`ap_mlme_user_cfg=0`), and the A35 fire's own read pack proves
it is absent: the associated user's firmware object has its nrates cell (user+0x29, written by the
0x07D5 worker) measured as **0x00**. The minimal fix is therefore the corrected per-STA TX-context
family, driver-side and default-off (one existing parameter, `ap_mlme_user_cfg=1`), with the bodies
filled per the vendor host builders decoded below and the 0x07D7 user-id offset bug corrected.

---

## 1. Fire identity and capture manifest

| item | value | evidence |
| --- | --- | --- |
| A35 wave | build/linux-kbuild/waves/round291-a35/ | fire.log |
| A35 module (fired) | deploy `d4db5479e176f686bee802466a4e8ff6611044c2ce211f1152b7ef38e3c7f122`, 579,240 B, 101 params; patch 0016 `ce61a310...` | fire.log; A35 doc sections 6-7 |
| A35 firmware | FIRMWARE.F1b.bin `bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4` | fire.log; build/fw-staged/FIRMWARE.F1b.bin.manifest.txt |
| A35 wrapper / rung (executed) | wrapper `8d642478...`; rung `304c870d...` | fire.log head; scripts/ |
| A35 intent (subset) | `data_tx_user=1` `data_tx=1` `data_tx_peer=1` `data_tx_ap_gate=1` `data_tx_recover=1` `data_tx_timeout_ms=2000` `ap_mlme=1` `ap_mlme_assoc_fix=1` `ap_mlme_notify_late=1` `ap_mlme_user_cfg=0` `txq_publish=1` | box-out.log:2-35; A28_GATE line |
| worker tree for the fired module | /home/shibbityshwab/stockparity/tree - hi5622_dp_txrx.c `4686b49d...`, hi5622_dp.c `56b09068...`, hi5622_data_tx.c `ee388bb8...` (A35 pins) | sha256sum; A35 doc section 7 |
| A33 wave (user-0 failure datum) | build/linux-kbuild/waves/round290-a33/ - user-0 cell {0x8356f000,4,0} | a28/dp_tx_status.txt |
| 2026-11-28 dp-tuning fire (mgmt-class datum) | module `175a4617...`, 251,924 B; TX COMPLETED, rptr 0->1, table {0x837ab000,1,1} | wifi-re-report/TABLES.md T37 |
| pinned firmware for the decode | FIRMWARE.bin `7fc87e20...`, CA = file offset + 0x40000; full decompiler dump at /home/shibbityshwab/fwruntime/dump.c | sha256sum; TOOLING.md |
| vendor host module for the builders | /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko (2.4.15, md5 1745ef77..., unstripped) | objdump/nm, CAs below |
| fire message-key table | opensource/docs/incoming/wifi-datapath/tables/firmware-config-keys.md (keys 0x07D1/2/3/4/5/7 -> worker CAs) | read |

**Read-pack files used:** round291-a35/{box-out.log, fire.log, a28/{dmesg.txt, dp_tx_status.txt,
data_tx_status.txt, dp_txq_table.txt, dp_rings.txt, dp_mac_ext.txt, rx_attrib.txt,
cfg80211_status.txt}, a33-early/*}; round290-a33/a28/dp_tx_status.txt; A34/A35 docs; the pinned
firmware dump; the vendor module disassembly; FRAME-SPECS.md / DATAPATH-REFERENCE.md / dp-tuning REPORT.

---

## 2. Part 1 - the class-control instrument, validated [V]

### 2.1 What `dp_tx_frame` actually submits

Implementation read in /home/shibbityshwab/stockparity/tree/hi5622_dp_txrx.c
(`hi5622_dp_tx_frame_store`, line 521; `dptx_build_frame`, line 477):

| writable value | built frame | FC | class (vap/tid/hdr/path) | length |
| --- | --- | --- | --- | --- |
| 1 | probe request (mgmt), DA=broadcast, BSSID=doc-example 02:00:68:69:35:01 | 0x0040 | vap 1 / tid 0 / hdr_flag **1** / path 0 | 32 B |
| 2 | null-data, DA=broadcast | 0x0048 | vap 2 / tid 0 / hdr 0 | 24 B |
| 3 | QoS-null, DA=broadcast | 0x00c8 | vap 2 / tid 0 / hdr 0 | 26 B |
| **4** | **broadcast ARP request** (LLC/SNAP 0x0806), DA=ff:ff:ff:ff:ff:ff, SA/addr3=BSSID | **0x0088 (QoS data)** | **vap 2 / tid 0 / hdr_flag 0 / path 0** | **60 B** |

Correction to A34/A35 text: `dp_tx_frame=4` posts a **60-byte** broadcast ARP (QoS-data) MPDU,
not 32 B; 32 B is the type-1 management probe request. The A35 fire's own `dp_tx_status` says so:
`last frame: type=4 mpdu_len=60 buf_devva=0x84298004 ring_index=0 tid=0 vap_type=2`
(a28/dp_tx_status.txt).

Submission sequence (lines 553-681): entry encode via `dp_txrx_txe_encode(entry, buf_devva, 60,
path 0, hdr_flag 0, tid 0, vap 2)` -> 8-byte ring entry at user-0/TID-0 ring index
`tx_tid_wptr[0]` -> `dptx_table_publish()` writes the packed producer index into dword1 of the
12-byte device-RAM cell (user 0, tid 0) at CA 0x01060850 and reads back all three dwords -> TXQ-table
publish for user 0 (block `0x524 + 0x40*0`, bitmap byte `table+0x10`) -> the frame is not retried.

The A35 fire's class-control entry is exactly that: `ring_index=0 tid=0 vap_type=2`, user-0 cell
ended `{0x8408b000, wptr=0x00000001, rptr=0x00000000}` (a28/dp_tx_status.txt "u0t0" row;
a28/dp_rings.txt tid-0 entry), TXQ `user0_flags=0x01`, tid0 `table{count=1 sn=0 bytes=60}`
(a28/dp_txq_table.txt).

### 2.2 What `dp_tx_complete_poll` actually measures

`hi5622_dp_tx_complete_poll_store` (hi5622_dp_txrx.c:1752): one-shot per module load; takes the last
posted TID (0 here), then polls the **user-0/that-TID 12-byte cell** for up to `tx_complete_ms`
(2000 ms), one snapshot per 25 ms; verdict = COMPLETED iff the cell's packaged distance
`idx_count(d[1]=wptr, d[2]=rptr, 64)` is 0, else POST-ONLY. It also records MAC +0x44/+0x4c and
the first 4 `tx_ba_info` dwords, but it does **not** read the BA-info ring for a real completion,
cannot tell "never fetched" from "fetched then dropped", and its only completion observable is the
device rptr in the cell. It cannot fail silently into COMPLETED: a read error leaves
pending=0xffffffff (verdict POST-ONLY).

A35 result: `POST-ONLY waited_ms=2000 pending=1 table={0x8408b000,0x00000001,0x00000000}`
(box-out.log:88; a28/dp_tx_status.txt). So the type-4 entry was posted and **not consumed within
2.0 s**.

### 2.3 Is it the same submission path as `hdtx_send`? - yes, for the data class [V]

`hdtx_send()` (hi5622_data_tx.c:384, A35 tree) calls `hi5622_dp_tx_data_post_user(ctx, tx_user,
slot->devva, mpdu_len, DP_TXRX_VAP_TYPE_2, 0u, 0u, ...)` (line 544-551) -> the same
`dptx_data_post_user()` -> same `dptx_table_publish_user()` -> same `dp_txrx_txq_publish()`.
Both produce the identical 8-byte entry class for a data frame: **vap_type 2 / tid 0 / hdr_flag 0 /
path 0**. So for the failing class the instrument is a genuine same-encoding/same-publish probe.

It is *not* the same as the failing case in four ways:

| difference | class control (A35) | failing unicast lane |
| --- | --- | --- |
| destination | broadcast ARP | unicast EAPOL-Key msg1 to the associated STA (fc 0x0208, 131 B) |
| firmware user / ring | user 0 (default/VAP user), user-0 ring | A33: user 0; A35: user 1 (STA AID, per-STA ring set) |
| timing | posted t~58.4 s, *before* AUTH/user_add/assoc; poll ends 61.452 s | A33/A35: after association, at the 4-way start (~62.5-66.6 s) |
| destination existence | none required (broadcast) | requires a live peer/user queue in the firmware |

### 2.4 Can POST-ONLY be explained by the instrument? - **yes, and for A35 it is** [V from timestamps]

Reconstructed A35 timeline from a28/dmesg.txt (box clock; rung = lineA-box.sh, wrapper =
assoc-final-fire-lineA.sh):

| t (s) | event | source |
| --- | --- | --- |
| ~51.9-54.9 | start_ap sequence, AP committed, AP-ENABLED | box-out.log AP evidence |
| ~56-58 | A33 early snapshots, then the rung's class-control section | lineA-box.sh |
| **~58.40** | **`echo 4 > dp_tx_frame` - inferred: poll log 61.452852 minus the 2.0 s wait minus the 1 s rung sleep** | a28/dmesg.txt:171 |
| 58.768251 | client AUTH posted by ap_mlme | a28/dmesg.txt:17 |
| 58.863041 | client ASSOC req parsed | a28/dmesg.txt:24 |
| 58.990705 | **user_add g0 id7 posted (STA firmware user created)** | a28/dmesg.txt:32 |
| 61.452852 | **class-control poll: POST-ONLY (waited 2000 ms)** | a28/dmesg.txt:171 |
| 61.479555 | **user-1 ring set bound + queue key armed** | a28/dmesg.txt:173-174 |
| 61.569651 | STA ASSOCIATED (first admission) | a28/dmesg.txt:177 |
| 62.5-66.6 | 4 EAPOL msg1 posts on user 1; recover/quarantine lines | a28/dmesg.txt:299,334 |

At the moment the class-control MPDU was published, the client had not authenticated, the STA's
firmware user did not exist, no per-STA ring was bound, and the STA had not associated. The firmware
AP data-TX pump decoded in section 3 schedules **per (peer user, TID) queues that are present in the
VAP's peer list / multi-user object** (firmware CA 0x61F1C walks `vap+0x17c` and `vap+0xacc`),
and for a broadcast frame it takes the VAP's multi-user path (`param_2+0xacc` -> user object).
Nothing guarantees that the VAP multi-user exists or is user 0 in this firmware (that mapping is
[U]), and even if it does, the data path the fix is about was not yet configured. **A POST-ONLY here
is exactly what the instrument should report even if the data path works perfectly**, so it does not
establish a data-class fetch gap.

Second instrument limit: the one-shot poll consumed the only 2 s observation window and reads only
the cell. It cannot distinguish a fetch-then-drop from a never-fetch, and the capture ring even
evicted the `DP tx_frame: type=4 ...` dmesg line (the post's own log line is absent from
a28/dmesg.txt while the poll line survives).

### 2.5 Re-reading the 11-28 management-class COMPLETED datum

wifi-re-report/TABLES.md T37: the 2026-11-28 01:00 fire (dp-tuning module `175a4617...`, 251,924 B)
posted **one 32 B broadcast probe request** (the `dp_tx_frame` type-1 mgmt class, vap 1/hdr 1) on
user 0/TID 0 through the same ring/table/TXQ-publish sequence and read
`COMPLETED (MAC) ... device rptr 0x00000001 == published wptr 0x00000001; table={0x837ab000,1,1}`
[V*]. That is a real and important datum: the DP-ring cell/table/wptr/TXQ mechanism can carry a
management-class entry to the MAC on this bench. But it is **not a same-boot, same-line,
same-firmware control** for A35: different module lineage (dp-tuning combined module, not the
A33/A35 stock-parity tree), different firmware (PD4 era, not F1b), different VAP/boot state, and a
management-class (vap 1/hdr 1) entry. It proves "the DP plumbing is not inherently dead"; it does
not prove "a data-class (vap 2/hdr 0) entry is fetched the same way".

### 2.6 Verdict and the corrected control

**Verdict: the class-control instrument is structurally valid (same data-class entry encoding, same
ring/table/TXQ-publish path as `hdtx_send`) but the A35 invocation is INVALID as a fetch test
(pre-association timing, user-0 broadcast queue, one-shot cell-only observation, no same-boot
mgmt-class reference). Its POST-ONLY must not be ranked as evidence against the data-class path.**
The data-class gap is independently established by the two post-assoc unicast failures (section 3/4).

**Corrected control (rung-only, no driver change, no extra boot cost):** in a fire that also sets
`data_tx_user=1` (so EAPOL unicast traffic uses user 1 and the user-0/TID-0 ring is otherwise idle),
*after* the "STA ... ASSOCIATED" line and the first EAPOL posts (e.g. at the start of the existing
RX-drain window, ~t>=63 s):

1. read `dp_tx_status` user-0 cell (`u0t0`) -> baseline wptr0/rptr0;
2. `echo 1 > dp_tx_frame` (mgmt-class: 32 B broadcast probe, vap 1/hdr 1);
3. short sleep (>=200 ms, the rung's frame gap), then `echo 4 > dp_tx_frame` (data-class: 60 B
   broadcast ARP, vap 2/hdr 0);
4. optionally one `echo 1 > dp_tx_complete_poll` (reports on the last tid 0 cell);
5. at the end of the run read `dp_tx_status`/`dp_rings` `u0t0` -> `{ring, wptr0+2, rptr}`.

Interpretation (the ring is FIFO per (user,TID), so a partial advance identifies the class):
- `rptr == wptr0+2` -> both classes fetched: the class/header bits are not the gate; the wall is
  the per-STA context/queue-key (H2/H5/H4);
- `rptr == wptr0+1` -> the **management-class entry was fetched and the data-class entry was not**:
  H3 (class/header-info) moves to leading;
- `rptr == wptr0` -> neither fetched: the AP pump/queue conditions, not the class bits, are the
  gate (H2/H4/H5 stand).

This costs two documented writes (`dp_tx_frame` 1 and 4, per-load budget 8) plus reads, keeps the
fix lane (user 1) untouched, and is a same-boot class A/B. It must not be run before the STA is
associated, and the EAPOL lane must stay on user 1 (`data_tx_user=1`) so the user-0 ring is clean.

---
## 3. Part 2 - management vs data: where the fetch stops

### 3.1 The working management path is NOT the DP-ring path [V]

The AP's auth/assoc/probe responses go through the H2D **frame-post** carrier `g0 id6`
(`hi5622_frame_post -> hap_tx_mgmt`, decoded in A29 section 5): firmware handler CA 0x601FC ->
class dispatch -> class-5 queue manager CA 0xBFE54 -> band class-5 queue (`smac_gate`:
`tx-q5 band+0xD78 head/count, band+0xE61 credit`) -> SMAC response builder CA 0x11C964 -> air.
That path never publishes a DP MSDU-ring cell or TXQ block. The A35 fire confirms it is healthy
(`auth_rsp_tx=1`, 10 mgmt TX-completion events, client ASSOCIATED; fire.log A28/A30/ASSOC gates).
So "mgmt works" in the A35/A33 fires says nothing about the DP-ring data fetch; only the 11-28
type-1 DP-ring entry is a DP-ring management-class datum, and it is cross-boot (section 2.5).

### 3.2 The data-class host path end-to-end (file/function/line) [V]

For a unicast EAPOL msg1 (131 B, fc 0x0208) the lane does:

1. `hdtx_send()` (hi5622_data_tx.c:384) builds the FromDS MPDU and picks the target user
   (A35 fix: STA AID via `data_tx_user=1`; peer ring bound by `hi5622_data_tx_peer_set`); post
   params are **vap_type 2, tid 0, hdr_flag 0** (line 544-551).
2. `dptx_data_post_user()` (hi5622_dp_txrx.c:1850) writes the 8-byte entry
   `{buf_devva, ctl=len|(vap 2<<20)}`, then `dptx_table_publish_user()` (line 445) writes the
   packed producer index into the device-RAM cell at `CA(table) + 12*(tid + 8*user)`
   (**user-1/TID-0 = CA 0x010608B0** for the A35 fix) and read-back-verifies dword0/dword1.
3. `dp_txrx_txq_publish()` (dp_txrx.c, section 7 of dp_txrx.h) writes the vendor queue state:
   timestamp u16 at table+0; per-user block `0x524 + 0x40*user`: per-TID u16 count, u16 start-SN,
   u32 bytes; bitmap byte at `table + 0x10 + user` (bit tid). Then `dma_wmb()`.
4. `hdtx_poll_user()` (A35 code) polls the **same cell** every 5 ms and frees a posted skb when the
   device rptr advances; 2000 ms timeout -> recover/quarantine (A32 semantics).

Measured A35: 4 posts on user 1, cell `{0x84007000, wptr=0x00000004, rptr=0x00000000}`,
`completed=0 timeouts=2 recovered=2 quarantined=4`, last frame 131 B fc 0x0208 eapol_msg=1
(a28/dp_tx_status.txt, a28/data_tx_status.txt). A33: same on user 0,
`{0x8356f000, wptr=4, rptr=0}` (round290-a33/a28/dp_tx_status.txt).

### 3.3 The gate is on the device side, and it is the firmware's per-(user,TID) SMAC request [V decode / I cause]

Pinned firmware: FIRMWARE.bin `7fc87e20...`, CA = file offset + 0x40000. Full decompiler dump at
/home/shibbityshwab/fwruntime/dump.c; raw disassembly cross-checked with
`build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump -D -b binary -m arm -M force-thumb
--adjust-vma=0x40000 FIRMWARE.bin`. (F1b differs from this pinned image only in the 30-byte D2H
deposit patch, CA 0x0C66B4/0x0C676E/0x1083A0 - see section 4, H6.)

**The AP data-TX pump.** `FUN_00061f1c` @ CA 0x61F1C is the AP downlink TX pump.
It is invoked by `FUN_0006279c` @ CA 0x6279C, which checks that the object's VAP type byte
`[vap+4]` is 2 (AP) and that the band object `[vap+0x4b8]` exists, then calls
`FUN_00061f1c(band, vap)`. The function pointer is installed by the boot/init path at CA 0x4895E
(raw: `ldr r3,[pc,#64]` -> literal 0x489a0 = 0x0006279d (= 0x6279c|Thumb); `str.w r3,[r0,#0xca4]`).
Per run the pump:

1. takes its queue lock (`FUN_000c1e0c(vap+0x4e0, 0x15, 0, ...)`), then calls the **per-user bind**
   `FUN_0008d19c(chip)` (section 3.4);
2. walks the VAP peer list (`vap+0x17c`) and, for peers flagged with the pending bit
   (`peer[0x204] & 0x80`), reads the host TXQ count for that peer's user and each TID via
   `FUN_0008d338(peer[0x1f] /*chip*/, *(u16 *)(peer+0x18) /*user*/, tid)` and sets the per-TID
   pending bitmap (`FUN_000a48ac`);
3. for the last non-empty TID of a peer it builds a small descriptor
   `{user, tid, count, first_tid, seq}` and calls `FUN_0008db28(band, descriptor, status)` -
   **the SMAC TX request**; then repeats for the VAP multi-user object (`vap+0xacc`) for
   broadcast/multicast using the same TXQ-count reader.

**The TXQ count reader.** `FUN_0008d338` @ CA 0x8D338 looks up the firmware user object
(`FUN_00094728(chip,user)`), checks the chip data-path state byte
`[chip_ctx+0x52f] & 0xf0 == 0x10`, checks the MSDU ring cell via `FUN_0008d2e6` (reads the
12-byte cell at `(tid + 8*user)*12` and returns wptr==rptr), then reads the host TXQ block. Raw
instructions at CA 0x8D3AC-0x8D3BE:

    add.w r0, r0, r6, lsl #6      @ r0 = user table pointer, r6 = user -> user*0x40
    cmp   r6, #127 ; 0x7f
    addwls r0, r0, #1316 ; 0x524  @ user<0x80 -> host TXQ block 0x524 + 0x40*user
    ldrh.w r0, [r0, r7, lsl #1]   @ r7 = tid -> u16 count at block + tid*2

(the `@` comment markers are normalised for readability; the raw objdump output uses `;`)

So the firmware reads **exactly the block our host writes** (0x524+0x40*user). The queue-key publish
of the A35 fix is visible to the firmware's count reader [V].

**The SMAC request submit.** `FUN_0008db28` @ CA 0x8DB28:
- looks up the firmware user object (`FUN_000d6a1e(user)`) - missing => log 0x6c7, return 100;
- gets the chip context (`FUN_000961ae(user_obj[0x1d])`) - missing => log;
- allocates a 0x310-byte request (`FUN_000bf128(0xd75,0x6d5,0,0x310)`);
- `FUN_000b80b0(user,tid,1)`; calls the **HAL request builder** via function-pointer dispatch
  `FUN_000b80d8(...)` (the HAL fills the per-STA TX descriptor); then `FUN_000b80b0(user,tid,0)`;
- **submission gate** (decompiled 0x8DB80-0x8DB94, mirrors raw):
  `if ((*(u16 *)(req + 0x22) & 0x3f80) != 0) { check user (req+0x92 & 0xfff) == user_obj+0x18
  and tid (req+0xa6 & 0xf); if match -> FUN_000b7474 + flags + FUN_000b89c4 (submit SMAC) }
  else { *status = (byte)(*(u16 *)(req + 0x22) & 0x80); }`
  - mismatch -> log 0x649 and no submit; empty request -> log 0x664 and no submit.
  The host sees none of these firmware OAM logs (they would be in the D2H g4 OAM stream, which the
  current decoder keeps as 0 frames).

=> The data-class ring entry is fetched by the SMAC **only after** this firmware pump built and
submitted a per-(user,TID) request. A frozen cell rptr is therefore an *upstream* observation: the
SMAC never began the ring walk. The entry's class bits (vap 2/hdr 0) are read by the MAC only after
the fetch starts, so the class encoding, the TXQ bitmap byte and the completion consumer cannot be
the first cause of a frozen rptr ([I], strongly supported by the code structure; see section 4/H3
for the one variant that survives).

### 3.4 The per-user bind and the one concrete offset difference [V]

`FUN_0008d19c` @ CA 0x8D19C runs once per pump pass and binds **one** allocated user:
- scans the authuser allocation bitmap: module ctx 0x00170e28, count at +0x6f0 = 0x92, bitmap
  pointer at +0x6f8 = 0x00118c6c (the same 146-bit authuser bitmap the fire's read-only
  `rx_attrib` probe reads: A35 `authuser bitmap[0]=0x00000003`, ids 0 and 1 allocated);
- finds one set bit (the decompiled loop takes the highest set bit of the lowest non-zero u32 - with
  bits 0 and 1 set it resolves to user 1 first);
- binds it to the SMAC:
  `FUN_0004986c(TXQ_devVA, 0, per_chip_obj, 0, (0x564 + 0x40*user) & 0xffff, 0)`;
  the TXQ devVA is the per-chip object `0x00167954 + chip*0x252C` field `+0x2524`, i.e. **the
  device VA the host sends with H2D key 0x0320** (raw: CA 0x8D1C8-0x8D1EE;
  `lsls r4,r4,#6 ; addw r4,r4,#1380 ; uxth r4,r4 ; str r4,[sp] ; bl 0x4986c`; the +1380 is 0x564).
  `FUN_0004986c` is the SMAC command primitive: it writes `{param3, param4, offset}` into the
  command block, sets the submit bit and waits (CA 0x4986C).

So the firmware's own queue-count reader uses **0x524 + 0x40*user** while the firmware's SMAC
per-user bind names **0x564 + 0x40*user** - a **one-64-byte-block difference**. DATAPATH-REFERENCE
section 2.3/2.4 already recorded the same pair as `[V offsets / U meaning]` ("one 0x40 block of
interpretation is missing; a 0x24-byte header + 148 blocks fits, so a base mismatch of 0x40 is
plausible but unproven"). [V offsets / U meaning]. Consequence if literal: the SMAC's per-user
queue window is the block the host fills for **user+1** (zeros for user 0 unless the next user has
traffic, zeros for user 1), so a SMAC that gates the fetch on its own queue state would never fetch
any user's data. This is H5 below. (Why the 11-28 management-class entry could still complete under
this reading is discussed in H3: the management-class class appears to bypass the per-user data
queue.)

### 3.5 The per-user TX/rate/security context family that our line never sends [V]

The vendor host installs a per-STA context on the firmware user object at association. Both halves
are decoded:

**Firmware readers** (key -> worker CA from
opensource/docs/incoming/wifi-datapath/tables/firmware-config-keys.md; decompiled/disassembled
shapes below; all write the firmware user object returned by the user lookup):

| key | worker CA | body size | firmware effect [V] |
| --- | --- | --- | --- |
| 0x07D2 | 0x083E25 | 32 B | body[0..1]=user; body[2]=state -> user+0x3D. Our line sends state 1 and 3 at assoc. |
| 0x07D5 | 0x083F4D | 0x90 B | body[0..1]=user; FUN_000fe504(user, body+2) HE handle; FUN_000fe48c(user, body+0x3C) VHT; FUN_000fe450(user, body+0x54) HT; body[0x80] -> user+0x29 (available-rate count); memcpy(user+0x2A, body+0x81, 12) legacy rates; body[0x8D] -> user+0x20 |
| 0x07D1 | 0x087C55 | 16 B | body[0..1]=user; body[7] -> user+0x3A (assoc state); body[8]/[9] -> rate/MPDU params; body[2]/[3] -> bandwidth fields; body[4..6] protocol modes; body[10] PMF flag; body[11] user state; body[12] bit0 |
| 0x07D3 | 0x082F51 | 4 B | body[0..1]=user; body[2] -> user+0x25E (MPDU-info depth) |
| 0x07D4 | 0x0A15A9 | 8 B | resolves the user by the 6-byte MAC in body[0..5]; sets user+0x26 (security-port init) |
| 0x07D7 | 0x083EF5 | 16 B | body[12..13]=user; 12-byte cap blob body[0..11] -> user+0x44; body[0] bit4 fed to FUN_000a4780; FUN_0004efd0(user) |

**Vendor host builders** (hi5622v100_wifi.ko 2.4.15, unstripped; `nm -S` + `objdump -d`; all send
through `hmac_config_send_event(vap, key, len, body)`; the body layouts match the firmware readers
byte-for-byte):

| builder | CA | key / len | body layout [V] |
| --- | --- | --- | --- |
| `hmac_config_user_cap_syn` | 0x63344 | 0x07D7 / 16 B | [0..11] = user+0x44 (12-byte cap blob); [12..13] = assoc_id; [14..15] = 0 |
| `hmac_config_user_rate_info_syn` | 0x633E8 | 0x07D5 / 0x90 B | [0..1] = assoc_id; [2..0x3B] HE handle; [0x3C..0x53] VHT handle; [0x54..0x7F] HT handle; [0x80] = user+0x29 (nrates); [0x81..0x8C] = user+0x2A (supported rates); [0x8D] = user+0x20 |
| `hmac_config_user_info_syn` | 0x634C4 | 0x07D1 / 16 B | [0..1] = assoc_id; [2] = user+0x53 (cur bw); [3] = user+0x54 (avail bw); [4]/[5]/[6] = user+0x22/0x20/0x21 (protocol modes); [7] = user+0x3A (asoc state); [8]/[9] = user+0x3B/0x3C; [10] = (user+0x44>>4)&1; [11] = user+0x3D; [12] bit0 = (user+0x57>>6)&1 |
| `hmac_config_user_mpdu_info_depth` | 0x635CC | 0x07D3 / 4 B | [0..1] = assoc_id; [2] = user+0x7BC (depth) |
| `hmac_init_user_security_port` | 0x6387C | 0x07D4 / 8 B | [0..5] = user+0x12..0x17 (STA MAC); [6..7] = 0 |

Call order in the vendor AP path [V host]: `hmac_process_assoc_rsp_user_sync` (module CA 0x547A8)
calls cap_syn (0x07D7) at 0x547CC -> info_syn (0x07D1) at 0x547E0 -> rate_info_syn (0x07D5) at
0x547F4 in strict sequence; `hmac_ap_up_update_sta_user` (0x4C380 region) also calls cap_syn at
0x4C3B0 and info_syn at 0x4C460; the security-port init (0x6387C) is called from 0x50238 and the
mpdu-depth builder (0x635CC) from 0x4D2D4 / 0x552D8. I.e. the vendor sends the whole family **at
association**, after the user record exists.

**Our line sends none of it** when `ap_mlme_user_cfg=0` (the A35 fire's intent; a28/identity.txt):
the assoc flow posts only `ap_mlme_user_add` (g0 id7) and two `0x07D2` state syncs
(a28/dmesg.txt:32, 175-176, 187, 207; A30 flow). The driver *does* contain a placeholder builder
`hap_post_user_cfg()` (hi5622_ap_mlme.c:485, gated by the existing parameter) but it is wrong in
three ways for a real install: (a) every body is zero beyond the leading AID; (b) it puts the user
id at body[0..1] for all keys - for 0x07D7 the user id belongs at body[12..13]; (c) the 0x07D4 body
must be the STA MAC (6 bytes), not an AID.

**Measured proof the context is absent on the bench [V]:** the A35 read pack's read-only authuser
probe prints, after the association:
`authuser id=1 obj=0x001270a0 b29=0x00 b204=0x13 w240=0x00000000 w244=0x00004bce b25f=0x00`
(a28/rx_attrib.txt). **CORRECTION (A37 R1 / audit a37-verify M2):** this `b29` is the DECIMAL
+29 byte at user-object **+0x1D** (the probe reads the word at obj+0x1C and shifts) - it is NOT
the 0x07D5 nrates cell, which is at **user+0x29** (hex; firmware CA 0x083F84-0x083F8A:
`ldrb [body,#128]; adds r0,#42; strb [r0,#-1]`; vendor builder 0x633E8 `ldrb [user,#41]`).
The A35 value 0x00 is therefore not a measurement of the rate context; the true +0x29 cell
value before the fix is [U]. The A37 R1 witness reads the word at user+0x28 and takes byte 1
(user+0x29), expected **0x0C** = 12 rate bytes for this client (assoc IE id1 len 8 + IE id50
len 4). The same probe shows the user table/stride/base (count=0x92 stride=0x388
base=0x00126d18) and the authuser bitmap ids 0/1. So H2 is not only "we do not send the family"
(code [V]) but "the firmware user object provably lacks the context after association" (measured
[V]). Whether the firmware TX request builder requires it remains [I] pending the fix fire.

### 3.6 Synthesis: where the data-class fetch stops

The chain is: host ring entry + cell wptr + TXQ block (all published, verified) -> **firmware AP TX
pump** reads the TXQ count for the peer user/TID (works) -> builds the per-(user,TID) SMAC request
**with the HAL/user-object per-STA context** -> submit gate in CA 0x8DB28 -> SMAC DMA walks the
MSDU ring / writes the consumed index to the cell. The two post-assoc failures froze at the cell
rptr, and the firmware code puts every failure mode that can freeze it **before** the ring walk:
missing user object, missing chip state, HAL request build failure (no per-STA rate/security
context), user/tid mismatch in the built request, or the SMAC queue bind offset. The management-
class DP completion of 11-28 shows the ring mechanism itself is fine; the data-class difference is
the per-STA context the vendor installs at association and we do not.

---
## 4. Part 3 - ranked hypotheses, refutations and discriminators

| # | hypothesis | verdict | evidence / refutation | minimal discriminating read or control |
| --- | --- | --- | --- | --- |
| **H1** | queue-key mismatch: data posted on user 0 instead of the destination STA's firmware user (A34's leading hypothesis) | **REFUTED as the whole answer** [V] | A35 bound user 1 and posted 4 EAPOL there: `u1t0=ok{0x84007000, wptr=4, rptr=0}` (a28/dp_tx_status.txt) - still no fetch. A33 user-0 FIFO + A35 user-1 FIFO both frozen. | (already run; keep `data_tx_user=1` in the fix fire) |
| **H2** | **the per-STA TX/rate/security context family (0x07D1/3/4/5/7) is never sent, so the firmware user object has no per-TX context and the SMAC request for data class is never valid** | **LEADING** [I cause / V gap] | Vendor host sends the family at assoc (section 3.5); our line sends only user_add+0x07D2 (`ap_mlme_user_cfg=0`); the A35 read pack's `b29=0x00` is a different byte (user+0x1D, decimal +29) - the true user+0x29 nrates cell was never measured pre-fix [U], so the gap is the [V] code absence of the family, not a measured-zero cell; the firmware TX request submit is gated on the built request (CA 0x8DB28) which is built from the user object. The mgmt class has its own g0 id6/class-5 path and would not need this context - explaining the mgmt-vs-data asymmetry. | **Fire the H2 lever** (`ap_mlme_user_cfg=1` with corrected bodies): PASS-STEP = EAPOL msg1 fetch/completion + client EAPOL-Key RX. Read-only pre-witness: the A37 R1 witness at user+0x29 (expected 0x0C after the family posts; the rx_attrib b29 number is NOT this cell). |
| **H3** | data-class entry encoding/fetch gate: vap 2 / hdr_flag 0 / path 0 forms a combination the SMAC/HAL rejects before consuming the ring | **OPEN, second** [I] | The firmware pump does not inspect the ring entry ctl bits at all (it schedules by host TXQ count only), so a class gate would have to be inside the SMAC/HAL after the request; a HAL reject that rolls back / never starts the DMA can leave rptr frozen. The 11-28 mgmt entry (vap 1/hdr 1) completed; no data-class entry has ever completed on this bench. Counter-evidence: vap 2/hdr 0 is the vendor's own data-frame convention [V host builder], so a blanket reject is implausible; the variant that survives is **missing ctl[15]/ctl[19:16] header-info** the vendor sets when a per-frame TX-info pointer exists (dp_txrx.h [V ctl bits / I mapping]). | same-boot type-1-then-type-4 control (section 2.6): `rptr == wptr0+1` proves H3. If H3 confirmed, next decode is the ctl-bit/header-info mapping from the vendor data-frame builder; a type-5 instrument with hdr_flag=1 + header-info nibble is the follow-up control. |
| **H4** | the AP TX pump is never invoked, or not for our peer, because the firmware-internal trigger is missing | **OPEN, lower** [I] | The pump is a VAP callback (FUN_0006279c installed at [obj+0xca4] CA 0x4895E) invoked by firmware events we cannot see; the A35 fire's keepalives/mgmt posts do not prove it ran. | read the firmware OAM log stream after the EAPOL window (D2H g4 / the fire-A log-store reads at 0x407D01B4+); a pump that ran and rejected shows 0x664/0x649/0x6c7/0xa3 ids, a pump that never ran shows none. Add the OAM ids to the read pack (read-only). |
| **H5** | TXQ per-user block offset: firmware SMAC bind uses 0x564+0x40*user while the host writer and the firmware count reader use 0x524+0x40*user (one 64-byte block) | **OPEN** [V offsets / U meaning] | section 3.4; DATAPATH-REFERENCE 2.3/2.4 already flagged it. If the SMAC gates the fetch on its bind window it reads the next user's block (zeros) and never fetches. | default-off param test: also publish the user's per-TID queue state at `0x564 + 0x40*user` (host-DRAM only, range-checked) and fire once; fetch starting = H5 confirmed. |
| **H6** | F1b firmware data-path regression | **REFUTED** [V] | F1b changes exactly 30 bytes at CA 0x0C66B4 / 0x0C676E / 0x1083A0 (D2H deposit emit loop + cave); the TX pump/count/request/bind code is at CA 0x61F1C / 0x6279C / 0x8D338 / 0x8D19C / 0x8DB28 - untouched (build/fw-staged/FIRMWARE.F1b.bin.manifest.txt). | - |
| **H7** | pre-MAC-arm posting / boot IPv6 stall | **REFUTED for A35** [V] | `data_tx_ap_gate=1`, IPv6 disabled, posts after AP ready, `preattach=0` (a28/data_tx_status.txt); `ap_ready=1`, `stalled=0`. | - |
| **H8** | MAC role-5 tail TX enables (+0x5c/+0x6c = vendor-live 4) unprogrammed | **REFUTED** [V] | A35 read pack `dp_mac_ext`: +0x5c = 0x00000004, +0x6c = 0x00000004 - the vendor-live values are already present on our boot (firmware/MAC-written); no missing host write (a28/dp_mac_ext.txt). | - |
| **H9** | EAPOL/firmware data classification drops the frames | **REFUTED** [V] | no data entry was ever consumed (rptr 0); the EAPOL classification is host-side (msg1 posts counted, `eapol posts=4`); nothing reached the classification stage. | - |
| **H10** | completion consumer gap (tx_ba_info / D2H core-g0-id0) is the cause | **REFUTED as cause; still a real host gap** [V] | the cell rptr itself is frozen (not just a host counter) and `txba[0..3]` are all zero in the A35 poll; the client sees no EAPOL. Downstream of the fetch. | - |
| **H11** | the A35 class-control datum means "user-0 data class also fails" | **REFUTED as an instrument reading - it is not a valid probe as fired** [V timestamps] | posted t~58.4 s, before AUTH (58.768), user_add (58.990), user-1 bind (61.479) and ASSOCIATED (61.569); a user-0 broadcast entry has no live peer/multi-user path it can rely on; one-shot cell-only poll; no same-boot mgmt reference. | corrected control in section 2.6 (type-1 then type-4, after assoc). |

**Ranking:** H2 (leading) > H3 (second, class/header-info variant only) > H5 (offset, [U] meaning) >
H4 (pump trigger) > H10 secondary host gap. H1/H6/H7/H8/H9/H11 are refuted or instrument-invalid.

---

## 5. Recommended minimal fix (driver-side, default-safe, param-style)

**Fix:** implement the vendor's per-STA TX context family correctly behind the existing
`ap_mlme_user_cfg` module parameter (default 0 = accepted line byte-identical; the parameter is
already counted in the 101-param set, so the A28 gate's param count does not change). The driver-side
change is one function (`hap_post_user_cfg()`, hi5622_ap_mlme.c:485) plus the assoc call site that
already exists (line 910-918) - no new device register, no new firmware message outside the proven
g0 id1 config-event carrier, no change to `data_tx_user` or to the accepted dp_setup program.

Bodies to build at association (AID = `aid`; STA MAC = `req.sa`; rates = the Supported-Rates IE
and Extended Supported-Rates IE from the client's assoc request; AP = band 0, 20 MHz HT20 fixture):

| frame | body (vendor-decoded layout, section 3.5) |
| --- | --- |
| 0x07D7 user_cap_syn (16 B) | [0..11] = 12-byte per-user cap blob (from the client's HT/VHT/HE cap IEs; zeros are acceptable for a first install - the firmware copies them into user+0x44); [12..13] = AID; [14..15] = 0. **Do not** put the AID at [0..1]. |
| 0x07D1 user_info_syn (16 B) | [0..1] = AID; [2] = cur bandwidth (0 = 20 MHz / legacy); [3] = avail bandwidth; [4..6] = protocol modes (legacy=0/HT=1 per the AP fixture; zeros safe); [7] = assoc state (ASSOC=3); [8..9] = 0; [10] = PMF flag (0; PMF off on this WPA2 fixture); [11] = 0; [12] = 0. |
| 0x07D5 user_rate_info_syn (0x90 B) | [0..1] = AID; [2..0x53] HE/VHT handles = 0 (vht_cap=0 / ht_mode=0 line; the client's legacy + HT20 rates are carried below); [0x54..0x7F] HT handle = 0 or the HT20 MCS set if parsed; [0x80] = number of legacy rates (from the assoc Supported Rates/Extended Supported Rates IEs); [0x81..0x8C] = the legacy rate bytes (802.11 rate codes 2/4/11/22/12/18/24/36/48/72/96/108); [0x8D] = protocol mode (0 = legacy). |
| 0x07D3 user_mpdu_info_depth (4 B) | [0..1] = AID; [2] = MPDU-info depth. The vendor value comes from its user object +0x7BC; unknown for hi5622 - post 0 (the firmware writes user+0x25E=0; if the fire shows the field matters, decode the value separately). |
| 0x07D4 init_user_security_port (8 B) | [0..5] = STA MAC; [6..7] = 0. |

Post order: after the existing `user_add` + `0x07D2` state-3 posts (the vendor's AP assoc path
sends cap -> info -> rate after the user exists). Keep the existing 100 ms frame-gap / one-post-per-
idea carrier. Fail-closed: a refused post increments the existing counter and does not abort the
lane (the accepted line at `ap_mlme_user_cfg=0` is untouched).

**Why this and not the alternatives:** H3 is still open but cannot be fixed blindly (we do not know
which ctl bit would be missing, and the vendor's own data encoding is the one we already use); H5 is
a [U]-meaning host hack that can create phantom queues for the next user; H4 needs an OAM-log
read-out first; H10 is downstream. H2 is the only candidate that is (a) a proven host-side parity
gap, (b) measurable on the bench today (user+0x29 = 0), (c) immediately fixable driver-side with a
default-off parameter and a fully decoded body layout. A firmware patch is **not** justified: nothing
in the decode says the firmware skips a correctly-keyed and correctly-contexted data entry; the
firmware-side code is the *consumer* we are failing to feed.

**Not in this fire (one idea per fire):** H3's header-info variant, H5's shadow publish, H8 (already
refuted), H4's OAM decode. The corrected class control (section 2.6) rides along because it is
read-only in effect, uses a ring (user 0) disjoint from the fix lane (user 1), and costs no extra
boot time.

---
## 6. Fire plan - one attended ENTRY-WITNESS F1b fire (A36-F1) with the fix

**Line:** the A35 line (module base d4db5479.../101-param lineage) + the corrected-family module
(new build, still 101 params) + `data_tx_user=1` + `ap_mlme_user_cfg=1`; one cold boot, one
module load, no rmmod; recovery door armed, bench link PASS, UART read-only. Keep the A28/A30/A33/A35
gates and verdict blocks unchanged. Wave: build/linux-kbuild/waves/round292-a36/ (owner).

### 6.1 Required build/line changes (owner-side)

1. hi5622_ap_mlme.c: correct `hap_post_user_cfg()` bodies per section 5 (size table already
   correct: 16/16/0x90/4/8); keep the g0 id1 cfg-event carrier; keep it behind
   `ap_mlme_user_cfg`.
2. Rung (lineA-box.sh, owner edit): move the class-control block to **after** the STA association
   and the first EAPOL posts (e.g. right after the "A28 ENTRY WITNESS" section or at RX_DRAIN
   start), and run the corrected pair: read `dp_tx_status` u0t0 baseline -> `echo 1 > dp_tx_frame`
   -> >=200 ms -> `echo 4 > dp_tx_frame` -> one `echo 1 > dp_tx_complete_poll` -> final
   `dp_tx_status` / `dp_rings` capture.
3. A28 gate: add `data_tx_user=1` (already), `ap_mlme_user_cfg=1`; expected params still 101;
   module sha updated to the new deploy sha; F1b image identity `bac39a19...` unchanged (no
   firmware change).
4. Read-only H2 witness, two samples (right after user_add/assoc and after the family posts):
   `cat $P/rx_attrib | grep authuser` -> record `id=1 ... b29=` (user+0x29 = nrates). Optional
   additional devmem reads of user+0x2A..0x35 (rates) with the rung's existing reader
   (`$READER`; fw-RAM CA -> phys = 0x406B8000 + CA per the probe's own header, user-1 object
   CA 0x001270a0 -> phys 0x407DF0A0).
5. Post-run read pack: data_tx_status, dp_tx_status (u0t0 AND u1t0), dp_txq_table, dp_rings,
   dp_mac_ext, full dmesg, client kernel log/supplicant (windowed).

### 6.2 PASS / PARTIAL / FAIL / INVALID

- **ENTRY WITNESS (mandatory for a valid read):** user-1 cell at CA 0x010608B0 with ring != 0 and
  wptr >= 1; plus the `ap_mlme_user_cfg=1` posts visible as `frame post 'ap_mlme_user_cfg'`
  lines (5) and the authuser `b29` transition 0 -> nonzero after the family posts. No entry
  witness or no family posts -> **INVALID**.
- **PASS-STEP:** `data_tx_status` completed >= 1 AND eapol tx >= 1 AND msg1 >= 1, **AND** the
  client supplicant/kernel log shows an EAPOL-Key RX witness in the same windowed log.
- **PASS-FULL:** `CTRL-EVENT-CONNECTED` (4-way completes; implies msg1/msg3 completed and
  msg2/msg4 received).
- **PARTIAL-TX:** user-1 cell rptr advances / completed >= 1 but the client still shows no
  EAPOL-Key RX -> next wall is on-air/rate/RX, not the fetch (record, no retry in the same boot).
- **FAIL:** user-1 rptr still 0 and no client EAPOL-Key line -> H2 refuted; use the same fire's
  class-control result to pick H3 (rptr advanced by exactly the type-1 mgmt entry) or H4/H5
  (rptr unchanged), then next decode.
- **INVALID:** any A28/A30/A33/A35 gate failure (module sha/size/params, F1b identity, page golden
  0x86807fef/7/2/0xabcd, mask CA 0x400008=0, staging 0), `AP_START=OK` absent, assoc/entry
  witness missing, class control not executed/recorded, non-empty post-run data_tx_status absent.
- **STOP rules:** unchanged from A33/A35: no reload/reset in the session; a failed table read-back
  closes the lane; page/mask drift -> stop; H2D refusals beyond the liveness stub, heartbeat stop,
  SError/panic -> stop; one completion poll per load.

### 6.3 Expected observations (before -> after)

| instrument | A35 (before) | expected with the corrected family |
| --- | --- | --- |
| authuser id=1 b29 (nrates) | 0x00 | nonzero after the 0x07D5 post (direct H2 witness) |
| data_tx_status | posts=4 completed=0 eapol tx=0 msg1=0; u1t0 wptr=4 rptr=0 | completed>=1, eapol tx>=1, msg1>=1; u1t0 rptr>0 |
| dp_tx_status u1t0 | {0x84007000,4,0} | {ring, 4, >0}; u0t0 class-control pair readable |
| class control (type1 then type4) | invalid as fired (pre-assoc) | after assoc: rptr==wptr0+2 -> class not the gate; +1 -> H3; +0 -> H2/H4/H5 |
| client | associated, deauth after 4-way timeout, zero EAPOL-Key lines | EAPOL-Key RX; CTRL-EVENT-CONNECTED on PASS-FULL |

---

## 7. Risks and honest limits

1. **H2 is [I] as the cause** even though the gap is [V]: the HAL request builder behind
   `FUN_000b80d8` is an indirect call into the HAL layer and was not decompiled; the exact
   per-STA field the request needs is inferred from the vendor's family semantics and the
   zero-measured user object. The fire is the discriminator; PASS-STEP validates it.
2. **Zero/partial bodies may not be a valid install.** 0x07D5 is the critical one; its legacy-rate
   bytes [0x81..0x8C] and nrates [0x80] are deterministic from the client's assoc IEs, but the HT
   handle (0x54..0x7F) and HE/VHT handles are left zero because the line runs `ht_mode=0
   vht_cap=0`. If the firmware's rate-table validator rejects a zero HT handle, the family post
   may be ignored (the firmware logs an OAM id the host cannot currently see). This is the main
   residual risk; the authuser b29 witness tells us whether the 0x07D5 worker applied the body
   (b29 changes) or not.
3. **0x07D3 / 0x07D7 values are unknown** (vendor user-object fields +0x7BC / +0x44). For the first
   fire they are posted with the decoded layout but zero payload; if the fire shows the family was
   applied and the fetch still fails, the next decode is the 0x07D3 depth value and 0x07D7 cap blob.
4. **Class-control timing in the new fire** must be after association; if the owner cannot move it,
   it stays invalid and the fire's class answer is [U].
5. **The 0x524 vs 0x564 offset** (H5) remains [U]-meaning; it is not fixed in this fire (one idea
   per fire). If H2 fails and the class control shows rptr unchanged, H5 is the next one-idea test.
6. **Boot/board variance** (the bench has the class-A/C boot lottery) can invalidate a run; the
   standard A28/A35 gates cover it.
7. **No on-air capture**: PASS-STEP relies on the client's own EAPOL-Key RX witness (the receiver is
   the witness); a box-side completion is not an air proof.
8. **The reference-family source is a newer generation** (hi1105) and was *not* used to copy bodies:
   the bodies above are decoded from the pinned hi5622 firmware readers and the shipped hi5622
   vendor host builders (same generation), cross-matched key to key; the reference source only
   corroborates the message family's role at association.

---

## 8. Evidence index / regeneration

Capture (read-only):

    build/linux-kbuild/waves/round291-a35/{fire.log,box-out.log,a28/,a33-early/,scripts/}
    build/linux-kbuild/waves/round290-a33/a28/dp_tx_status.txt

Measured state / quotes:

    grep -n 'A35 CLASS CONTROL' -A5 build/linux-kbuild/waves/round291-a35/box-out.log
    grep -n -E 'A34 data-tx user|tx_complete_poll' build/linux-kbuild/waves/round291-a35/a28/dp_tx_status.txt
    sed -n '1,5p' build/linux-kbuild/waves/round291-a35/a28/data_tx_status.txt
    cat build/linux-kbuild/waves/round291-a35/a28/dp_mac_ext.txt | head -8
    cat build/linux-kbuild/waves/round291-a35/a28/rx_attrib.txt | grep authuser
    grep -n -E 'tx_complete_poll|user 1 bound|ASSOCIATED|user_add' build/linux-kbuild/waves/round291-a35/a28/dmesg.txt

Driver code read for this report (worker tree, read-only):

    /home/shibbityshwab/stockparity/tree/{hi5622_dp_txrx.c,hi5622_data_tx.c,hi5622_dp.c,
      dp_txrx.c,dp_txrx.h,hi5622_ap_mlme.c}
    # instrument: hi5622_dp_txrx.c dptx_build_frame:477, hi5622_dp_tx_frame_store:521,
    #   hi5622_dp_tx_complete_poll_store:1752, dptx_data_post_user:1850,
    #   hi5622_dp_tx_data_user_bind:2050; data lane: hi5622_data_tx.c hdtx_send:384, post:544;
    #   user family placeholder: hi5622_ap_mlme.c hap_post_user_cfg:485, call site:910.

Firmware decode (read-only in place; Ghidra dump + objdump):

    OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    FW=/home/shibbityshwab/firmware-rescue/FIRMWARE.bin           # sha 7fc87e20...
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d190 --stop-address=0x8d340 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d338 --stop-address=0x8d3cc $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x61f1c --stop-address=0x62a00 $FW
    # decompiler dump: /home/shibbityshwab/fwruntime/dump.c
    #   FUN_00061f1c pump; FUN_0006279c callback; FUN_0008d338 count read;
    #   FUN_0008d19c bind; FUN_0008d2e6 ring-empty test; FUN_0008db28 SMAC request;
    #   0x07D2/0x07D5/0x07D1/0x07D3/0x07D4/0x07D7 workers (CA table in section 3.5)
    # key table: opensource/docs/incoming/wifi-datapath/tables/firmware-config-keys.md

Vendor host builders (read-only in place; unstripped 2.4.15 module):

    KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
    NM=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-nm
    $NM -S -C $KO | grep -E 'hmac_config_user_(cap|info|rate|mpdu)|hmac_init_user_security_port'
    $OBJ -d --start-address=0x63344 --stop-address=0x63a00 $KO   # 0x07D7/0x07D5/0x07D1/0x07D3 bodies

Prior context: **A34-data-tx-completion-decode.md** (the queue-key decode this continues),
**A35-data-tx-user-fix.md** (the fired fix and its FAIL gate), **A33-eapol-tx-fix.md** (the fired
line), **A29-assoc-rsp-decode.md** (g0 id6 mgmt path + firmware class dispatch),
**wifi-datapath-rev/DATAPATH-REFERENCE.md** sections 2.3/2.4 (TXQ object model, 0x524/0x564 note),
**wifi-dp-tuning/REPORT.md** (TXQ publish decode), **wifi-re-report/TABLES.md** T37 (11-28 mgmt-class
COMPLETED datum).

---

## 9. Honest claim table [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| `dp_tx_frame=4` posts a 60 B broadcast ARP with vap 2/tid 0/hdr 0 on user-0/TID-0 and the same entry/publish path as `hdtx_send` | [V] | source (hi5622_dp_txrx.c:477-681; hi5622_data_tx.c:544-551) + A35 `dp_tx_status` last-frame row |
| `dp_tx_complete_poll` is one-shot, cell-rptr-only, cannot separate fetch-then-drop from never-fetch | [V] | source (hi5622_dp_txrx.c:1752-1836) |
| the A35 class control was posted ~58.4 s, before AUTH/user_add/user-1 bind/ASSOCIATED, so its POST-ONLY is instrument-consistent even if the data path works | [V] | dmesg timestamps (a28/dmesg.txt:17,32,171,173,177) + rung order (scripts/lineA-box.sh) |
| the 11-28 01:00 management-class DP entry completed after the TXQ publish (rptr 0->1) | [V*] | wifi-re-report/TABLES.md T37 (device-measured, earlier lane) |
| the 11-28 datum is not a same-boot/same-line control for A35 | [V] | module/firmware/boot identity in TABLES.md vs round291 fire.log |
| the firmware AP TX pump schedules data only via per-(user,TID) SMAC requests built from the firmware user object, gated at CA 0x8DB28 | [V decode] | firmware decompile/objdump cited above; would be overturned by a Ghidra/HAL decode showing the gate is elsewhere |
| the firmware queue-count reader reads the host TXQ block at 0x524+0x40*user (matching our writer) | [V] | raw instrs CA 0x8D3AC-0x8D3BE |
| the firmware SMAC bind names 0x564+0x40*user (one block above) | [V offsets / U meaning] | raw instrs CA 0x8D1C8-0x8D1EE; DATAPATH-REFERENCE 2.3/2.4; semantics [U] |
| the vendor host sends 0x07D1/3/4/5/7 at association with the layouts given | [V host module] | objdump/nm CAs above; cross-generation role [I] |
| our line does not send the family at `ap_mlme_user_cfg=0` | [V] | A35 intent (a28/identity.txt; box-out param list) + assoc dmesg (only user_add + 0x07D2) |
| the STA firmware user object's true 0x07D5 nrates cell (user+0x29) value before any family post | [U] (historical reading invalidated) | a28/rx_attrib.txt authuser id=1 b29=0x00 is the user+0x1D byte (decimal +29), NOT the +0x29 nrates cell (A37 R1 / audit a37-verify M2); the true cell was never measured pre-fix; the R1 witness (word at +0x28, byte +0x29) expects 0x0C for this client |
| H2 (missing family) is the cause of the data-class non-fetch | [I] | leading after H1/H8/H6/H7/H9 refutations; would be overturned by a PASS-less fire with the family installed and the authuser b29 witness moved |
| H3 (class/header-info) is a live second | [I] | the pump does not inspect entry ctl bits, so a class gate would sit in the SMAC/HAL after the request; the same-boot type1/type4 control decides |
| H4 (pump not triggered) | [U] | needs the firmware OAM log read-out; no host-visible counter yet |
| H5 (0x524/0x564 mismatch) | [U meaning] | offsets [V]; whether the SMAC gate uses the bind window is unknown |
| the data fetch stops upstream of the MSDU ring walk (frozen rptr = no request/fetch) | [I, strong] | code structure; the one variant not excluded is an SMAC reject that never starts the DMA (H3) |
| PASS-STEP needs the client's EAPOL-Key RX witness (no on-air capture) | [V*] limit | prior fires' evidence class |
