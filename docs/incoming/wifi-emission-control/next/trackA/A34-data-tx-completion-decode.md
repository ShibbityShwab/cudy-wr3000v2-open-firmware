# A34 - the data-class TX completion wall: where the posted EAPOL entries stop, and the minimal fix

**Lane:** wifi-emission-control (bench reversal, track A), task A34 - **Phase-8 decoder for the
DATA-CLASS TX COMPLETION wall**. **Host-only, read-only:** no router/SSH/demo/fire contact, no
driver-tree or fire-script edits, no commit. This file is the only write.
**Date:** 2026-12-05 (round290-a33 capture, attended A33 fire; see fire.log).
**Evidence class:** box-side counters + the client's own kernel/supplicant log (the client is the
receiver witness). There is **no on-air capture** on this single-radio host; every "on air" statement
below is therefore client-RX or box-counter, never monitor-radio.
**Markers:** [V]/[V*] = verified against a named file/command/artifact (exact path given), [I] =
inference from those facts, [U] = unknown (fail-closed, not guessed).

---

## 0. Answer in one paragraph (where the completion stops)

The four EAPOL-Key msg1 data frames leave hdtx_send() and land in the device-visible per-(user,TID)
MSDU-info ring, and the host publishes both the packed producer index (cell +4) and the vendor
TXQ-table queue state: the **device never consumes them** - the 12-byte ring-descriptor cell for
(user 0, TID 0) at CA 0x01060850 ends the run as {ring devva 0x8356f000, wptr 0x00000004,
rptr 0x00000000} and the last-frame status prints rptr=0x0000 wptr=0x0004 [V capture]. The same
cell/table/TXQ-publish mechanism *did* complete a management-class ring entry (a broadcast probe
request, VAP type 1) in the 2026-11-28 dp-tuning fire [V* ledger], so the table wiring, MAC slot-5
program, TXQ-table address sync (key 0x0320) and the host publish order are not the wall - the wall
is **the queue key of the data entry**: the vendor queues every data frame on the *destination
station's firmware user* ring and publishes that user's TXQ block (decoded from the vendor 2.4.15
module and the HiSilicon reference driver), while the clean-room data path hardcodes **user 0/TID 0**
for all frames and the host only ever programmed user 0's ring cells and TXQ block. In the A33 fire
the STA's firmware user (AID 1) *was* created (user_add g0 id7 at t=142.32 s [V]), but no ring,
descriptor cell or TXQ block for user 1 was ever bound, so a unicast data-class entry sits in a
queue the firmware does not schedule for that peer. Downstream of that, the driver's completion
observable (device-consumed rptr in the cell) never advances, and the vendor's *authoritative*
data-TX completion channel (the 2048-byte tx_ba_info device->host ring read by the D2H core-g0-id0
event handler) is programmed by dp_setup but never consumed by our driver - a second host gap that
is currently unexercised because nothing is fetched in the first place.

---

## 1. Fire identity and capture manifest

| item | value | evidence |
| --- | --- | --- |
| wave | build/linux-kbuild/waves/round290-a33/ | fire.log |
| module | 26f35a680ad19ba6b2e72f37bf07711f65cfffc468683611d66905dbcfa74487 568,600 B, 100 params | a28/identity.txt:1-2, fire.log |
| firmware | FIRMWARE.F1b.bin bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4 | a28/identity.txt:1 |
| wrapper / rung pins (executed) | wrapper 93da6c7b...; rung b53493e7... | fire.log head; scripts/assoc-final-fire-lineA.sh, scripts/lineA-box.sh |
| intent params (subset) | data_tx=1 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=2000 data_tx_ap_gate=1 data_tx_recover=1 txq_publish=1 rx_enable=1 ap_mlme=1 ap_mlme_assoc_fix=1 ap_mlme_notify_late=1 assoc_tx_aid=0 ap_mlme_user_cfg=0 | a28/identity.txt; scripts/lineA-box.sh:69; box-out.log:25-29 |
| rung order (relevant) | insmod -> h2d_ctx_create -> h2d_txq_sync72 -> iface add + up -> dp_probe -> dp_setup -> dp_mac_tail_init (refused: MAC_TAIL=1) -> dp_txq_sync -> hostapd AP start -> client window | scripts/lineA-box.sh:108-170; box-out.log:41-48 |
| hostapd/AP | AP_START=OK, hostapd rc=0, AP-ENABLED; client authenticates+associates | box-out.log:70; a28/client-kernel.log:7-10 |
| client outcome | associated 15:47:02.638, **deauth reason 3 (local choice) at 15:47:12.663** (+10.025 s, the supplicant's first-EAPOL timeout); zero EAPOL-Key lines | a28/client-kernel.log:10,35; supplicant.log |

The client pre-started before the rung (fire.log "phase 2 PRE"), so association happened inside the
window; the 4-way started hostapd-side and msg1 was posted 4 times (section 2) but never arrived.

**Read-pack files used:** a33-early/data_tx_status.boot.txt, a33-early/dp_tx_status.boot.txt,
a28/data_tx_status.txt, a28/dp_tx_status.txt, a28/hcc_status.txt, a28/h2d_status.txt,
a28/smac_gate.txt, a28/rx_attrib.txt, a28/cfg80211_status.txt, a28/dmesg.txt,
a28/client-kernel.log, box-out.log, fire.log, scripts/{assoc-final-fire-lineA.sh,lineA-box.sh}.

---

## 2. The measured data-TX state [V]

Before the client window the lane is clean (boot snapshot):

~~~
a33-early/data_tx_status.boot.txt:
  data-tx: ... stalled=0 failed=0 pool=16 in_flight=0 free=16 ap_ready=1
  data-tx tx: posts=0 completed=0 ... timeouts=0 recovered=0 quarantined=0
  data-tx last: ... rptr=0x0000 wptr=0x0000
a33-early/dp_tx_status.boot.txt:
  MSDU table entry (user 0 tid 0) currently = {0x8356f000, 0x00000000, 0x00000000}
~~~

After the run (post pack):

| observation | value | file:line |
| --- | --- | --- |
| posts / completed | posts=4 completed=0 | a28/data_tx_status.txt:3 |
| EAPOL classification | protected=0 unprotected=4; eapol: posts=4 tx=0 msg1=0 msg3=0 | a28/data_tx_status.txt:3-4 |
| last posted frame | mpdu=131 B fc=0x0208 seq=3 da=14:ac:60:46:83:9d eapol_msg=1 rptr=0x0000 wptr=0x0004 = WPA2 msg1, FromDS non-QoS data | a28/data_tx_status.txt:5 |
| lane stayed usable | timeouts=2 recovered=2 quarantined=4 stalled=0; recover dmesg lines at 145.353 s (3 slots) and 148.343 s (1 slot) | a28/data_tx_status.txt:3; a28/dmesg.txt:339,354 |
| ring producer | cell (user0,tid0) = {0x8356f000, 0x00000004, 0x00000000}; wptr=0x0004 completion_pending=4 | a28/dp_tx_status.txt:2,4 |
| **device consumer** | **rptr field of the cell = 0x00000000** - no writeback, ever (2 s poll window x2, plus end-of-run read) | a28/dp_tx_status.txt:4; a28/data_tx_status.txt:5 |
| TXQ table | TXQ publish: enabled=1 publications=4 ts_ms=0xa792 user0_flags=0x01 (bit0 = TID0 non-empty; 4 publications = one per post) | a28/dp_tx_status.txt:6 |
| other user0 cells | tids 3..7 printed {ring,0,0} at end of run; producer arrays norm_wptr=0x8000 small_wptr=0x8000 | box-out.log:423-431 |
| H2D budget | frames_sent=3 txq_sent=1 ctx_sent=1 txq_addr_sent=1 - ctx_create + txq_sync72 + the 0x0320 table-VA hand-off all committed | a28/h2d_status.txt:2-4 |
| HCC/transport | phase=ACTIVE, golden page, txq=1, h2d[pub=175 done=174], DIRECT frames=201, no page loss | a28/hcc_status.txt:2-10 |
| MAC slot-5 | +0x00=0x100 (tx_ba_info depth), +0x04=txba devVA 0x843b7000, +0x10=0x02060850 (ring table ACP) - all programmed | box-out.log:420-421 |
| AP/station firmware context | STA assoc + user_add g0 id7 (AID 1) + 0x07D2 1->3 x2 posted 142.32-142.39 s | a28/dmesg.txt:138-141,184,203 |

**Not the data path:** the repeated "HCC H2D: refused - a REAL post-ready frame was already committed
this load" lines are the rung's mgmt-liveness probe loop (scripts/lineA-box.sh:259 writes
hcc_sr_announce every 2 s) hitting the one-frame-per-idea gate (hcc.c:306-309); they are not a
data-TX refusal and have no bearing on the wall.

