# R3 - THE DATA PATH (client DHCP in, AP data out): both halves are merged; the RX half is proven-able, the TX half is the MAC TXQ consumer

**Rung line:** `sh tools/fireline.sh r3` (= R2 + **`eapol_rx=1 data_tx=1`**) plus
the same-boot dp chain and dnsmasq on `wlan0`. **Module:**
`/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko` (`d27174c7...`, 81
params). The commanded sequence/gates/rollback are in
[FIRE-ORDER.md](FIRE-ORDER.md) sec 4; this file is the what/why and the exact
DHCP contract.

---

## 1. The RX half - the client's DHCP frames reach the host stack

Two merged entry points hand a received 802.11 data MPDU to the AP netdev; both
call the **same** function, so the contract is identical:

```
A) the D2H delivered-frame parser (the g1 id13 event):
   hi5622_hcc_deliver() -> hi5622_rx_parse_deliver()            [rx_parse=2]
     -> type == 2 (802.11 data) -> hi5622_sta_ops_rx_deliver(ctx, mpdu, len)
       (hi5622_rx_parse.c:168-175)

B) the data-plane completion-ring drain (the primary path):
   echo 1 > $D/dp_rx_drain
     -> hi5622_dp_rx_drain_store() (hi5622_dp_txrx.c:1336)
     -> per validated completion: hi5622_sta_ops_rx_deliver(ctx, buf+0x28, payload_len)
       (hi5622_dp_txrx.c:1490-1492)

hi5622_sta_ops_rx_deliver() (hi5622_sta_ops.c:468):
   gates: eapol_rx != 0, AP dev exists, is_data, src MAC in the sta table,
          hsop_rx_deliverable() (EAPOL always; other data only if authorized),
          netif_running(dev)
   -> hsop_rx_to_eth() (802.11 -> 802.3, LLC/SNAP) -> netdev_alloc_skb ->
      eth_type_trans -> netif_rx(skb)
   counters: sta_ops_rx_frames / _eapol / _delivered / _dropped / _bad
```

The RX half therefore needs **`sta_ops=1` + `eapol_rx=1` + the station
authorized** (hostapd sets `authorized=1` via `.change_station` on the open
association; the driver logs it) **+ the drain being driven** (the completion
ring does not self-drain; the host action is the consumer).

**Frame-timing note:** the DHCPDISCOVER is a broadcast data frame from the client
MAC; `hsop_rx_parse` finds the station by source MAC, and `hsop_rx_deliverable`
allows it once authorized. The DHCPOFFER/ACK from the box go out through the TX
half (sec 2) - the client cannot complete DHCP without both halves.

**The `rx_parse=2` g1 id13 path is the diagnostic/alternative path**, not the
primary data RX: the frame family is the firmware's delivered-frame event (the
mgmt delivery half), and whether it also carries post-association data frames is
**[U]** on the bench. It is kept ON in the R3 line because it is the only
delivery that is visible in dmesg per frame; the **dp drain is the primary** and
its counters are the R3 RX datum.

## 2. The TX half - the AP's DHCPOFFER leaves through `data_tx`

Merged implementation (`wifi-data-tx`, task-150):

```
ndo_start_xmit (the AP netdev xmit)
  -> hi5622_data_tx_xmit() (hi5622_data_tx.c)
       802.3 parse -> peer-aware decision (the sta-ops table; EAPOL before
       authorization, data only for authorized peers) -> 802.11 FromDS MPDU
       (addr1=DA/addr2=BSSID/addr3=SA, LLC/SNAP, optional Protected bit)
       -> a coherent pool buffer (16 x 1024 B)
  -> hi5622_dp_tx_data_post() (hi5622_dp_txrx.c:1734)
       gate dptx_write_gate() = dp_setup done + this load's key-0x0320 TXQ
       address sync (dp_txq_sync / h2d_txq_addr_sync)
       -> 8-byte MSDU ring entry -> dma_wmb -> packed-index publish into the
          device-RAM MSDU table entry -> read-back -> TXQ-table publish
  -> bounded completion poll (delayed work, data_tx_timeout_ms=200):
       device rptr advance -> skb freed -> the vendor 4/4-like EAPOL-Key
       detector; on timeout the lane CLOSES for the load (no retry)
```

Knobs (all in the 81-param artifact): `data_tx=1` (enable), `data_tx_peer=1`
(require a station-table entry; the diagnostic `0` allows unknown unicast),
`data_tx_protect=0` (Protected bit only for authorized peers/group; `1` force
set, `2` force clear), `data_tx_timeout_ms=200`.

