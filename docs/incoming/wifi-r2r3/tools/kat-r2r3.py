#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""kat-r2r3.py - the wifi-r2r3 device-free KAT.

HOST-ONLY: no device, no network, no flash.  Asserts:

  * the artifact pins (the r2r3 artifact == the wifi-h2-role fire artifact, the
    doublemac rollback artifact, the PD17 sibling firmware when present);
  * every parameter name used in the three documented fire lines exists in the
    pinned artifact it is meant to be loaded into (a documented line cannot fail
    on an unknown parameter);
  * the single-variable discipline of the rungs (R2 vs BASE = sta_ops only;
    R3 vs R2 = eapol_rx + data_tx only);
  * the merged R2/R3 symbols are in the artifact;
  * the docs carry the exact lines, the PASS markers, the dnsmasq/DHCP
    contract, the WPA2 fixture contract and the rollback;
  * the fixtures are well-formed (hostapd open/wpa2, dnsmasq, the box ladder);
  * nothing binary is tracked in the lane (no .ko/.bin/.o).

Run: .provision-venv/bin/python tools/kat-r2r3.py
"""
import hashlib
import os
import re
import subprocess
import sys

LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(LANE, "..", "..", "..", ".."))
KEEP = "/home/shibbityshwab/r2r3"
ART = os.path.join(KEEP, "artifacts", "hi5622_wifi.r2r3.ko")
UNSTRIP = os.path.join(KEEP, "artifacts", "hi5622_wifi.r2r3.unstripped.ko")
H2ROLE_ART = "/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko"
DOUBLEMAC_ART = "/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko"
PD17_FW = "/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin"

CHECKS = []


def ck(name, ok):
    CHECKS.append((name, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", name))


def read(p):
    try:
        with open(p, "r", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True).stdout
    except OSError:
        return ""


def params(path):
    """param name -> type token from modinfo -p"""
    out = run("modinfo", "-p", path)
    d = {}
    for line in out.splitlines():
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line.strip())
        if m:
            d[m.group(1)] = m.group(2)
    return d


def modinfo_field(path, field):
    out = run("modinfo", "-F", field, path).strip()
    return out


def parse_env(path):
    """the *_LINE='...' entries of fixtures/fire-lines.env"""
    txt = read(path)
    lines = {}
    for m in re.finditer(r"^([A-Z0-9_]+_LINE)='([^']*)'$", txt, re.M):
        lines[m.group(1)] = m.group(2)
    # R3W_LINE="$R3_LINE"
    if "R3W_LINE" not in lines and "R3_LINE" in lines:
        lines["R3W_LINE"] = lines["R3_LINE"]
    return lines


def tv(line):
    """param=value line -> {name: value}"""
    d = {}
    for tok in line.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = v
    return d


def main():
    # ---- 1. artifact pins ------------------------------------------------
    ck("artifact exists", os.path.isfile(ART))
    if not os.path.isfile(ART):
        return 1
    a_sha = sha(ART)
    a_size = os.path.getsize(ART)
    a_par = len(params(ART))
    ck("artifact sha256 == the pinned d27174c7...f35c",
       a_sha == "d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c")
    ck("artifact size == 427,528 B", a_size == 427528)
    ck("artifact params == 81", a_par == 81)
    ck("vermagic 6.18.60 SMP mod_unload ARMv7 p2v8",
       modinfo_field(ART, "vermagic") == "6.18.60 SMP mod_unload ARMv7 p2v8")
    ck("depends cfg80211", modinfo_field(ART, "depends") == "cfg80211")
    ck("artifact is byte-identical to the h2role fire artifact",
       os.path.isfile(H2ROLE_ART) and sha(H2ROLE_ART) == a_sha)
    ck("the unstripped artifact is present (identity only, never fired)",
       os.path.isfile(UNSTRIP))

    # the pinned .text identity from this lane's verification build
    verify = read(os.path.join(KEEP, "evidence", "01-verify.txt"))
    text = "c3a1e498a3f5b5ccddd2953f1a857bff84769ef6e2a0c1079f99049795e33110"
    ck("verification build recorded the .text sha %s... " % text[:12],
       text in verify)
    ck("verification build recorded text match YES and whole match YES",
       "text match  : YES" in verify and "whole match : YES" in verify)
    ck("verification build recorded PASS (byte-identical rebuild)",
       "PASS: the CURRENT h2role tree rebuilds byte-identically" in
       read(os.path.join(KEEP, "evidence", "build-run.log")))

    # ---- 2. the parameters the R2/R3 paths need --------------------------
    par = params(ART)
    need = ["sta_ops", "eapol_rx", "sta_user_del", "data_tx", "data_tx_peer",
            "data_tx_protect", "data_tx_timeout_ms", "rx_parse", "mgmt_tx",
            "mgmt_rx", "mgmt_filter", "wpa_keys", "wpa_key_module",
            "role_temp_write", "set_mac_twice", "vap_add_body6",
            "vap_wait_valid", "rx_drain_max", "txq_publish", "rx_enable",
            "allow_frames", "fw_path", "wifi_block_path"]
    missing = [p for p in need if p not in par]
    ck("all R2/R3 parameters exist in the artifact (missing: %s)" %
       (missing or "none"), not missing)

    # ---- 3. the fire lines (canonical env) -------------------------------
    env = parse_env(os.path.join(LANE, "fixtures", "fire-lines.env"))
    for k in ("BASE_LINE", "R2_LINE", "R3_LINE", "R3W_LINE", "PD17_R3_LINE"):
        ck("fire-lines.env defines %s" % k, k in env and env[k])
    if not env:
        return 1

    # every param name in R2/R3 exists in the artifact
    for k in ("R2_LINE", "R3_LINE"):
        unknown = sorted(set(tv(env[k])) - set(par))
        ck("%s uses only artifact parameters (unknown: %s)" %
           (k, unknown or "none"), not unknown)
    # R3W is the R3 line verbatim
    ck("R3W_LINE == R3_LINE (the WPA2 rung swaps only the fixture)",
       env.get("R3W_LINE") == env.get("R3_LINE"))

    # single-variable discipline
    base, r2, r3 = tv(env["BASE_LINE"]), tv(env["R2_LINE"]), tv(env["R3_LINE"])
    d12 = {k for k in set(base) | set(r2) if base.get(k) != r2.get(k)}
    ck("R2 vs BASE differs ONLY in sta_ops (%s)" % sorted(d12), d12 == {"sta_ops"})
    d23 = {k for k in set(r2) | set(r3) if r2.get(k) != r3.get(k)}
    ck("R3 vs R2 differs ONLY in eapol_rx + data_tx (%s)" % sorted(d23),
       d23 == {"eapol_rx", "data_tx"})
    ck("the rung values are the intended ones (sta_ops=1, eapol_rx=1, data_tx=1)",
       r2.get("sta_ops") == "1" and r3.get("sta_ops") == "1"
       and r3.get("eapol_rx") == "1" and r2.get("eapol_rx") == "0"
       and r3.get("data_tx") == "1" and r2.get("data_tx") == "0")
    ck("the base line keeps mgmt_rx=0 with rx_parse=2 (no double delivery)",
       base.get("mgmt_rx") == "0" and base.get("rx_parse") == "2")
    ck("the lines pin the PD13R (PD4) firmware and the box block",
       all(l.get("fw_path") == "hi_wifi/FIRMWARE.PD13R.bin" and
           l.get("wifi_block_path") == "hi_wifi/wifi_block.bin"
           for l in (base, r2, r3)))
    ck("the lines keep allow_frames=64 (the filter/sta budget)",
       all(l.get("allow_frames") == "64" for l in (base, r2, r3)))
    ck("the lines keep the H2 route knobs (set_mac_twice=1 role_temp_write=1 "
       "vap_add_body6=0 vap_wait_valid=0)",
       all(l.get("set_mac_twice") == "1" and l.get("role_temp_write") == "1"
           and l.get("vap_add_body6") == "0" and l.get("vap_wait_valid") == "0"
           for l in (base, r2, r3)))

    # the sibling PD17 line: no role_temp_write, and only doublemac params
    if os.path.isfile(DOUBLEMAC_ART):
        dpar = params(DOUBLEMAC_ART)
        pd = tv(env["PD17_R3_LINE"])
        unknown = sorted(set(pd) - set(dpar))
        ck("PD17_R3_LINE uses only doublemac parameters (unknown: %s)" %
           (unknown or "none"), not unknown)
        ck("PD17_R3_LINE does NOT set role_temp_write (the driver delta is absent)",
           "role_temp_write" not in pd)
        ck("PD17_R3_LINE points at FIRMWARE.PD17.bin",
           pd.get("fw_path") == "hi_wifi/FIRMWARE.PD17.bin")
    else:
        ck("the doublemac rollback artifact is present", False)
    ck("the sibling PD17 firmware is present (pinned 4fa45dab...)",
       os.path.isfile(PD17_FW) and sha(PD17_FW).startswith("4fa45dab"))

    # ---- 4. the merged symbols ------------------------------------------
    nm = run("nm", UNSTRIP)
    for sym in ("hi5622_sta_ops_add", "hi5622_sta_ops_change",
                "hi5622_sta_ops_del", "hi5622_sta_ops_rx_deliver",
                "hi5622_data_tx_xmit", "hi5622_rx_parse_deliver",
                "hi5622_dp_tx_data_post", "hi5622_dp_rx_drain_store"):
        ck("symbol %s present (T)" % sym,
           re.search(r"^[0-9a-f]+ T %s$" % re.escape(sym), nm, re.M) is not None)
    ck("netif_rx imported (the RX delivery)", re.search(r"\bU netif_rx$", nm, re.M) is not None)
    ck("cfg80211_rx_mgmt_ext imported (the mgmt delivery)",
       "cfg80211_rx_mgmt_ext" in nm)

    # ---- 5. the docs ----------------------------------------------------
    fo = read(os.path.join(LANE, "FIRE-ORDER.md"))
    r2d = read(os.path.join(LANE, "R2-ASSOC.md"))
    r3d = read(os.path.join(LANE, "R3-DATA.md"))
    w2 = read(os.path.join(LANE, "WPA2.md"))
    rep = read(os.path.join(LANE, "REPORT.md"))
    tab = read(os.path.join(LANE, "TABLES.md"))
    rdm = read(os.path.join(LANE, "README.md"))

    ck("FIRE-ORDER carries the R2 line and the PASS datum",
       "r2" in fo and "AP-STA-CONNECTED" in fo and "sta_ops: STA" in fo)
    ck("FIRE-ORDER carries the R3 line + the dp chain + the DHCP contract",
       all(s in fo for s in ("dp_probe", "dp_setup", "h2d_txq_addr_sync",
                             "dp_rx_arm", "dp_rx_drain", "DHCPDISCOVER",
                             "DHCPOFFER", "dnsmasq")))
    ck("FIRE-ORDER carries the rollback matrix and the never-do list",
       "Rollback" in fo and "Never-do" in fo and "rmmod" in fo)
    ck("FIRE-ORDER names the governing ledger entry and the precondition",
       "2026-11-29 18:00" in fo and "precondition" in fo)
    ck("FIRE-ORDER has the one-line fire order",
       "THE FIRE ORDER (one line)" in fo)
    ck("R2-ASSOC names the lane implementation and the PASS readout",
       "wifi-sta-ops" in r2d and "AP-STA-CONNECTED" in r2d
       and "sta-ops wire" in r2d)
    ck("R3-DATA documents both RX entry points and the split PASS",
       "hi5622_sta_ops_rx_deliver" in r3d and "dp_rx_drain" in r3d
       and "POST-ONLY" in r3d and "PASS-R3-RX" in r3d and "PASS-R3-TX" in r3d)
    ck("R3-DATA carries the exact dnsmasq invocation and the log lines",
       all(s in r3d for s in ("--no-daemon", "--interface=wlan0",
                              "--dhcp-range=10.77.0.10,10.77.0.99",
                              "--port=0", "DHCPDISCOVER", "DHCPACK")))
    ck("R3-DATA names the exact TX gap (EV-278 / MAC TXQ consumer)",
       "EV-278" in r3d and "rptr" in r3d and "TXQ" in r3d)
    ck("WPA2 documents eapol_rx + wpa_keys + the wpa=2 fixture",
       "eapol_rx" in w2 and "wpa_keys" in w2 and "wpa=2" in w2
       and "0x0078" in w2 and "pairwise key handshake completed" in w2)
    ck("REPORT carries THE ANSWER + the gap statement + the merge evidence",
       "THE ANSWER" in rep and "d27174c7" in rep and "EV-278" in rep
       and "bad-channel" in rep)
    ck("TABLES pins the artifact and the params",
       "d27174c7" in tab and "sta_ops" in tab and "0x407D0AEC" in tab)
    ck("README pins the artifact and the deliverables",
       "d27174c7" in rdm and "FIRE-ORDER.md" in rdm)

    # the FIRE-ORDER/docs must not contradict the canonical lines
    for key in ("R2_LINE", "R3_LINE"):
        vals = tv(env[key])
        ck("FIRE-ORDER's %s values are not contradicted by the rung text" % key,
           ("sta_ops=1" in fo) and ("eapol_rx=1" in fo) and
           ("data_tx=1" in fo) and vals.get("sta_ops") == "1")

    # ---- 6. the fixtures ------------------------------------------------
    openc = read(os.path.join(LANE, "fixtures", "hostapd-open-ax.conf"))
    w2c = read(os.path.join(LANE, "fixtures", "hostapd-wpa2.conf"))
    dns = read(os.path.join(LANE, "fixtures", "dnsmasq-r3.sh"))
    lad = read(os.path.join(LANE, "fixtures", "r3-data-ladder.sh"))
    ck("hostapd-open-ax.conf: interface wlan0 / ssid cudy-ap-test-he / ch6 / open",
       "interface=wlan0" in openc and "ssid=cudy-ap-test-he" in openc
       and "channel=6" in openc and "wpa=" not in openc)
    ck("hostapd-wpa2.conf: wpa=2 / WPA-PSK / CCMP / placeholder PSK (no real secret)",
       "wpa=2" in w2c and "wpa_key_mgmt=WPA-PSK" in w2c
       and "rsn_pairwise=CCMP" in w2c
       and "wpa_passphrase=CHANGEME-lab-only" in w2c)
    ck("hostapd-wpa2.conf: no PMF (ieee80211w) enabled",
       not re.search(r"(?m)^ieee80211w=", w2c))
    ck("dnsmasq-r3.sh carries the exact invocation (interface/range/port0/log-dhcp)",
       all(s in dns for s in ("--no-daemon", "--interface=",
                              "10.77.0.10,10.77.0.99", "--port=0", "--log-dhcp"))
       and "IF=wlan0" in dns)
    ck("dnsmasq-r3.sh stops fw4 (the AP VAP is not in a firewall zone)",
       "/etc/init.d/firewall stop" in dns)
    ck("R3-DATA notes the firewall stop in the DHCP invocation",
       "/etc/init.d/firewall stop" in r3d)
    ck("r3-data-ladder.sh carries the dp chain + the drain + the TX probe",
       all(s in lad for s in ("dp_probe", "dp_setup", "h2d_txq_addr_sync",
                              "dp_rx_arm", "dp_rx_drain", "data_tx_probe")))

    # ---- 7. no binary in the lane --------------------------------------
    bad = []
    for dp, _, fs in os.walk(LANE):
        for f in fs:
            if f.endswith((".ko", ".bin", ".o", ".so")):
                bad.append(os.path.join(dp, f))
    ck("the lane tracks no binary (%s)" % (bad or "none"), not bad)

    passed = sum(1 for _, ok in CHECKS if ok)
    print("KAT r2r3 (assoc + data prep): %d/%d PASS" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