So the one-line state is: **ring entry + wptr + TXQ queue state published, device rptr frozen at 0,
no air, lane recovered by quarantine.** The device did not consume a single data-class entry.

---

## 3. The paths that work (delimiting the wall) [V]

1. **Management TX**: AP auth/assoc/probe responses are posted through the g0 id6 frame carrier and
   are accepted by the client; the D2H g1 id3 completion events are observed and counted (10 events,
   tx_status_0x1f3=10 in a28/cfg80211_status.txt "mgmt:" line; "mgmt TX completion event observed"
   lines in a28/dmesg.txt). The AP start + client association in this same fire prove the mgmt path is
   healthy.
2. **Management RX**: D2H g1 id13 deliveries made A28/A30 possible (client AUTH and ASSOC requests
   arrive; ap-mlme wire: auth_rsp_tx=2 assoc_rsp_tx=3, rx queued/parsed 17/17).
3. **The same DP ring mechanism completed a management-class entry on the bench**: the 2026-11-28
   01:00 fire (dp-tuning module 175a4617...) posted one 32 B broadcast probe request through
   dp_tx_frame on the **same user0/tid0 ring/table/TXQ-publish sequence** and read back
   "COMPLETED (MAC) after 0 ms - device rptr 0x00000001 == published wptr 0x00000001;
   table={0x837ab000, 1, 1}" [V* ledger 2026-11-28 01:00; wifi-re-report TABLES T31/T37]. That frame
   was built by dp_txrx_frame_class() as **VAP type 1, hdr_flag=1, TID 0** (dp_txrx.c:346-356).
   => table wiring, MAC slot-5 +0x10, TXQ-table device VA sync, publish order and the cell/wptr/rptr
   model all work for a management-class entry. The data class is what differs: **VAP type 2,
   hdr_flag 0** (dp_txrx.c:358-364), unicast to an associated peer (hi5622_data_tx.c:396-398).
4. **TXQ-table address sync is live**: h2d txq_addr_sent=1, ok=3 timeout=0 (a28/h2d_status.txt), so the
   firmware has the 9508-byte table's device VA (worker CA 0x081444 stores it at fw RAM +0x2524) [V*].

This is why the remaining wall is **data-class fetch/dispatch**, not "the DP plumbing".

---

## 4. The host data path as built (clean-room decode, file/function level) [V]

### 4.1 Post sequence (hi5622_data_tx.c:hdtx_send(); tree /home/shibbityshwab/stockparity/tree)

1. Build the 802.11 data MPDU from hostapd's 802.3 EAPOL frame: FromDS=1, addr1=DA, addr2=BSSID,
   addr3=SA, LLC/SNAP, FC 0x0208, unprotected (authorization policy) - hi5622_data_tx.c:340-357.
2. Write [HDTX owner u32][16 B zero device prefix][MPDU] into one of 16 coherent pool buffers and
   post hi5622_dp_tx_data_post(ctx, slot->devva, mpdu_len, DP_TXRX_VAP_TYPE_2, 0u, 0u, &pub,&rptr)
   - hi5622_data_tx.c:380-398.
