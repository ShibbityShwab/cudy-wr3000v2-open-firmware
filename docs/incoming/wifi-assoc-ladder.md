# THE ASSOCIATION LADDER (2026-11-29) - the open-AP path to a live client

State: the F1-closed line + the combined module (`bbe3e091`: `mgmt_tx` + `rx_parse`) makes the
AP emit, receive and respond (R1 proved the probe-req delivered to hostapd + the probe response
transmitted). The remaining rungs, one fresh boot each, the slot zero (`0x407D0AEC`) every time,
the AP started once via `apstart-guard.sh` (the log at `/var/log/hostapd-ap.log`):

## THE AP-START ORDER (one shot per boot - the guard enforces it)

1. wpad stop + `wifi down` (the stock wpad service's hostapd must be gone)
2. `iw phy phy0 interface add wlan0 type __ap` + `ip link set wlan0 up`
3. **C2**: `echo 1 > $D/h2d_ctx_create` then `$D/h2d_txq_sync72` (the context create needs the
   interface to exist - a C2 before the interface is refused with "Resource busy")
4. ONE hostapd (`-B -t -f /var/log/hostapd-ap.log -P ...`); a stacked or failed start wedges
   the driver's AP state ("Unable to setup interface") for the whole boot - do NOT retry;
   power-cycle instead. `apstart-guard.sh start` performs all four steps and verifies.

## R1b - the AUTH exchange (the combined module)

The F1-closed line + `mgmt_tx=1 mgmt_rx=0 rx_parse=2`. The client auth attempt.
PASS = `rx_parse mgmt delivered ... subtype 0x0b` + `frame post 'mgmt_tx'` (subtype 0x0b) +
the hostapd log's `IEEE 802.11: authenticated`.

## R2 - the ASSOC (+ `sta_ops=1`)

Same + `sta_ops=1` (the driver's `.add_station`; it is fail-closed at `sta_ops=0`).
PASS = the hostapd log's `AP-STA-CONNECTED` (the assoc response accepted; the station entry).

## R3 - the DATA path (the open network has no 4-way)

Same + the `rx_parse=2` data path (`netif_rx`) for the client's DHCP frames; the box runs
dnsmasq on wlan0 (`/usr/sbin/dnsmasq --interface=wlan0 --dhcp-range=... --no-daemon`);
the AP->client data TX = the driver's data path (the `data_tx` knob; the dp-air TXQ work).
PASS = the client gets a DHCP lease (the live client) - the reach-the-client goal.

## THE WPAD CONFLICT (2026-11-29 - found while debugging the AP start)

The stock image runs its own **wpad service** (`/etc/init.d/wpad` -> the ujail hostapd
`-s -g /var/run/hostapd/global`), which procd **respawns** and which holds the wiphy's
global hostapd state and `/var/run/hostapd/global`. A manual AP start fights it: the
symptoms are `pidof hostapd` = 2-3 instances, an empty `-f` log, and the hostapd's
`Unable to setup interface` / `AP-DISABLED` (the driver's AP start refused). A reboot does
NOT clear it (wpad starts at boot). `tools/apstart-guard.sh` now stops the service first
(`/etc/init.d/wpad stop` + `wifi down`), verifies zero instances, then recreates wlan0 and
starts ONE hostapd with `-f /var/log/hostapd-ap.log`. Any manual AP start must do the same.

## Notes

- The open network (the current hostapd conf `key_mgmt=NONE`) skips the WPA 4-way; the
  WPA2 variant needs the `eapol_rx=1` + the hostapd `wpa=2` fixtures (the wifi-wpa-static lane).
- The 5 GHz variant rides the same ladder once the 5G emission (the hardware boundary) is
  solved; the 2.4 path is the live one.
- Safety: no rmmod, one hostapd (the guard), the slot zero is a RAM write (a reboot clears
  it), rollback = power-cycle + the plain PD4 line.

## R3 FIXTURES (the DHCP server on the box)

The box has `/usr/sbin/dnsmasq`. After the R2 assoc succeeds, give the AP subnet an address
and run dnsmasq on wlan0 (a foreground instance, one daemon):

    ip addr add 10.77.0.1/24 dev wlan0
    /usr/sbin/dnsmasq --no-daemon --interface=wlan0 --except-interface=lo \
        --dhcp-range=10.77.0.10,10.77.0.99,255.255.255.0,2m \
        --dhcp-option=3,10.77.0.1 --dhcp-option=6,10.77.0.1 \
        --log-queries --log-dhcp --port=0      # no DNS listener; DHCP only

--port=0 disables DNS (only the DHCP service matters for the association proof); the DHCP log
lines (`DHCPDISCOVER`/`DHCPOFFER`/`DHCPREQUEST`/`DHCPACK`) are the R3 PASS evidence. The
client's lease + the `iw dev wlan0 link` are the final "live client" markers.

**The AP->client data TX is the remaining driver piece**: the mgmt carrier is proven (g0 id6);
the DATA path needs the TXQ/descriptor publish (the dp-air lane's dp_tx_frame is POST-ONLY and
the MAC consumer does not advance rptr - see EV-278 in EVIDENCE-INDEX.md). R3 therefore has two
halves: (a) the client's DHCP REQUEST must reach the host (the rx_parse data path, netif_rx),
(b) the DHCPOFFER must go out (the data TX path, the MAC TXQ). If (b) stalls, the DHCP evidence
still proves (a) and the exact TX rptr stall is the next decode.