Status/log contract:

    # box
    cat $D/data_tx_status
    data-tx: data_tx=1 peer_required=1 protect=0 timeout_ms=200 stalled=0 failed=0
             pool=16 in_flight=N free=16-N
    data-tx tx: posts=N completed=N protected=N unprotected=N
             dropped(off= gate= peer= unauth= big= short= nonlin= full=) timeouts=N ...
    # dmesg at enable
    data_tx: lane ENABLED (data_tx=1) - 16 in-flight frames x 1024 B coherent ...
    # completion (the good case)
    data_tx: EAPOL-Key msg1/4 TX COMPLETED (peer ..., ... B MPDU, ...)
    # the POST-ONLY case
    data_tx: bounded completion timeout (200 ms): device rptr did not consume the
             posted frame - lane CLOSED for this module load (no retry; ...)

**The dp-air TXQ implementation is merged.** The same `hi5622_dp_tx_data_post()`
is what the `dp_tx_frame` sysfs instrument uses (the instrument is the
wifi-dp-txrx/dp-air path: `tx_msdu_rings` -> the device-RAM MSDU table ->
`txq_table` publish). The difference from `dp_tx_frame` is only the caller: the
data-TX lane builds a real FromDS data MPDU (and does the peer decision), while
`dp_tx_frame` posted an arbitrary test frame. Both share the same underlying
sequence and the same gate (`dp_setup` + `0x0320` sync).

### The one honest gap (do not paper over it)

**EV-278** (firepack/EVIDENCE-INDEX, `wifi-dp-air`/`wifi-ap-start`, 2026-11-27
10:30): on a clean boot with the dp chain up, `dp_tx_frame` **published** (host
wptr 0->1, table wptr=1 rptr=0, `completion_pending=1`) but the MAC device
consumer **never advanced `rptr`** -> POST-ONLY. Conclusion (not a regression):
the host publishes correctly; the MAC TX engine needs configuration/start beyond
the current lanes - vendor TX path likely needs **MAC/PIE/EQM port setup or a
firmware-side TX-queue start** **[U]**. The `data_tx` lane has never been fired;
its own ladder predicts exactly this: `posts=1 completed=0` -> record as
POST-ONLY, do not retry in the boot.

So the **exact missing piece for AP->client data TX** (the thing that makes
`DHCPOFFER` actually fly) is: *the MAC TX-engine/queue start (or the
firmware-side TXQ consumer arm) that advances the device `rptr` after the host
publish.* It is not a host builder bug and not a param: it is the TX-side
sibling of the RX class/route decode. Until it is solved, the TX half's honest
result is POST-ONLY and the R3 PASS is the RX half.

### The host-fed builder self-test (when no client data is available)

The sysfs `data_tx_probe` action runs the **same** builder + ring + TXQ publish
with a synthetic EAPOL-Key msg1-shaped 802.3 frame (destination = the
documentation STA MAC `02:00:68:69:35:02`), so it separates "builder/ring" from
"peer decision":

    echo 1 > $D/data_tx_probe
    cat $D/data_tx_status        # posts=1 completed=1 (or POST-ONLY: completed=0)
    dmesg | tail                 # data_tx: synthetic EAPOL-Key msg1 shape ... posted

This is the sanctioned "host's fed frame" when the client cannot be used (it is
a diagnostic, not an R3 PASS substitute).

## 3. The same-boot dp chain (prerequisite for both the TX gate and the RX drain)

    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/dp_probe                 # one read-only MAC word; probe_ok=1 required
    echo 1 > $D/dp_setup            # E1 rings/table/MAC-reg program (once per load)
    echo 1 > $D/h2d_txq_addr_sync   # == dp_txq_sync: g0 id1 key 0x0320, the TXQ-table devVA
    cat $D/dp_status                # setup_done=1 txq_sent=1 failed=0
    echo 1 > $D/dp_rx_arm           # read-only validation of the live RX bank
    echo 1 > $D/dp_rx_drain         # the RX consumer action (repeat while the client talks)

Expected lines:

    DP txq_sync: g0 id1 key 0x0320 sent with TXQ-table devVA 0x... (...); firmware worker CA 0x81445 stores it ...
    DP rx_drain: drained=N/M cmp_cons=0x... live{...} ... totals{drained=... actions=...}

A refusal (`DP txq_sync: refused - dp_setup has not succeeded`, `DP rx_drain:
REFUSED - dp_rx_arm has not validated the live bank`) is a sequence error: the
dp chain order is probe -> setup -> txq sync -> rx arm -> drain; one setup per
load.

## 4. The DHCP server on the box (exact invocation) and the expected log lines