3. The DP post (hi5622_dp_txrx.c:1760-1838):
   - encode the 8-byte MSDU entry {buf_devva, ctl}: ctl[11:0]=MPDU len, ctl[14:12]=path class 0,
     ctl[15]=hdr flag 0, ctl[19:16]=0, ctl[21:20]=VAP type 2 (dp_txrx_txe_encode, dp_txrx.c:90-112);
   - copy the entry into the per-TID host-DRAM ring at index tx_tid_wptr[tid] & 0x7fff, dma_wmb();
   - dptx_table_publish() writes the packed producer index next = idx+1 | phase into **cell dword1**
     of the 12-byte device-RAM table entry for (user 0, TID 0) at CA 0x01060850 and reads back all
     three dwords (hi5622_dp_txrx.c:420-438);
   - publish the vendor TXQ-table queue state for **user 0**: timestamp at table+0, per-TID u16 count /
     start-SN / u32 bytes at per-user block 0x524 + 0x40*user, TID bitmap bit at table + 0x10 + user
     (dp_txrx_txq_publish, dp_txrx.h:225-260; hi5622_dp_txrx.c:1820-1830);
   - return the published wptr + the cell's device rptr.
4. Completion poll: delayed work every 5 ms (HDTX_POLL_MS), each run calls
   hi5622_dp_tx_data_poll(ctx, 0u, &wptr, &rptr) -> snapshot of **the same user0/tid0 cell**
   (hi5622_dp_txrx.c:1840-1870), hdtx_ring_advance(last_rptr, rptr, 64) counts consumed entries and
   frees the oldest skbs (hi5622_data_tx.c:472-530). 2000 ms timeout -> quarantine
   (data_tx_recover=1) and lane reuse (hi5622_data_tx.c:532-640).

### 4.2 The hard-coded queue key

Everything in hi5622_dp_txrx.c addresses one ring set and one table entry user:
DP_TXRX_TX_USER_DEFAULT = 0 (dp_txrx.h:112) is passed to dptx_table_bar0(), dptx_table_publish(),
dptx_table_snapshot_tid() and dp_txrx_txq_publish() (hi5622_dp_txrx.c:391,406,415,1822).
hi5622_dp.c:dp_write_msdu_table() writes the device-RAM cells only for (user 0, tid 0..7)
(hi5622_dp.c:435-478; the dp_status text is explicit: "12-byte entries, index tid+user*8, **user 0
tids 0..7**", box-out.log:419). tx_msdu_rings is one 8x64x8 B block, one ring per TID **of user 0**
(hi5622_dp.c:364-368).

=> The posted EAPOL entries are keyed to **(user 0, TID 0)** unconditionally, and no ring, cell or TXQ
block exists for any other firmware user.

### 4.3 What the driver expects as "completion"

The cell dword2 (rptr) written by the device, read through the device-RAM table. Its zero value
across 5+ s is the measured "stop". The driver does not read the 2048-byte tx_ba_info device->host
completion ring (it is only allocated and programmed: MAC slot-5 +0x00=0x100 depth, +0x04=devVA,
hi5622_dp.c:370-373, dp_rings.c "tx_ba_info depth/address"; the only "reads" of it are the four raw
dwords dumped by dp_tx_complete_poll, hi5622_dp_txrx.c:1729-1735).

---

## 5. Vendor parity decode - what the vendor does with a data frame

### 5.1 Object model [V] (vendor hi5622v100_wifi.ko 2.4.15, md5 1745ef77..., unstripped;
arm-none-linux-gnueabihf-objdump -d)

| vendor fact | address / evidence |
| --- | --- |
| ring bookkeeping is per-**user object**, per-TID slot: per-user object passed to the ring push, per-TID stride 0x58, host ring base at +0xB1C, ring-post pointer (the 12-byte cell host VA) at +0xB20, packed producer at +0xB2C, in-ring flag +0xB2A, frames/bytes +0xAEC/+0xAF0, lock +0xB30 | hmac_tx_msdu_ring_push 0x18f18 (0x18f70-0x18f88, 0x19044-0x19148); hmac_tx_skb_pop_tid 0x19378; hmac_update_user_tid_txq_table 0x1b294 |
| first push on a TID lazily creates the ring and writes the 12-byte descriptor cell **{ring devva, 0, 0}** | hmac_tx_msdu_ring_init 0x18d7c -> hmac_get_user_tid_tx_msdu_info_ring_table_addr 0x183a0 -> shuangta_tx_msdu_ring_buf_alloc 0x38f5c; cell writes at 0x39050-0x39058 (dword0=pcie_if_hostca_to_devva(...), dword1=dword2=0) |
| each push copies the 8-byte entry {buf_devva, ctl} into the ring and then writes the packed producer index into **cell dword1** - only when chip/band selector byte[dev+5] == 0 (band 0) | 0x190a8-0x190b4 (entry store + dmb), 0x19104-0x19118 ([cell+4] = packed wptr), 0x19174-0x19188 (dmb/inc/sev) |
| the TXQ-table queue state is published **for the user of the managed object**: user = u16[user_obj+0x0A], block base = table + **0x524 + 0x40*user**, per-TID u16 count at +0x00, u16 start-SN at +0x10, u32 bytes at +0x20, bitmap byte at table + **0x10 + user**, timestamp u16 at table+0 | hmac_update_user_tid_txq_table 0x1b294: user load 0x1b2fc, block math 0x1b358-0x1b378, writes 0x1b3ac-0x1b3f0 |
| the **device-consumed rptr lives in cell dword2**; the vendor's ring reclaim reads it and walks the ring from its mirror index | hmac_tx_msdu_ring_proc 0x1cab4: cell+4 / cell+8 loads at 0x1cb50-0x1cb70, loop 0x1cbc8-0x1cc40 |
| complete-frame enqueue tail = push N rings, then one TXQ publish for the TID | hmac_tx_skb_pop_tid 0x19378: hmac_tx_msdu_ring_push at 0x19428, hmac_update_user_tid_txq_table at 0x19444 |

