# RUNBOOK-EDCA - the stock EDCA-opt payload tail (g0 id 0x1d) on the IMAGE #3 merged module lineage

**Lane:** `wifi-fire-prep` TASK 1 (EDCA payload fix), 2026-11-28. **This lane never
fires.** The Lead fires with the resident bench procedure: bench link PASS,
recovery card READY, human at the bench, UART capture read-only. One change per
fire, one rung per fresh boot, no in-place retry, one load per boot. Inherit
**all** non-negotiables from `../app-ie-image3/FIRE-RECIPE.md`,
`../wifi-f1-from-capture/FIRE-RECIPE.md` and `../wifi-ax-he-caps/FIRE-RECIPE.md`:
recovery armed, UART read-only (never write to the tty), never write CA
0x400392f0, never read the RC misc window 0x10161000..0x1016ffff, never rmmod
after the CPU release, never touch endpoint 0001:00:00.0, page/state/mask
anomaly -> power-cycle. The ladder and PASS/FAIL/STOP rules are the
wifi-f1-from-capture recipe sec. 2/3, re-derived for the merged lineage.

**Module under test:** the host-built `hi5622_wifi.ko` of this lane - the
**IMAGE #3 merged module tree** (a717c86d source) + `patches/0001-edca-payload-tail.patch`
only (the FIRE-RECIPE sec. 1 delta: `memset(f->payload + 20u, 0xff, 40u)` inside
`h2d_build_g0_id1d_edca_opt()`; the stock payload is 20 x 00 then 40 x ff),
installed form (`strip-kmod.sh NO_RENAME=1`):

    /tmp/fireprep-edca-art/hi5622_wifi.ko
    358,568 B  sha256 fc674e57d2c5d2d365c1ab534998560eabdbc90f1fb65496f35f775f230293f7
    64 params (the IMAGE #3 base set, UNCHANGED - no parameter added)
    .text 160,608 B sha256 b1bb89a08ba057d6a376b1c2b9680a908e9cfe9882da9f8f02c6cd530b81878e
    vermagic 6.18.60 SMP mod_unload ARMv7 p2v8, depends cfg80211

If the deployed file does not match, STOP (wrong build). The image's own
module `a717c86d` (358,544 B, 64 params) is the accepted IMAGE #3 module; this
rung replaces it on a fresh boot so the ONLY wire delta is the EDCA payload
tail (the frame class the merged module's `echo edca > $D/h2d_send` grammar
already emits, now with the stock payload bytes).

**The question this fire answers** (wifi-f1-from-capture sec. 3): does the
stock-shaped g0 id29 EDCA timeout frame unblock the F1 failure - does the
laptop's auth now produce **host RX frames > 0** with the handshake page still
golden? The outcome is a discriminator either way.

**Placement note:** the merged module carries the complete H2D send path
(h2d_send budget/gates/grammar). The EDCA builder is reached as
`echo edca > $D/h2d_send` (dst 0, fa 0, fb 4, fc 0, payload 0x3c). No other
driver rung is enabled for this fire: the 5 GHz chain stays fail-closed
(`band5g=0 vap5g=0 desc_table=0 dfs_mode=0`).

---

## H0 - host preconditions (read-only)

    uname -r                                    # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect fc674e57d2c5d2d365c1ab534998560eabdbc90f1fb65496f35f775f230293f7
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko   # 358568
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 64
    modinfo -p /lib/modules/6.18.60/hi5622_wifi.ko | grep '^h2d_send_budget'   # present
    modinfo -F vermagic /lib/modules/6.18.60/hi5622_wifi.ko
        # 6.18.60 SMP mod_unload ARMv7 p2v8
    ls /lib/firmware/hi_wifi/FIRMWARE.PD4.bin /lib/firmware/hi_wifi/wifi_block.bin
    cat /etc/hi5622/FIRMWARE-POLICY.txt          # firmware is never packaged

STOP if the module sha/size/param count differs (wrong build). A fresh
power-cycle before the load is required (the image boots with
`hi5622.main.autoload=0`, so no module is loaded; if `/proc/modules` lists
`hi5622_wifi`, the load-time parameters cannot be changed - reboot, never
rmmod).

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH. The image answers SSH at **192.168.1.1**
(image #3 acceptance; the bench host also carries 192.168.1.88/24). Push the
rebuilt module first (attended; local artifact, never committed):

    scp /tmp/fireprep-edca-art/hi5622_wifi.ko root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko

The shipped `/usr/sbin/hi5622-load` is the fixed IMAGE #3 loader, so load by
explicit insmod. **The exact option set = the image #3 packaged defaults
(`/etc/modprobe.d/hi5622-wifi.conf`) + the last session's app-ie-fire knobs
(he_caps=1) + the box's current parameter values (ap_chan_wait_ms=0), with the
5 GHz chain fail-closed.** No `app_ie` knobs exist on this module (the base
set only - 64 params):

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 scan_dwell_ms=60 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
        rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
        wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
        scan_band_cfg=0 band5g=0 vap5g=0 ap_chan_wait_ms=0 desc_table=0 \
        dfs_mode=0 he_caps=1 ba_enable=0 mgmt_tx=0 mgmt_rx=0 sta_ops=0 \
        eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 data_tx_protect=0 \
        data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 \
        rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0

Verify the knobs (the box's current values, all of):

    for p in beacon_static rx_enable h2d_send_budget band5g vap5g \
             ap_chan_wait_ms desc_table dfs_mode he_caps; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 10 0 0 0 0 0 1

STOP if any value differs. `ap_chan_wait_ms=0` is the box's current accepted
2.4 GHz value (the 5 GHz chain is off, so the channel wait is inert);
`he_caps=1` is the last session's HE AP state.

## H2 - boot ladder / golden state (read-only evidence)

**BENCH CORRECTION (2026-11-27 fire, 4 boots of evidence): the C2 ctx-create
must be TYPE 1 (`echo 1`), NOT the loader's type 3.** Type 3 leaves the
firmware mask 0x12 and the H2D dispatcher stops acking every frame after the
C2 pair (the user_add/vap_add announces hang with out[0]=0x8). Type 1 keeps
mask 0 / golden:1 and the whole AP plan consumes. **The interface must be
created BEFORE the C2 pair** (see H3) so the lone g0 id7 user_add gets the
clean pre-ACTIVE refusal - posting it in ACTIVE phase faults the firmware
(mask 0x12/0x18).

Wait for the wiphy (the module owns the ready handshake), create the AP
interface FIRST (the pre-ACTIVE user_add refusal), then run the C2 pair with
the type-1 grammar:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
        # dmesg must show: frame post 'user_add': REFUSED (core phase is not
        # ACTIVE ...) - no device write. This order is REQUIRED: the lone
        # g0 id7 user_add posted in ACTIVE phase faults the firmware.
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (not 3!)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status
        # counters: ok=2 timeout=0 refused=0 ...
        # gates: ... real_msg=ok ... out[0]=0x00000000 mbox_inflight=0x00000000
    cat $D/boot $D/status
        # boot page 0x86807FEF, state 1, mask 0  (golden; mask must stay 0)

STOP if `ok!=2`, any gate refuses, or the page/state/mask is not golden.

## H3 - 2.4 GHz AP up + the RX baseline (wifi-f1-from-capture P0.5)

The accepted IMAGE #3 2.4 GHz fixtures. For the EDCA discriminator use the
**open HE AP** (the open auth is the minimal stimulus that is known to produce
0 host frames - the F1 baseline):

    # the interface was already created in H2 (pre-C2 order); only link it up:
    ip link set wlan0 up
    /usr/sbin/hostapd -B -t -P /var/run/hi5622-hostapd.pid /etc/hi5622/hostapd-open-ax.conf
    # (alternative proven fixture: /etc/hi5622/hostapd-wpa2-wpa3.conf, SSID
    #  cudy-wr3000v2-wpa23 - the auth type does not change the discriminator)
    dmesg | tail -40                            # AP-ENABLED expected

Baseline (P0.5): laptop auth/assoc attempt <= 3 tries against the AP; read the
driver's RX counters + `dmesg`. Record host frames and any DR0 producer
movement. **Baseline host frames = 0 is the known failure and the expected
entry state** (the F1 symptom: the scan/probe responses work, the association
does not complete, host RX stays 0). Record the counter reads before moving on.

## H4 - F-A (single EDCA frame; wifi-f1-from-capture sec. 2)

    1. read the gates + page (H2) and `cat $D/h2d_status` (out[0], mbox_inflight,
       counters).
    2. echo edca > $D/h2d_send            # dst 0; fb 4; payload 20 x 00 + 40 x ff
    3. expect within the driver's bounded timeout (dmesg):
       - "H2D edca: frame 72 B in a 72 B node committed on SR0 slot ... CONSUMED
         after 0 polls; core phase=ACTIVE"  (the post line; node_len=72)
       - no D2H reply is expected (the firmware handler CA 0xB568C sends none);
         completion without a reply is PASS.
    4. re-read page/state/mask: 0x86807FEF / 1 / 0 required. Exceptions => STOP.
    5. RX test: laptop auth/assoc <= 3 tries; read the RX counters + dmesg;
       record host frames.

## H5 - F-A2 (bounded burst) - only if F-A is clean and the RX test is still 0

The merged module's per-load budget is cumulative (`frames_sent >= budget`
refuses). F-A consumed 1 of the 10 loaded, so raise the budget to **11** to
permit exactly the 10 supervised posts (~0.4 s apart, the stock cadence is one
per ~0.44 s per chip):

    echo 11 > /sys/module/hi5622_wifi/parameters/h2d_send_budget
    cat /sys/module/hi5622_wifi/parameters/h2d_send_budget    # 11
    for i in $(seq 1 10); do echo edca > $D/h2d_send; sleep 0.4; done

(Note: the wifi-f1-from-capture recipe says "echo 10"; in the merged module
that would leave only 9 posts after F-A - the 11 here is the exact budget for
10 posts. Do not exceed one burst per boot.)

Same gates/observables as F-A; stop on the first exception. RX test after the
burst (laptop auth/assoc <= 3 tries; record host frames + any DR0 producer
movement).

## H6 - PASS / FAIL / STOP (wifi-f1-from-capture sec. 3)

* **PASS**: host RX frames > 0 (laptop associates / D2H data flows), page still
  `0x86807FEF/7/2`-class golden and mask 0 => the EDCA-context class was (part
  of) the F1 gate; report and proceed to the BA/rate-control rungs.
* **FAIL**: frames stay 0 with the page golden and no exception => **F1 is not
  a missing H2D message.** Record the outcome, stop the host-message search,
  escalate per the recipe sec. 4 (stock-control on the same host port, then
  firmware-internal RX init, then the host delivery layer).
* **STOP immediately**: any exception (mask != 0), page not golden, out[0]
  stuck, ETE stuck producer, module warning, or UART panic. No retry in the
  same boot; power cycle to clear; restore the previous module
  (`a717c86d`); note it in the ledger.
* **Never**: write CA `0x400392F0`; send g2-id29 (pointer payload, no firmware
  handler); add an H2D heartbeat (it is D2H); send key 0x0004 (the stock never
  does); loop the burst; rmmod after the CPU release.

## H7 - evidence to capture

`h2d_status` before/after each step, page/state/mask reads, the dmesg post
lines (the "H2D edca: frame 72 B in a 72 B node" line), any exception, the
laptop auth result + host frame counters, the UART log (absolute path). Save
under `build/` (gitignored) and add a ledger entry; update README.md with the
outcome.
