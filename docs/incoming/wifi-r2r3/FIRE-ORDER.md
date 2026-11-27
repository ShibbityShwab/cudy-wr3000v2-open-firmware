# FIRE-ORDER - R2 (assoc) and R3 (data/DHCP): load-line-only rungs on the current h2role artifact

**Lane:** `wifi-r2r3` (host-only preparation; **this lane never fires**),
2026-12-01 (repo-ledger clock). The Lead fires: recovery door READY
(`tools/recovery-card.sh`), bench link PASS (`tools/bench-link.sh`), a human at
the bench, UART capture **read-only** to an absolute path. **One rung per fresh
power-cycled boot; one module load per boot; never `rmmod`; no flash.**

**Ledger prior that governs:** the newest `mem-entries.md` entry, **2026-11-29 18:00** ("the DEFINITIVE FINAL STATE"): the beacon, the AP, the mgmt delivery and
the admission record have each been proven, but **no boot yet has the role-1
admission record, the beacon and the client's unicast auth in the same boot**
(the circularity). **R2/R3 are therefore the "next boot" rungs: they are fired on
the boot where the client authenticates.** If the auth does not come, R2/R3 are
not fired; the gate rows below name the fallbacks.

**The module for every rung:** `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko`
**427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`,
81 params**, byte-identical to the `wifi-h2-role` fire artifact (this lane
re-derived it from the current h2role tree; see [REPORT.md](REPORT.md) sec 2 and
[evidence/01-verify.txt](evidence/01-verify.txt)). The firmware is unchanged:
`FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`
(928,920 B). **No new build is required for R2 or R3.**

The three insmod lines are canonical in [fixtures/fire-lines.env](fixtures/fire-lines.env)
and printable with `sh tools/fireline.sh r2|r3|wpa2`; the KAT asserts every
parameter name in them exists in the artifact (a load can never fail on an
unknown parameter).

---

## 0. Host preflight (offline, before any bench action)

    # 1. the artifact pins
    sha256sum /home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko
        # expect d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c
    stat -c %s /home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko   # 427528
    modinfo /home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko | grep -c '^parm:'  # 81
    sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
        # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1

    # 2. the lane KAT (host-only)
    .provision-venv/bin/python opensource/docs/incoming/wifi-r2r3/tools/kat-r2r3.py

    # 3. the bench gates
    tools/bench-link.sh                      # must PASS
    tools/recovery-card.sh                   # must say READY
    tools/fire-preflight.sh                  # PASS; STATUS.md names the delivery plan

STOP on any mismatch. The fire is RAM-only: a module load + the slot-zero RAM
write; no firmware patch, no NAND write, no recovery cycle needed.

## 1. The rung order (one fresh power-cycled boot per row)

| # | rung | line | the one variable | PASS datum |
| ---: | --- | --- | --- | --- |
| **R2** | the **ASSOC** | `sh tools/fireline.sh r2` | `sta_ops=0 -> 1` vs the h2role H2 line | hostapd `AP-STA-CONNECTED` + `sta_ops: STA <mac> added ...` + `cfg80211_status` `stations=1` |
| **R3** | the **DATA/DHCP** | `sh tools/fireline.sh r3` | R2 + `eapol_rx=1 data_tx=1` (+ the dp chain + dnsmasq) | split: dnsmasq `DHCPDISCOVER` (RX proven) and `DHCPOFFER`/lease (needs the TX consumer) |
| **R3W** | the **WPA2** variant | `sh tools/fireline.sh wpa2` (same line) | the hostapd `wpa=2` fixture | GTK installed, EAPOL msg1/msg3 TX, msg2/msg4 RX, `PTKINITDONE`/`AP-STA-CONNECTED` + lease |
| (alt) | the **PD17** coexistence route | `sh tools/fireline.sh pd17` | the doublemac module + PD17 firmware | the record **and** the beacon in one boot (the sibling lane's rung; run it when R2's precondition fails) |

Each row is a **fresh** boot (the previous boot ends with a power-cycle). Never
combine rows in one boot; never change two knobs in one rung.

## 2. The common boot (every rung; inherited, unchanged)

Deploy (once per boot), verify on the box:

    tools/rscp.sh /home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    tools/rscp.sh /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin \
        root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin
    tools/rscp.sh tools/apstart-guard.sh root@192.168.1.1:/root/apstart-guard.sh
    ssh root@192.168.1.1 \
        'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
                  /lib/firmware/hi_wifi/FIRMWARE.PD13R.bin'
        # expect d27174c7...f35c and cfe24bfb...037b1

If `/proc/modules` lists `hi5622_wifi`, **power-cycle** - never `rmmod`.

**ONE load** (the rung's line from `tools/fireline.sh <rung>`; the full text is
in [fixtures/fire-lines.env](fixtures/fire-lines.env)). The line sets **62 of the
artifact's 81 parameters** - the remaining 19 keep their compiled fail-closed
defaults, exactly as in the `wifi-h2-role` fire recipe:

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        <THE RUNG'S LINE, one line, verbatim>

Knob readback (must be these; a wrong value = wrong module or a typo):

    for p in sta_ops eapol_rx data_tx data_tx_peer data_tx_protect \
             data_tx_timeout_ms rx_parse mgmt_tx mgmt_filter set_mac_twice \
             role_temp_write allow_frames; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # R2 : 1 0 0 1 0 200 2 1 1 1 1 64
        # R3 : 1 1 1 1 0 200 2 1 1 1 1 64
        # base h2role control: 0 0 0 1 0 200 2 1 1 1 1 64

The **boot ladder** (endpoint `0000` ONLY; release `0x5A5A` only - inherited
verbatim from `../wifi-fw-admit/FIRE-RECIPE.md` H3):

    D=/sys/bus/pci/devices/0000:00:00.0
    for a in prepare upload verify seed hcc_arm hcc_loop; do echo 1 > $D/$a; sleep 1; done
    echo 1 > $D/release
    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                    # exactly phy0
    cat $D/boot $D/status                       # page 0x86807FEF / state 1 / mask 0

**STOP** if the page/state/mask is not golden, any gate refused, or the load line
was rejected.

**The one pre-AP RAM write** (the F1-closed slot zero; RAM only):

    bar0write4 0x407D0AEC 0x00000000
    bar0read4  0x407D0AEC                       # MUST read 0x00000000

Read-only pre-checks (from the h2role recipe; a non-matching value = wrong boot,
power-cycle, do not fire):

    bar0read4 0x4082CBF0     # byte 1 (bits 8-15) MUST be 0x00 (the driver owns the role window)
    bar0read4 0x40816408     # published per-link MUST be 0x00174BF0

**The AP start** (one hostapd, ch6, open, with the wpad guard):

    sh /root/apstart-guard.sh start
    grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0

Then the **host observer scan** (the beacon datum; the R2/R3 precondition):

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he
        # expect 1 BSS, BSSID 02:00:68:69:35:01

**A different BSSID or a missing SSID = STOP the rung** (the client would
address a BSSID we do not own, or the beacon lottery is against this boot; the
rung is not a datum). Record and power-cycle.

---

## 3. R2 - the ASSOC rung (`sta_ops=1`)

**What it proves:** hostapd's kernel station add reaches the driver's
`.add_station`, the per-STA firmware context is posted, and the assoc response
completes the association (`AP-STA-CONNECTED`). The client must already be
authenticating (the campaign gate).

**Precondition check (all must hold on this boot, else STOP and use the gate
rows in sec 6):**

1. the observer sees the SSID (beacon on air);
2. the client's auth is delivered: `dmesg | grep -E "rx_parse .*subtype 0x0b|mgmt delivered|mgmt TX posted"` and/or hostapd
   `/var/log/hostapd-ap.log` has `IEEE 802.11: authenticated`;
3. the admission record is present (the role-1 row): `bar0read4 0x4023F264` low
   half `0x000B` and `bar0read4 0x4023F268` = the VAP MAC word `0x68693501`
   (the h2role H6.4 readbacks). If the row is `0x0009` (role 0) the unicast
   assoc frames drop at the MAC and R2 cannot pass - record it and fall through
   to the PD17/h2role gate row.

**Stimulus (one dedicated station, MAC recorded):**

    # from the observer host (open network)
    nmcli device wifi connect cudy-ap-test-he
    # or: iw dev <CLIENT> connect cudy-ap-test-he 2437

Then the read-only packs:

    sh /root/mgmtfire-check.sh post          # if the mgmt-carrier checker is on the box
    cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status | grep -E '^(sta-ops|mgmt|data-tx)'
    dmesg | grep -E "sta_ops|frame post 'sta_user_add'|frame post 'sta_asoc_syn'|AP-STA-CONNECTED"
    grep -E "authenticated|associated|AP-STA-CONNECTED|Could not add STA|association failed" \
        /var/log/hostapd-ap.log

**Expected dmesg (in order):**

    frame post 'sta_user_add': g0 id7 total 180 B ... posted
    frame post 'sta_asoc_syn': g0 id1 total 32 B ... posted
    sta_ops: STA 02:00:68:69:35:02 added (AID 1, vap 0, band 0): firmware context committed
             (g0 id7 user_add 180 B + g0 id1 cmd 0x7d2 asoc state 1); host station table=1
    sta_ops: CHANGE_STATION 02:00:68:69:35:02: authorized=1 ...   (open network: hostapd
                                                                     authorizes on assoc)

**PASS - R2 (all of it, in this order):**

1. safety: page `0x86807FEF` / state 1 / mask 0 / slot 0; H2D `phase=ACTIVE ok=2
   timeout=0 refused=0`; no exception line;
2. `sta_ops: STA <mac> added (...)` + the two `frame post` lines;
3. `cfg80211_status` `sta-ops:` line: `stations=1 added=1 refused=0` and the
   `sta-ops wire:` line `user_add=1 asoc_syn=1`;
4. hostapd: `wlan0: STA <mac> IEEE 802.11: associated (aid <n>)` and
   `AP-STA-CONNECTED`;
5. the client shows connected (`nmcli device status` -> connected,
   `iw dev <CLIENT> link` -> the AP BSSID).

**Record:** the dmesg lines verbatim, the `cfg80211_status` line, the hostapd
log, the client MAC/AID, the observer scan, page/state/mask.

**Clean-negative shapes (record, do not retry in the boot):**

| observation | meaning | next |
| --- | --- | --- |
| `sta_ops: .add_station ... NOT posted (...)` | the per-STA firmware context was refused (frame budget / HCC gate) | record; R2 cannot complete this boot -> power-cycle; the budget is `allow_frames=64` - if it says budget exhausted, the boot also ran the full filter/response set, re-roll once |
| `sta_ops: STA ... added` + hostapd `association failed` | the firmware context committed but the assoc response was not accepted | record hostapd + client state; the on-air/frame-content question, not an R2 param issue |
| hostapd `Could not add STA to kernel driver` | `.add_station` returned an error | read the driver line for the exact refusal; if `-EOPNOTSUPP`, the loaded module is not `sta_ops=1` (check the readback) |
| hostapd `authenticated` but no `associated` and no driver line | the assoc request never reached `.add_station` | the delivery gate (rx_parse channel fix / case-C) - see sec 6 |

---

## 4. R3 - the DATA/DHCP rung (`eapol_rx=1 data_tx=1` + the dp chain + dnsmasq)

**What it proves:** the client's DHCP frames reach the host stack (the RX half)
and the AP's DHCPOFFER leaves through the data TX path (the TX half). The RX half
uses the same `hi5622_sta_ops_rx_deliver()` path from both entry points (the
`rx_parse` g1 id13 data hand-off and the primary dp completion-ring drain). The
TX half is `hi5622_data_tx_xmit()` -> `hi5622_dp_tx_data_post()` (MSDU ring ->
device-RAM table publish -> TXQ-table publish).

**Sequence after AP-ENABLED (and after R2's assoc PASS on this boot; R3 is the
same boot only if the rung order says so - the one-rung-per-boot rule means R3
is its own fresh boot with `sta_ops=1` already in the line):**

1. **The dp chain** (same boot; needed by `data_tx`'s post gate and by the RX
   drain):

       D=/sys/bus/pci/devices/0000:00:00.0
       cat $D/dp_probe                       # one read-only MAC word; probe_ok=1
       echo 1 > $D/dp_setup
       echo 1 > $D/h2d_txq_addr_sync         # alias of dp_txq_sync (key 0x0320)
       cat $D/dp_status                      # setup_done=1 txq_sent=1 failed=0
       echo 1 > $D/dp_rx_arm                 # validates the live RX bank (read-only)
       cat $D/data_tx_status                 # data-tx: posts=0 completed=0 in_flight=0 free=16

2. **The DHCP server on the box** (exactly as the assoc ladder, plus the stock
   dnsmasq stop so the log and the socket are deterministic). Push the two
   box-side fixtures first (once per boot is enough):

       tools/rscp.sh opensource/docs/incoming/wifi-r2r3/fixtures/dnsmasq-r3.sh \
           root@192.168.1.1:/root/r3-dnsmasq.sh
       tools/rscp.sh opensource/docs/incoming/wifi-r2r3/fixtures/r3-data-ladder.sh \
           root@192.168.1.1:/root/r3-data-ladder.sh
       ssh root@192.168.1.1 'sh /root/r3-dnsmasq.sh'     # foreground; the DHCP log
       # it runs: ip addr add 10.77.0.1/24 dev wlan0; /etc/init.d/dnsmasq stop;
       #          dnsmasq --no-daemon --interface=wlan0 --except-interface=lo \
       #            --dhcp-range=10.77.0.10,10.77.0.99,255.255.255.0,2m \
       #            --dhcp-option=3,10.77.0.1 --dhcp-option=6,10.77.0.1 \
       #            --log-queries --log-dhcp --port=0 | tee /var/log/r3-dnsmasq.log
   # and, before dnsmasq: /etc/init.d/firewall stop (the AP VAP is not in a fw4
   # zone, so the default input rules would drop the client's UDP 67)

   (`--port=0` = DHCP only, no DNS; `--interface=wlan0` = only the AP VAP. The
   stock image dnsmasq serves the LAN and fw4 is stopped for the test; both are
   undone by the next power cycle.)

3. **The RX drain** (the completion ring is host-driven - it does not drain
   itself; run it while the client does DHCP):

       sh /root/r3-data-ladder.sh drain      # bounded: 300 x `echo 1 > $D/dp_rx_drain`, 0.2 s apart

4. **The client** (the live client; open network): `nmcli device wifi connect
   cudy-ap-test-he` (NetworkManager runs DHCP itself), or `iw ... connect` +
   `udhcpc -i <client>`.

5. **The TX builder self-test** (host-fed frame; separates "builder/ring" from
   "peer decision" when no client data is available):

       echo 1 > $D/data_tx_probe             # synthetic EAPOL-Key msg1 shape through the same ring
       cat $D/data_tx_status                 # posts=1 completed=1 (or POST-ONLY: completed=0)

**Expected evidence:**

    # box, dnsmasq (the RX half - the decisive R3 datum):
    dnsmasq-dhcp[...]: 1 DHCPDISCOVER(wlan0) 02:00:68:69:35:02
    dnsmasq-dhcp[...]: 1 DHCPOFFER(wlan0) 10.77.0.10 02:00:68:69:35:02
    dnsmasq-dhcp[...]: 1 DHCPREQUEST(wlan0) 10.77.0.10 02:00:68:69:35:02
    dnsmasq-dhcp[...]: 1 DHCPACK(wlan0) 10.77.0.10 02:00:68:69:35:02 <hostname>

    # box, counters:
    cfg80211_status  sta-ops wire: ... rx frames>=1 eapol=0 delivered>=1 dropped=0 bad=0
    cfg80211_status  data-tx tx: posts>=1 completed>=1 ... (or completed=0 = POST-ONLY)
    dmesg            data_tx: EAPOL-Key msg1/4 TX COMPLETED (...)   [only if completed]
    dmesg            data_tx: bounded completion timeout (...) lane CLOSED   [POST-ONLY case]

    # box, DP:
    dp_status        setup_done=1 txq_sent=1 failed=0
    dmesg            DP rx_drain: drained=N ... totals{drained=... actions=...}

    # client:
    ip addr show <CLIENT> | grep 10.77.0          # the lease
    ip neigh                                      # the 10.77.0.1 gateway
    ping -c 3 10.77.0.1

**PASS - R3 is split, and the split is the honest result:**

* **PASS-R3-RX (the goal of the RX half):** dnsmasq logs `DHCPDISCOVER(wlan0)`
  from the client MAC **and** `cfg80211_status` shows `rx frames>=1 delivered>=1`
  (the frames reached the host stack through the sta-ops `netif_rx` path).
* **PASS-R3-TX (the TX half):** `DHCPOFFER` + `DHCPREQUEST` + `DHCPACK` + the
  client holds a `10.77.0.x` lease **and** `data_tx_status` `posts>=1
  completed>=1`. If `completed` stays 0/the lane logs the bounded timeout, the
  result is **POST-ONLY** (EV-278): the host posted, the MAC consumer did not
  advance - record it verbatim, the RX half is still a PASS.
* **Safety (always):** page `0x86807FEF` / state 1 / mask 0, no exception, H2D
  lane open.

**Never** in R3: a second `dp_setup` (one per load), a drain after the RX lane
closed (`DP rx_drain: REFUSED - the RX lane is already closed`), a retry of a
POST-ONLY frame, a budget change mid-boot.

---

## 5. R3W - the WPA2 variant (same R3 line; the `wpa=2` fixture)

The full procedure is [WPA2.md](WPA2.md). In one line: the R3 line already sets
`wpa_keys=1` (the GTK path) and now `eapol_rx=1 data_tx=1` (the 4-way), so the
WPA2 rung **swaps only the hostapd fixture** - push
[fixtures/hostapd-wpa2.conf](fixtures/hostapd-wpa2.conf), substitute a throwaway
PSK **on the box only**, `sh /root/apstart-guard.sh start /etc/hi5622/hostapd-wpa2.conf`,
then the client connects with that PSK. PASS: `key_add`/`set_default_key` lines
(GTK), the 4 EAPOL frames (msg1/msg3 TX completed, msg2/msg4 RX delivered),
hostapd `pairwise key handshake completed` + `AP-STA-CONNECTED`, then the DHCP
half exactly as R3.

**Expected additional dmesg/log:**

    cfg80211: add_key posted (g0 id1 cmd 0x0078 'key_add', 96 B, ... class=data ...)
    cfg80211: set_default_key posted (g0 id1 cmd 0x0079 'key_default', 68 B, ...)
    data_tx: EAPOL-Key msg1/4 TX COMPLETED (...)     / msg3/4 ...
    sta-ops wire: ... rx eapol>=2 delivered>=2 ...
    hostapd: wlan0: STA <mac> WPA: pairwise key handshake completed (RSN)
    hostapd: wlan0: STA <mac> IEEE 802.11: associated (aid <n>) / AP-STA-CONNECTED

---

## 6. Decision/gate table (one row per fresh boot; never relax a gate in a boot)

| observation | meaning | next |
| --- | --- | --- |
| auth delivered, beacon on air, record role 1 | the campaign gate is open on this boot | fire R2 |
| auth delivered, record role 0 (`0x0009`), beacon on air | the H1 shape; the unicast admission may still drop | record; R2 may still be attempted only if hostapd reaches `authenticated`; otherwise the record route |
| beacon absent, record present | the role1-record/beacon exclusivity (16:30/18:00) | the PD17 line (`tools/fireline.sh pd17`) or the H2 role window; R2 not fired |
| auth frames arrive but `rx_parse ... refused reason=bad-channel` | the campaign's 17:00 delivery gate; the fix is the staged `wifi-rx-payload2` channel delta (not merged into the h2role tree) | merge that delta (another lane) or use the legacy `mgmt_rx=1` path in a separate boot; never both RX paths |
| `rx_parse g1 id13 frame` present but no `mgmt delivered` | cfg80211/hostapd registration timing; the frame was not consumed | record; re-roll once; not an R2/R3 param issue |
| R2: post refusal / `Could not add STA` | see the R2 clean-negative table | record; power-cycle; do not retry in the boot |
| R3: `DHCPDISCOVER` absent | no client data frame reached the host: either the client did not associate/open-DHCP, or the RX drain did not run, or the station was not `authorized=1` | check the `sta_ops: CHANGE_STATION ... authorized=` line and the drain log; the RX half is the datum |
| R3: `DHCPOFFER` absent with `DHCPDISCOVER` present | the TX half: the MAC TXQ consumer (EV-278 POST-ONLY) | record `data_tx_status` + the timeout line; the RX PASS stands |
| any mask/exception/page anomaly | not a rung datum | power-cycle, capture, record; no retry |

## 7. Rollback (RAM-only; no flash, no recovery cycle)

| case | action |
| --- | --- |
| params only | power-cycle; reload the **base h2role control line** (`sh tools/fireline.sh base`, `sta_ops=0 eapol_rx=0 data_tx=0`) - no build |
| module revert | re-push `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` (`d27174c7`, 81 params) and load the H2 line; or the doublemac `f2d277e9` (80 params) with the same line **without** `role_temp_write` |
| WPA2 revert | `sh /root/apstart-guard.sh stop` and power-cycle; the next boot restores the stock dnsmasq/wpad |
| dnsmasq revert | power-cycle (the stock `/etc/init.d/dnsmasq` starts again); or `/etc/init.d/dnsmasq start` if the boot continues |
| any firmware/exception anomaly | power-cycle; the firmware is PD4 bytes (RAM copy), so nothing persistent needs reverting; record the page/mask and the UART capture |
| known-good module | firepack `_controls/image3-a717c86d/hi5622_wifi.ko` (358,544 B, the shipped IMAGE #3 module) if the whole lineage must be abandoned |

The module is never removed with `rmmod` after the CPU release; a different
module is a different boot. The flash is never touched.

## 8. Never-do list (inherited, every rung)

1. Never write CA `0x400392F0`; never read the RC misc window
   `0x10161000..0x1016ffff`; never touch endpoint `0001:00:00.0`.
2. Never `rmmod`; one module load per boot; a reload is a reboot.
3. Never re-post a consumed frame; never a second `0x0065`; never a second
   `0x0006`; never a second slot-zero write.
4. Never `echo 3 > $D/h2d_ctx_create` (TYPE 1 only; the guard does it).
5. Never `mgmt_rx=1` together with `rx_parse=2` (double delivery).
6. Never write `0x4082CBF0` from the shell on the h2role line (the driver owns
   the role window; a nonzero pre-route byte makes it refuse).
7. Never set `vap_add_body6=2` with `set_mac_twice=1`; never `vap_wait_valid=1`
   on the h2role line.
8. Never post a DHCP/ARP frame from the box's own stack expecting it to fly
   without the dp chain; `data_tx_probe` is the sanctioned builder self-test.
9. Never type to the UART tty; capture read-only to an absolute path.
10. Never flash, never write a kernel slot.

---

## 9. THE FIRE ORDER (one line)

**R2 (`sh tools/fireline.sh r2`, `sta_ops=1`) on the boot whose client authenticates -> fresh boot -> R3 (`sh tools/fireline.sh r3`, `sta_ops=1 eapol_rx=1 data_tx=1` + the dp chain + dnsmasq on `wlan0`) -> fresh boot -> R3W (same line, the `wpa=2` fixture + a box-only throwaway PSK); if the auth/beacon/record precondition fails, fire the PD17 line first (`sh tools/fireline.sh pd17`, the doublemac module + `FIRMWARE.PD17.bin`), then R2/R3.**