**Decode correction to an earlier lane:** wifi-datapath-rev/DATAPATH-REFERENCE.md section 2.3 states
the descriptor cell is {ring devva, depth, depth}. The re-decode above shows
shuangta_tx_msdu_ring_buf_alloc writes dword1=dword2=**0** at ring init (0x39050-0x39058 with the
register zeroed at 0x38fac), and the reclaim path reads dword2 as the device-consumed index [V]. The
dp_txrx model {base, wptr, rptr} is therefore correct and the completion read used by the data lane
is the right field. (This matters: the wall is not "we are reading the wrong cell field".)

### 5.2 Queue selection: the vendor keys a data frame to the **destination station's user** [V]

The HiSilicon reference Wi-Fi driver source (the post-GPL-request family source, hi11xx/hi1105,
located at /home/shibbityshwab/hongmengkernel-ref/.../hi11xx/hi1105/wifi; a *newer* generation than the
hi5622v100 module, used here only for protocol parity) decodes the queue-selection rule:

~~~
dpe_tx_data.c:686-717  dpe_tx_get_user_id():
  AP mode:
    if (!ether_is_multicast(dhost))
        ret = dpe_vap_find_user_by_macaddr(vap_id, dhost, &user_idx);   // unicast -> the STA's user
    else
        user_idx = dpe_vap->us_multi_user_idx;                          // mcast/bcast -> VAP multi-user
dpe_tx_data.c:485-549  hmac_host_ring_tx(): frame is queued on tid_info =
    dpe_get_tx_tid_info(user->us_assoc_id, tid); ring push + (first packet on a
    TID) hmac_tx_reg_write_ring_info(tid_info, TID_CMDID_CREATE)
dpe_tx_data.c:551-604  hmac_host_tx_tid_enqueue(): per-TID queue for that (user,TID)
~~~

The 2.4.15 vendor module's TXQ publish confirms the same keying (user read from the managed per-user
object, section 5.1). The firmware side is keyed by the same (user,TID): the ring-descriptor cell is
ring_desc_table + 12*(tid + 8*user) (hmac_get_user_tid_tx_msdu_info_ring_table_addr 0x183a0, bounded
user<=0x91/tid<=7 by the firmware mirror per wifi-datapath-rev section 2.3) and the TXQ table's
per-user blocks are bound per user by firmware worker FUN 0x0008D19C.

=> For an AP unicast data frame to the client, the vendor's frame would be queued on the **STA's
firmware user** ring and its TXQ block, not on the VAP/default user's ring.

### 5.3 The clean-room gap in this fire [V capture + V code]

* The A33 fire *did* create the STA's firmware user: ap_mlme_user_add (g0 id7, AID 1) posted at
  t=142.32 s, 0x07D2 state 1->3 at 142.35/142.39 s (a28/dmesg.txt:138-141). The existing
  hsop_build_user_add() puts the **AID in the body user-id field** (hi5622_sta_ops_logic.c:64-87,
  UID = p->aid), and the A28 read pack's firmware authuser table shows ids 0 and 1 allocated
  (a28/rx_attrib.txt "authuser bitmap[0]=0x00000003", id 1 = the AID-1 station) [V].
* The data lane never uses that user: all EAPOL posts go to internal (user 0,TID 0) (section 4.2),
  and the only cells the host ever wrote are user 0's (dp_status line, box-out.log:419) - the
  user-1 cells at CA 0x01060850 + 12*8 = **0x010608B0** were never programmed by the host and no
  user-1 ring/memory/TXQ block exists.
* The TXQ publish in the fire is user0_flags=0x01 (a28/dp_tx_status.txt:6): the queue state says
  "user 0 has TID0 work". There is no user-1 publication at all.

### 5.4 The completion route the vendor uses (and we don't) [V]

The vendor's *authoritative* data-TX completion is a D2H **core-space group 0 / id 0** event
(hmac_tx_complete_event_handle, registered in the vendor's core-g0 table; wifi-hcc-re/REPORT.md
section 5.5 row "core g0 | 0 | hmac_tx_complete_event_handle" [V]). The handler:

~~~
hmac_tx_complete_event_handle 0x1c470:
  hmac_tx_ba_info_count_get()  -> count from the device-object tx_ba_info ring
  hmac_tx_ba_info_data_get()   -> records (8 B each: u16 user(11:0)|tid(15:12),
                                  u8 [2], u8 status bit7/==1, u32 [4];
                                  shuangta_tx_ba_info_dscr_get 0x37ce8, stride 8,
                                  buffer 2048 B = 256 records)
  per record: hmac_tx_msdu_ring_pop() + hmac_install_rekey() + hmac_tx_skb_pop_tid()
  (0x1c5cc-0x1c5f0) -> ring/skb reclaim + scheduler notify
~~~

Our clean driver programs the tx_ba_info depth/address in the same 14-register MAC program (MAC
slot-5 +0x00/+0x04, box-out.log:420-421) but **never reads the buffer and has no core-g0-id0
consumer**; the only host-visible completion witness it uses is the cell rptr (section 4.3), which the
v5 fire proved is written by the device for a consumed entry. So this is a real remaining host gap,
but it is **downstream**: with rptr frozen at 0 there is nothing to consume. The minimal fix
(section 8) keeps the cell-rptr witness and adds a read-only tx_ba_info dump so a future fire can see
the authoritative records.

---

## 6. Where the completion stops (synthesis)