The box carries dnsmasq (the image rootfs contains the dnsmasq package, incl.
`usr/share/acl.d/dnsmasq_acl.json`; verify `command -v dnsmasq` on the box).
Run **one foreground instance bound to the AP VAP**, DHCP only:

    ip addr add 10.77.0.1/24 dev wlan0
    /etc/init.d/dnsmasq stop                     # the stock LAN instance: deterministic socket + log
    /usr/sbin/dnsmasq --no-daemon \
        --interface=wlan0 --except-interface=lo \
        --dhcp-range=10.77.0.10,10.77.0.99,255.255.255.0,2m \
        --dhcp-option=3,10.77.0.1 --dhcp-option=6,10.77.0.1 \
        --log-queries --log-dhcp --port=0 | tee /var/log/r3-dnsmasq.log

The wrapper also runs `/etc/init.d/firewall stop` first: the freshly created AP
VAP `wlan0` is not in a fw4 zone, so the default input rules would drop the
client's UDP 67 (the DHCPDISCOVER never reaches dnsmasq). The stop is RAM-only;
the next power cycle restores the stock firewall.

* `--port=0` disables the DNS listener (only DHCP matters for the association
  proof; `--log-queries` is harmless and kept for the ladder's exact line);
* `--interface=wlan0` binds only to the AP VAP's address (the stock LAN dnsmasq
  is stopped first so port 67 and the log are deterministic; the next power
  cycle restores the stock service);
* `--no-daemon` + `tee` = the log the Lead reads.

Wrapper: [fixtures/dnsmasq-r3.sh](../fixtures/dnsmasq-r3.sh) (identical content,
box paths). The drain driver is [fixtures/r3-data-ladder.sh](../fixtures/r3-data-ladder.sh).

**The expected DHCP log lines (the R3 RX/TX evidence):**

    dnsmasq-dhcp[NNN]: 1700000001 DHCPDISCOVER(wlan0) 02:00:68:69:35:02
    dnsmasq-dhcp[NNN]: 1700000001 DHCPOFFER(wlan0) 10.77.0.10 02:00:68:69:35:02
    dnsmasq-dhcp[NNN]: 1700000001 DHCPREQUEST(wlan0) 10.77.0.10 02:00:68:69:35:02
    dnsmasq-dhcp[NNN]: 1700000001 DHCPACK(wlan0) 10.77.0.10 02:00:68:69:35:02 <hostname>

(the client MAC is the station's, example `02:00:68:69:35:02`; the timestamp is
dnsmasq's monotonic seconds.) A `DHCPDISCOVER` **without** a lease is the RX
PASS + TX POST-ONLY signature. `DHCPOFFER` present but no `DHCPREQUEST` =
the offer did not reach the client (the TX half or the client's receive).

If dnsmasq complains `no address range available for DHCP request via wlan0`,
the `ip addr add` ran after dnsmasq started (the range's subnet must be on the
interface at startup) - restart in the order above.

## 5. The PASS split (the honest R3 result)

| half | PASS datum | if it fails |
| --- | --- | --- |
| **RX** (client -> host) - **PASS-R3-RX** | dnsmasq `DHCPDISCOVER(wlan0) <client MAC>` **and** `cfg80211_status` `rx frames>=1 delivered>=1` **and/or** `DP rx_drain: drained>=1` | the client did not associate/authorize, the drain did not run, or the frame is dropped at the MAC (case-C class/route); record `sta_ops_rx_dropped/bad` and the dp counters |
| **TX** (host -> client) - **PASS-R3-TX** | `DHCPOFFER` + `DHCPREQUEST` + `DHCPACK`, the client holds `10.77.0.x`, `data_tx_status posts>=1 completed>=1` | POST-ONLY (the EV-278 MAC TXQ consumer) - record `data_tx_status` + the timeout line; the RX PASS stands |
| **safety** | page `0x86807FEF`/state 1/mask 0, no exception, H2D open | power-cycle, record, no retry |

**PASS-R3** is defined as **RX = PASS** and the TX half either PASS or recorded
POST-ONLY. That is the same split the `wifi-assoc-ladder.md` R3 already states:
"(a) the client's DHCP REQUEST must reach the host ... (b) the DHCPOFFER must go
out ... If (b) stalls, the DHCP evidence still proves (a) and the exact TX rptr
stall is the next decode."

## 6. What would close the TX gap (named, not done here)

1. The MAC TX-engine/queue start: compare the vendor's `mac_vap_start`/TXQ
   enable writes against the current `dp_setup` register program; the vendor
   likely programs a per-TID queue enable/credit and a MAC TX DMA start that the
   current lane does not (the RX side's watermark/credit model has a decoded
   sibling).
2. Or the firmware-side TXQ consumer arm (the `0x0320` sync stores the table
   devVA; the consumer side of that table has not been decoded to a start
   condition).
3. A read-only test that separates them: after a POST-ONLY, dump the device-RAM
   MSDU table entry (`dp_txq_table` / `dp_tx_status`) and the TXQ table entry,
   and compare against the vendor's stock-dump values (the dp-tuning lane's
   tables) - the missing field will be in the queue-state word.
