# THE ASSOCIATION LADDER (2026-11-29) - the open-AP path to a live client

State: the F1-closed line + the combined module (`bbe3e091`: `mgmt_tx` + `rx_parse`) makes the
AP emit, receive and respond (R1 proved the probe-req delivered to hostapd + the probe response
transmitted). The remaining rungs, one fresh boot each, the slot zero (`0x407D0AEC`) every time,
the AP started once via `apstart-guard.sh` (the log at `/var/log/hostapd-ap.log`):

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

## Notes

- The open network (the current hostapd conf `key_mgmt=NONE`) skips the WPA 4-way; the
  WPA2 variant needs the `eapol_rx=1` + the hostapd `wpa=2` fixtures (the wifi-wpa-static lane).
- The 5 GHz variant rides the same ladder once the 5G emission (the hardware boundary) is
  solved; the 2.4 path is the live one.
- Safety: no rmmod, one hostapd (the guard), the slot zero is a RAM write (a reboot clears
  it), rollback = power-cycle + the plain PD4 line.