The posted entries are never fetched/consumed by the MAC/firmware. The evidence is the cell rptr
staying 0 for the whole post window (two 2 s timeouts) while the producer index and TXQ queue state
are published [V capture]; the device never even wrote the "consumed" index, so this is not a
completion-delivery problem in the first instance. The management-class control (VAP type 1) proved
the cell/table/TXQ mechanism can carry a frame in this very state [V*], so the difference is the
data-class queue key/context. The vendor keys a data frame to the destination station's firmware user
and publishes that user's TXQ block [V vendor + family source]; our host puts it on (user 0,TID 0) and
has no per-STA user ring at all. The most probable stop is therefore the firmware's per-(user,TID)
data scheduler not servicing a unicast data entry that is sitting on the VAP/default user's queue
(and/or failing dispatch because the per-STA TX context it associates with that queue is absent),
with the failure manifesting as "no rptr writeback" (head-of-line / drop-before-dispatch). Whether
the firmware fetched-and-dropped or never fetched cannot be distinguished from host-visible state
([U]); either way the fix queue-key parity must come first.

---

## 7. Ranked hypotheses (with the exact evidence and the refutation that kills them)

| rank | hypothesis | verdict | evidence |
| --- | --- | --- | --- |
| **H1** | **Queue-key mismatch (primary): the data lane posts on the VAP/default firmware user 0, while the vendor queues AP unicast data on the destination STA's firmware user (AID 1 here); the firmware's data-class scheduler for user 0 does not service a unicast entry for an associated peer, so the entry is never consumed and the cell rptr never advances.** | **ACCEPTED as the leading hypothesis [I from V facts]** | our code hardcodes user 0 (section 4.2: DP_TXRX_TX_USER_DEFAULT, dp_setup user0-only cells); vendor keys by destination user (section 5.2, vendor 2.4.15 0x1b294 user-from-managed-object + reference dpe_tx_get_user_id); STA user 1 exists and was created in this fire (a28/dmesg.txt:138-141, a28/rx_attrib.txt authuser ids 0/1); no user-1 ring/cell/TXQ block was ever bound (box-out.log:419, code); control: a mgmt-class (VAP type 1) entry on user0 completed in the same mechanism [V* 2026-11-28]. |
| H2 | **Missing per-STA TX/rate context**: ap_mlme_user_cfg=0 (intent, a28/identity.txt) means only user_add g0 id7 + the two 0x07D2 state syncs are posted; the vendor's post-assoc per-user config family (0x07D1/0x07D3/0x07D4/0x07D5/0x07D7) is partially decoded ([U] bodies) and is not sent, so the firmware user may exist without the TX enable/rate context the data scheduler needs. | **OPEN, co-primary [I]** - even a correctly-keyed user-1 queue may still not be serviced if this family is required; it is deliberately not enabled in the first fix fire (one idea per fire; bodies [U], risk). | driver header hi5622_ap_mlme.c:72 (param description: default 0 = only user_add+g0 id7 + two 0x07D2 state syncs; family partly decoded/U); a28/identity.txt ap_mlme_user_cfg absent = 0; A29 doc section 5 for the family; fire dmesg shows only the 3 posts. |
| H3 | **Data-class entry encoding/fetch gate**: ctl bits vap=2 / hdr_flag=0 / path class 0 form a combination the MAC fetch engine rejects (the proven completion used vap=1 / hdr_flag=1). | **OPEN, lower [I]** - partially refuted: those bits are the vendor's own data-path convention ([V] 0x18FDC-0x1900C, 0x18BBC-0x18C24; dp_txrx.h:70-112), and a fetch engine should not need the class to consume; but a dispatch-stage reject could leave rptr unwritten. A cheap A/B control can settle it (section 9: echo 4 > dp_tx_frame = broadcast ARP, VAP2/hdr0, on user0 before the client window). | vendor 2.4.15 decode; dp_txrx.c:346-364; v5 COMPLETED frame was vap1/hdr1 [V*]; no data-class entry has ever completed on this bench [V: A33 completed=0]. |
| H4 | **Completion route/consumer gap**: cell rptr writeback happens, but the driver's completion count is wrong; or the authoritative tx_ba_info/core-g0-id0 channel is needed for the device to finish the ring bookkeeping. | **REFUTED as the *cause of no-air*; ACCEPTED as a secondary host gap** - rptr itself is frozen (not just the counter), and the client sees no EAPOL; but the tx_ba_info consumer is genuinely missing (section 5.4). | a28/dp_tx_status.txt:4 shows the device-side dword=0; driver poll logic is the v5-proven one (dp_txrx.h:56-64; v5 COMPLETED rptr=1 [V*]); MAC +0x00/+0x04 programmed but no read path in the tree (grep txba: only alloc/program/diagnostic dump). |
| H5 | **TXQ publish/doorbell missing or wrong** (would also have blocked the v5 management completion - so refuted for the mechanism). | **REFUTED** | the same sequence + TXQ publish completed a mgmt entry [V*]; TXQ address sync accepted (a28/h2d_status.txt:2-4); 4 publications read back in the fire (a28/dp_tx_status.txt:6); the HCC H2D refusals are the rung's 2 s liveness probe (scripts/lineA-box.sh:259; hcc.c:306) - not the data path. |
| H6 | **F1b firmware data-path regression vs PD4** (the v5 completion ran on PD4). | **REFUTED** | the F1b patch is the bounded D2H deposit cap only (A26/A32 decode; identity bac39a19..., a28/identity.txt); this fire's D2H/handshake/mgmt paths are all healthy (hcc_status DIRECT frames=201, golden, mask 0) and no data-class entry was ever attempted by F1b before this fire, so there is no regression to claim. |
| H7 | **Pre-MAC-arm posting / boot IPv6 stall** (the A32/A33 wall): posts happen before the AP is up. | **REFUTED for this fire** | data_tx_ap_gate=1 + IPv6 disabled; posts=0 in the early snapshot (a33-early/data_tx_status.boot.txt) and preattach=0 after the run (a28/data_tx_status.txt:3); the 4 posts are the EAPOL frames at ~143/146 s, after AP-ENABLED and after user_add (a28/dmesg.txt:141,184,339,354). |
| H8 | **MAC role-5 tail TX enables (+0x5c/+0x6c = vendor-live 4) unprogrammed on our boot** - the opt-in dp_mac_tail_init was refused in this fire (MAC_TAIL=1, box-out.log:47) and dp_mac_ext was not captured. | **OPEN, low cost to check [U]** - cannot be the whole answer because the v5 mgmt-class entry completed without those writes (mac_tail_writes=0 by default in that fire too); but it is a plausible data-TX-engine-only gate and is a read-only capture gap. | dp_mac_ext role-5 tail: vendor live +0x5c/+0x6c=4, writer not found in the shipped host module [V* wifi-dp-tuning]; box-out.log:47 MAC_TAIL=1; no dp_mac_ext file in the A33 pack. |
| H9 | **Firmware EAPOL/data classification drops the frames.** | **REFUTED for this fire / not implicated** | no EAPOL entry was ever consumed (rptr 0), so classification was not reached; project decode has no firmware EAPOL classifier (EAPOL is a data frame; the vendor EAPOL shape detector is host-side, hmac_is_eapol_key_ptk_4_4 0x18750, mirrored in hi5622_data_tx_logic.c) [V]. |

