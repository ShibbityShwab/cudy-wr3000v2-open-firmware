# Standard OpenWrt Wi-Fi mode (design - not yet in the staged image)

**Status:** design only. The staged boot-test image fc4369ba uses the proven direct-hostapd path
(/usr/sbin/hi5622-load + /etc/hi5622/hostapd-wpa2.conf). This note specifies the standard
netifd/wpad path for the next image rebuild, with the exact files and the switch procedure.

## Why it is not the default yet

- The bench policy keeps main.autoload=0 (the fire lane requires module=0 on a fresh boot).
- Without the module loaded before netifd/wpad configures radios, a /etc/config/wireless radio
  has no phy and does nothing. The standard path therefore needs autoload=1 (or an explicit
  hi5622-load before "wifi up") and the local-only firmware present at boot.
- The direct-hostapd path is hardware-proven (AP-ENABLED, WPA2 4-way); the netifd/wpad path is not.

## Files for the next image

### /etc/config/wireless (target base-files)

    config wifi-device 'radio0'
        option type 'mac80211'
        option path 'pci0000:00/0000:00:00.0'
        option channel '6'
        option band '2g'
        option htmode 'HT20'
        option disabled '0'

    config wifi-iface 'default_radio0'
        option device 'radio0'
        option network 'lan'
        option mode 'ap'
        option ssid 'cudy-ap-test'
        option encryption 'psk2'
        option key 'test-passphrase-121'
        option disabled '0'

Notes: the driver is a cfg80211 full-MAC, not mac80211; the wifi-scripts mac80211.sh backend is
the nl80211 path and is expected to work, but must be proven. The path must match the live phy
(readlink -f /sys/class/ieee80211/phy*/device on the booted image; the PCI endpoint is
0000:00:00.0). The PSK is the project test credential, replace for deployment.

### /etc/config/hi5622

    config driver 'main'
        option autoload '1'          # required for boot-time wpad
        option fw_path 'hi_wifi/FIRMWARE.F1b.bin'
        option wifi_block_path 'hi_wifi/wifi_block.bin'

    config ap 'ap'
        option enabled '0'           # 0 = let netifd/wpad own the AP, not the direct hostapd
        option mode 'standard'
        option config '/etc/hi5622/hostapd-wpa2.conf'

### /usr/sbin/hi5622-load (standard mode branch)

    APMODE=$(uci -q get hi5622.ap.mode || echo direct)
    if [ "$APMODE" = standard ]; then
        wifi config 2>/dev/null || true
        wifi up || logger -t hi5622 "wifi up failed"
        exit $?
    fi

(The existing direct branch stays byte-identical for ap.enabled=1 / mode direct.)

## Switch procedure on a booted image

1. uci set hi5622.main.autoload=1; uci set hi5622.ap.mode=standard; uci commit hi5622
2. Ensure /lib/firmware/hi_wifi/{FIRMWARE.F1b.bin,wifi_block.bin} are present (local-only push).
3. Reboot (or: hi5622-load start, then "wifi up").
4. Verify: iw dev (wlan0 AP), logread | grep hostapd (AP-ENABLED via the global ctrl), client 4-way,
   data ping. Any failure: set ap.mode=direct and use the proven hostapd path.

## Acceptance for the next image

- The standard path is accepted only after a PASS-FULL boot with the AP started by netifd/wpad
  (no hand-run hostapd), WPA2 client connected, data plane per the D374b lane.
- Until then the direct-hostapd path remains the documented, supported bench path.