---

## 8. Recommended minimal fix design (driver-only, default-safe / param-style)

**Goal:** make the data lane reproduce the vendor queue key for unicast data: bind the destination
STA's firmware user (AID, already posted to firmware by user_add g0 id7) to a second TX MSDU ring
set + device-RAM cells + TXQ per-user block, and post the EAPOL data frame there; keep the accepted
line byte-for-byte at the new default. **No firmware change is justified** (nothing in the decode says
the firmware skips a correctly-keyed data entry), and no new device writes beyond the accepted
PKTRAM-table/host-DRAM classes are introduced.

### 8.1 New param (default = accepted line)

~~~
data_tx_user (uint, default 0)  - 0: accepted line (all posts on user 0/TID0, no second ring);
                                  1: unicast data uses the peer station's firmware user (AID)
                                     ring/cells/TXQ block; multicast and unknown peers stay
                                     on user 0.
~~~

Also set ap_mlme_user_cfg=0 unchanged (H2 stays out of this fire).

### 8.2 Code changes (files/functions; proposal only, to be built/KAT'd/audited)

1. **hi5622_dp_txrx.h/.c** - add a second, lazily bound per-user TX ring:
   - state: void *tx_msdu_rings2, u32 tx_msdu_rings2_dma, u16 peer_user, bool peer_bound, plus
     per-TID producer/count/bytes/SN arrays for the peer user (mirror of the existing user-0 arrays).
     One peer user max (the bench AP has one STA; a second AID on a live bind is refused,
     data_tx_peer_busy++).
   - int hi5622_dp_tx_data_user_bind(ctx, u16 user):
     - gate dptx_write_gate(); refuse user == 0 or user > 0x91;
     - dma_alloc_coherent(DP_TX_MSDU_RING_BYTES), range-check against DP_HOST_DMA_LO..DP_HOST_DMA_HI
       (same check as the pool) - refuse if outside;
     - for tid 0..7: dp_msdu_table_entry_ca(t->msdu_table_ca, user, tid, &ca, &acp), write
       {dp_tx_ring_devva(rings2_dma, tid), 0, 0} through the ACP alias + read-back verify (mirror of
       hi5622_dp.c:dp_write_msdu_table; the cell for (user1,tid0) is CA 0x01060850+12*8 =
       **0x010608B0**);
     - idempotent; failure closes only the data lane (failed + counter), never the mgmt/HCC path.
   - hi5622_dp_tx_data_post_user(ctx, u16 user, ...) and
     hi5622_dp_tx_data_poll_user(ctx, u16 user, tid, &wptr,&rptr): same sequence as the existing
     functions but with user-keyed dptx_table_bar0_user(), dptx_table_publish_user(),
     dptx_table_snapshot_tid_user() and dp_txrx_txq_publish(table, user, tid, ...) (the publish helper
     already takes a user argument).
2. **hi5622_data_tx.c/.h**:
   - slot remembers u16 user; hdtx_send(): for unicast to a known peer when data_tx_user=1 call
     hi5622_dp_tx_data_user_bind(ctx, peer_user) (once) and post/poll on that user; multicast and
     unknown peers keep user 0 (vendor us_multi_user_idx analogue);
   - hi5622_data_tx_set_peer_user(const u8 *mac, u16 user) / clear_peer_user() called from
     hi5622_ap_mlme.c right after the successful hap_post_user_add() (user = AID) and from
     hap_handle_teardown() / station delete; AID is the firmware user id per hsop_build_user_add
     (hi5622_sta_ops_logic.c:64-87) and the authuser table evidence (a28/rx_attrib.txt ids 0/1);
   - poll uses slot->user's cell; timeout/recover lines print user/ring index;
   - hi5622_data_tx_status() adds: user=%u peer_user=%u peer_bound=%u and the peer cell
     {ring,wptr,rptr} plus the four raw tx_ba_info dwords (read-only).
3. **hi5622_dp.c**: pass the second-ring handles in the bind snapshot (struct hi5622_dp_txrx_bind
   extension); nothing else - dp_setup's 14-register program is unchanged (no new MAC writes).
4. **Read-only witness attributes** (evidence, no writes):
   - extend dp_rings / dp_tx_status to print the 12-byte cell for **user 0 and user 1** tids 0..7
     (currently only user 0; a read of CA 0x010608B0 is the entry witness for the fix), and the raw
     8-byte MSDU entries' ctl dwords for the posted indices (shows the fresh/processed bit without any
     magic write);
   - dump dp_mac_ext in the rung (H8 evidence gap) and the first 4 tx_ba_info records.
5. **Rung** (owner applies; report does not edit): add data_tx_user=1 to the insmod line and the
   intent gate (a new expected param count), capture the early snapshot plus a post-client-window
   data_tx_status/dp_tx_status/dp_txq_table/dp_rings/dp_mac_ext read pack, and add the class control
   described in 9.2.

Default-safety: at data_tx_user=0 every new branch is dead, no allocation, no cell write, and the data
path is byte-for-byte the accepted line. At data_tx_user=1 the only new device writes are (a) writes
of {ring devva,0,0} into the same PKTRAM 12-byte-cell table the accepted dp_setup already writes (same
ACP alias, read-back verified) and (b) host-DRAM TXQ bytes; no new MAC register is touched,
CA 0x400392f0 and the RC misc window are not touched, and the fail-closed rule "one failed read-back
closes the lane, no retry" stays.

### 8.3 Why this is the minimal fix

It changes exactly the one parity fact the decode found (queue key), reuses the proven publish/poll
sequence, needs no firmware patch, no new firmware message (the user already exists via the accepted
user_add), and is default-off. H2/H8 are deliberately excluded (H2 is an [U]-body firmware message
family - a separate one-idea experiment; H8 is a read-only capture first).

---

## 9. Fire plan - one attended ENTRY-WITNESS F1b fire

**Line:** the A33 line (wrapper 93da6c7b... lineage) + the section-8 module + data_tx_user=1; one cold
boot, one module load, no rmmod; recovery door armed, bench link PASS, UART read-only.

### 9.1 Rung changes

1. insmod: add data_tx_user=1 (and the value to the intent guard; new expected param count from the
   build gate).
2. Keep the A33 gates/verdict block and the early data_tx_status/dp_tx_status snapshots.
3. **Class control (settles H3)**: after AP_START=OK and **before** the hostapd WPA traffic, run the
   existing dp_tx_frame data-class instrument once: echo 4 > dp_tx_frame (32 B broadcast ARP, QoS
   data -> VAP type 2/hdr_flag 0, on user0/TID0), then **one** echo 1 > dp_tx_complete_poll; capture
   the verdict + dmesg. This is the documented sysfs instrument, does not touch the peer user ring
   used by the fix, and its completion (if any) is a read-only class answer.
4. Capture after the client window (read-only): data_tx_status, dp_tx_status, dp_txq_table, dp_rings
   (now with user 0 **and** user 1 cells), dp_mac_ext, full dmesg; keep the A28 post pack.

### 9.2 PASS / PARTIAL / FAIL / INVALID

* **ENTRY WITNESS (mandatory for a valid read):** the post-run read pack contains the user-1 cell
  (user 1, tid 0) at CA 0x010608B0 with ring != 0, and either rptr > 0 (fetch happened) or rptr == 0
  with the TXQ user-1 block published (fetch did not happen) - the cell dump is the entry witness; no
  entry witness = INVALID.
* **PASS-STEP:** data_tx_status: completed>=1 and eapol tx>=1 and msg1>=1, **and** the client
  supplicant/kernel logs an EAPOL-Key RX witness (supplicant EAPOL-Key/4-Way line or client-kernel
  EAPOL line), within the same windowed client log.
* **PASS-FULL:** CTRL-EVENT-CONNECTED (4-way completes; implies msg1+msg3 completed and the RX side
  delivered msg2/msg4).
* **PARTIAL-TX:** user-1 cell rptr advances / completed>=1 but the client still shows no EAPOL-Key RX
  -> the next wall is the air/rate/RX path, not the ring (record, do not retry in the same boot).
* **FAIL:** unchanged zero completions on the user-1 cell and no client EAPOL-Key line -> H1 refuted
  as the whole answer; next decode is H2 (post-assoc per-user config family, one-idea experiment) or
  H8 (dp_mac_ext read, then the opt-in tail writes).
* **INVALID:** any standard A28/A30/A33 gate failure (wrapper-time hash/param/identity gates,
  AP_START, ASSOC_REACHED, windowed client log, non-empty post-run data_tx_status), missing entry
  witness, page/mask/staging drift, or the class control not executed/recorded.
* STOP rules: no reload/reset in the session; a failed table read-back closes the lane; page
  golden/mask 0 checked before the class control and before teardown.

### 9.3 Expected observations (before -> after)

| instrument | A33 (this fire) | expected with the user-key fix |
| --- | --- | --- |
| data_tx_status | posts=4 completed=0 eapol tx=0 msg1=0, rptr=0x0000 wptr=0x0004 | posts>=1 completed>=1 eapol tx>=1 msg1>=1, peer user=1, peer cell rptr>0 |
| dp_tx_status (user 0 cell) | {0x8356f000,4,0} | class control only: {0x8356f000,1,rptr}; user-1 cell {ring,1,1} |
| dp_rings | user0 tids 0..7 {ring,0,0} (end of run) | user0 AND user1 tid0 cells with wptr/rptr; user1 ring devva in 0x80000000..0x8fffffff |
| dmesg | two "data_tx: recover" lines, no EAPOL completion line | "data_tx: EAPOL-Key msg1/4 TX COMPLETED" line (one per completion); recover only on regression |
| client | associated -> deauth reason 3 at +10.02 s, zero EAPOL-Key lines | EAPOL-Key RX lines; on PASS-FULL CTRL-EVENT-CONNECTED |
| class control (dp_tx_frame 4) | not run | COMPLETED = data-class ring fetch works on user0 (H3 refuted, H1 strengthened); POST-ONLY = H3 also open |

### 9.4 Risks and mitigations

* *AID != firmware user id*: the AID-in-UID assumption is [V] from the builder and the authuser table
  but not bench-proven for the TX ring key. Counter-risk: posts complete on a user whose rings the
  firmware never binds -> FAIL, no regression (accepted line unchanged). Mitigation: the status prints
  peer_user, and dp_rings prints both cells, so the next readout distinguishes "wrong user number"
  from "right user, no fetch".
* *Second ring DMA outside the device window*: bind refuses (fail-closed), lane falls back to user 0,
  counters show it; no device write.
* *New cell writes*: same PKTRAM table/alias class as the accepted dp_setup writes, read-back verified,
  range-checked (user<=0x91, tid<=7); a mismatch closes only the data lane.
* *TXQ block offset ambiguity* (host block 0x524+0x40*user vs firmware bind offset 0x564+0x40*idx,
  documented [U] in wifi-datapath-rev section 2.4): the fix publishes the block the vendor host writer
  uses for the same user; the rung capture dumps the table's first 0x600 bytes so both candidate
  blocks are visible in one read (read-only). If the firmware reads a shifted block, the readout says
  so.
* *Class control mixing*: different ring/user from the fix lane; the documented "do not mix
  dp_tx_frame with the live data path" caution is respected by running it before the WPA traffic and
  by using the separate user ring for the fix.
* *One idea per fire*: H2 (ap_mlme_user_cfg=1) and H8 (mac_tail_writes=1) are explicitly NOT in this
  fire; H8 is captured read-only.

---

## 10. Honest limits [U]/[I]

* **[U] whether the firmware fetched-then-dropped the user0 data entries or never fetched them** -
  host-visible state cannot separate these; the cell rptr is frozen either way. The fix tests the
  queue key, not the firmware's internal dispatch branch.
* **[I] AID == firmware user id for the TX ring key** - the user_add body carries the AID as the user
  id [V builder/table], but the TX ring lookup's user argument is decoded from a different vendor
  function generation (2.4.15 per-user object) than the reference source; the fire's peer-user cell
  dump is the discriminator.
* **[I] H2 (per-user TX config family) necessity** - bodies of 0x07D1/0x07D3/0x07D4/0x07D5/0x07D7
  remain [U]; the A33 fire does not exercise them.
* **[U] H8 role-5 tail semantics** - the vendor-live 4s at MAC band0 +0x5c/+0x6c have no identified
  writer in the shipped host module; this fire did not capture dp_mac_ext (MAC_TAIL=1 refusal,
  box-out.log:47), so the boot values are unknown.
* **[U] the exact firmware worker/table that decides user-0 data fetch** - the firmware funnel was only
  narrowed (ring cell rptr frozen; user-key parity from the vendor host side); no firmware patch is
  proposed because the host-side parity gap is sufficient to explain the symptom and is testable.
* **No on-air capture**: PASS-STEP relies on the client's own EAPOL-Key RX log (the receiver
  witness); the class control's "COMPLETED" is a MAC-level statement only.
* The reference HiSilicon source is a *newer, different-chip* family source: its queue-selection rule
  is used as protocol parity [V source / I cross-chip], not as a decode of the hi5622v100 firmware.
* The vendor module version used for the 2.4.15 disassembly here is md5 1745ef77... (the module the
  earlier dp/datapath lanes pinned); the 2.5.24 build was cross-checked by those lanes for the same
  functions, not re-disassembled in this report.

---

## 11. Evidence index / how to regenerate

Capture (read-only): build/linux-kbuild/waves/round290-a33/{fire.log,box-out.log,supplicant.log,
a33-early/,a28/,scripts/}.

~~~
# measured state
sed -n '1,5p'   build/linux-kbuild/waves/round290-a33/a28/data_tx_status.txt
sed -n '1,7p'   build/linux-kbuild/waves/round290-a33/a28/dp_tx_status.txt
grep -n 'recover:' build/linux-kbuild/waves/round290-a33/a28/dmesg.txt
grep -n -E 'user_add|ASOC|ASSOCIATED' build/linux-kbuild/waves/round290-a33/a28/dmesg.txt
grep -n -E 'associated|deauthenticating' build/linux-kbuild/waves/round290-a33/a28/client-kernel.log
grep -n -E 'MAC_TAIL|DP_SETUP|DP_TXQ_SYNC|AP_START' build/linux-kbuild/waves/round290-a33/box-out.log

# vendor 2.4.15 decode used here (local, gitignored artifact)
KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko   # md5 1745ef77...
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
$OBJ -d --start-address=0x18f18 --stop-address=0x19378 $KO   # hmac_tx_msdu_ring_push
$OBJ -d --start-address=0x18d7c --stop-address=0x18f18 $KO   # hmac_tx_msdu_ring_init
$OBJ -d --start-address=0x1b294 --stop-address=0x1b4cc $KO   # hmac_update_user_tid_txq_table
$OBJ -d --start-address=0x1cab4 --stop-address=0x1ce00 $KO   # hmac_tx_msdu_ring_proc (cell rptr)
$OBJ -d --start-address=0x19378 --stop-address=0x194a0 $KO   # hmac_tx_skb_pop_tid
$OBJ -d --start-address=0x1c470 --stop-address=0x1cab4 $KO   # hmac_tx_complete_event_handle
$OBJ -d --start-address=0x38f5c --stop-address=0x39120 $KO   # shuangta_tx_msdu_ring_buf_alloc
$OBJ -d --start-address=0x389dc --stop-address=0x38a40 $KO   # msdu-info ring set / magic set

# reference family source (protocol parity only)
R=/home/shibbityshwab/hongmengkernel-ref/kernel/linux-5.10-lts/drivers/connectivity/hi11xx/hi1105/wifi
sed -n '485,604p' $R/dpe/tx/dpe_tx_data.c     # hmac_host_ring_tx / tid_enqueue
sed -n '686,717p' $R/dpe/tx/dpe_tx_data.c     # dpe_tx_get_user_id (per-STA user for AP unicast)

# clean-room code read for this report
/home/shibbityshwab/stockparity/tree/{hi5622_data_tx.c,hi5622_dp_txrx.c,hi5622_dp.c,
  hi5622_ap_mlme.c,hi5622_sta_ops_logic.c,dp_txrx.c,dp_txrx.h}
~~~

Prior context: **A32-eapol-4way-decode.md** (the previous decoder's wall and the A32/A33 fix set),
**A33-eapol-tx-fix.md** (the fired line), wifi-dp-tuning/REPORT.md (the v5 COMPLETED fire),
wifi-datapath-rev/DATAPATH-REFERENCE.md section 2 (vendor host TX object model; cell[1]/[2] note
corrected in section 5.1 above), wifi-hcc-re/REPORT.md section 5.5 (core g0 id0 = tx complete
handler).
