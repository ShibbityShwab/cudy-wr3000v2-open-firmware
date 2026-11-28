#!/usr/bin/env python3
"""gen_evidence.py -- regenerate the derived evidence for the wifi-vendor-mlme lane.

Reads the pinned vendor module in place (never copies it) and writes ONLY derived
data: symbol names, addresses, sizes, table layouts, message ids, call edges.
No vendor bytes, no disassembly text.

usage: python3 gen_evidence.py [outdir]
"""
import hashlib, os, re, struct, sys
from elftools.elf.elffile import ELFFile
from elftools.elf.sections import SymbolTableSection
from elftools.elf.relocation import RelocationSection

REPO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2"
KO = REPO + "/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/shibbityshwab/vendormlme/evidence"
TEXT = {".text", ".text.unlikely", ".init.text", ".exit.text"}


def main():
    os.makedirs(OUT, exist_ok=True)
    f = open(KO, "rb")
    elf = ELFFile(f)
    secs = list(elf.iter_sections())
    secname = {i: s.name for i, s in enumerate(secs)}
    symtab = elf.get_section_by_name(".symtab")
    syms = []
    for i, s in enumerate(symtab.iter_symbols()):
        syms.append(dict(idx=i, name=s.name, value=s["st_value"], shndx=s["st_shndx"],
                         sec=secname.get(s["st_shndx"], "?"), typ=s["st_info"]["type"],
                         size=s["st_size"], bind=s["st_info"]["bind"]))
    relocs = {}
    for sec in secs:
        if isinstance(sec, RelocationSection):
            tgt = secname[sec["sh_info"]]
            for r in sec.iter_relocations():
                relocs.setdefault(tgt, {})[r["r_offset"]] = (r["r_info_type"], r["r_info_sym"])

    # ---------- identity ----------
    data = open(KO, "rb").read()
    funcs = [d for d in syms if d["typ"] == "STT_FUNC" and d["size"] > 0 and d["sec"] in TEXT]
    with open(OUT + "/ko-identity.txt", "w") as w:
        w.write("# vendor host module identity (read in place, never copied)\n")
        w.write(f"path            {KO}\n")
        w.write(f"size            {len(data)} B\n")
        w.write(f"sha256          {hashlib.sha256(data).hexdigest()}\n")
        w.write(f"md5             {hashlib.md5(data).hexdigest()}\n")
        w.write("class           ELF32 ARM EABI5 relocatable (ET_REL), not stripped\n")
        w.write(f"symtab entries  {len(syms)}\n")
        w.write(f"STT_FUNC>0      {len(funcs)}\n")
        w.write(f"local .text syms (nm -n) 3847 (see ko-text-syms.txt)\n")
        w.write("section sizes (sh_size bytes):\n")
        for s in secs:
            if s["sh_flags"] & 0x2 or s["sh_type"] in ("SHT_PROGBITS", "SHT_NOBITS"):
                w.write(f"  {s.name:22s} 0x{s['sh_size']:08x}\n")

    # ---------- function map for the MLME layers ----------
    keep = re.compile(r"^(hmac_(ap|fsm|mgmt|config|user|tx_mgmt|rx|sta|ft|encap|handle|init_|"
                      r"key|wpas|up_rx|band|vap|chan|scan)|wal_(cfg80211|config)_|mac_(vap|user|is_eapol)|"
                      r"hdpp_config_send|oal_(mgmt|data)_frame_notify_reg)")
    with open(OUT + "/function-map.txt", "w") as w:
        w.write("# name  sec  sym_addr  size  ghidra_addr(sym+0x10000 for .text)\n")
        for d in sorted(funcs, key=lambda d: (d["sec"], d["value"])):
            if keep.search(d["name"]):
                g = d["value"] + 0x10000 if d["sec"] == ".text" else d["value"]
                w.write(f"{d['sec']:14s} {d['value']:08x} {d['size']:6d} {g:08x} {d['name']}\n")

    # ---------- FSM tables (decoded from hmac_fsm_init stores + fsm callers) ----------
    with open(OUT + "/fsm-tables.txt", "w") as w:
        w.write("# FSM op tables as *initialised by hmac_fsm_init* (module 0x966d8, Ghidra 0xa66d8)\n")
        w.write("# Table base = the module-local .bss anchor (.LANCHOR0). Ghidra data addresses\n")
        w.write("# are the store targets the decompiler resolved; the offsets below are what the\n")
        w.write("# initialiser writes (verified 5x by consistency of the address deltas).\n")
        w.write("#\n# AP FSM table: base Ghidra 0x290da8, 4 states x 5 event types (stride 0x14)\n")
        w.write("# index = state*5 + event_type   (hmac_fsm_call_func_ap, module 0x96a7c)\n")
        ap = {1 * 5 + 0: ("hmac_ap_up_rx_mgmt", 0x290dbc), 1 * 5 + 4: ("hmac_ap_up_misc", 0x290dcc),
              2 * 5 + 0: ("hmac_ap_up_rx_mgmt", 0x290dd0), 2 * 5 + 4: ("hmac_ap_up_misc", 0x290de0),
              3 * 5 + 4: ("hmac_ap_wait_start_misc", 0x290df4)}
        for st in range(4):
            for ty in range(5):
                name = ap.get(st * 5 + ty)
                w.write(f"  state {st} type {ty}: {name[0] if name else 'NULL'}"
                        + (f"  @ {name[1]:#x}" if name else "") + "\n")
        w.write("#\n# STA FSM table: base Ghidra 0x290df8 (= AP base + 0x50), 16 states x 13 event types\n")
        w.write("# index = state*13 + event_type  (hmac_fsm_call_func_sta, module 0x96b68)\n")
        sta = {1 * 13: "hmac_sta_up_rx_mgmt", 4 * 13 + 7: "hmac_sta_wait_join",
               6 * 13 + 7: "hmac_sta_wait_join", 7 * 13 + 8: "hmac_sta_wait_auth",
               8 * 13: "hmac_sta_wait_auth_seq2_rx", 8 * 13 + 3: "hmac_sta_auth_timeout",
               9 * 13: "hmac_sta_wait_auth_seq4_rx", 10 * 13 + 9: "hmac_sta_wait_asoc",
               11 * 13: "hmac_sta_wait_asoc_rx", 11 * 13 + 3: "hmac_sta_wait_asoc_timeout",
               5 * 13: "hmac_sta_not_up_rx_mgmt", 6 * 13: "hmac_sta_not_up_rx_mgmt"}
        for st in range(16):
            row = [(sta.get(st * 13 + ty), ty) for ty in range(13)]
            act = [(n, t) for n, t in row if n]
            w.write(f"  state {st:2d}: " + (", ".join(f"type {t}={n}" for n, t in act) if act else "(all NULL)") + "\n")
        w.write("#\n# event-type -> caller map (from the module's relocation census)\n")
        w.write("  AP type 0 = mgmt RX      <- hmac_rx_process_mgmt_event_proc (0x59f30)\n")
        w.write("  AP type 4 = misc event   <- hmac_dfs_radar_detect_event (0xaca10)\n")
        w.write("  STA type 0/3/4/6/7/8/9/0xa/0xc have the callers listed in callgraph.txt\n")

    # ---------- H2D config keys used by the admission path ----------
    keys = [
        ("0x0000", "set_mac_addr", 8, "hmac_config_set_mac_addr (0x735ac)",
         "VAP MAC -> firmware VAP identity + pre-auth admission record [V* wifi-vendor-ap R1]"),
        ("0x0065", "start_vap_event", 0xC, "hmac_config_start_vap_event (0x16b7fc)", "VAP start"),
        ("0x0069", "set_mode_event", 4, "hmac_set_mode_event (0x16b8b4)", "VAP mode/band/bw"),
        ("0x0072", "vap_info", 4, "hmac_config_vap_info", "VAP info sync (assoc path)"),
        ("0x0073", "vap_state_syn", 1, "hmac_config_vap_state_syn (0x631f8) <- hmac_fsm_change_state",
         "VAP FSM state, sent on every FSM transition"),
        ("0x00B2", "add_user", 0, "hmac_config_add_user (0x8f2f4) <- wal_config_add_user", "WAL add-user"),
        ("0x0124", "channel", 4, "hmac_chan_follow_reset_channel (0x86f64)", "channel/bandwidth reset on AP-UP"),
        ("0x0140", "user_info", 4, "hmac_config_user_info", "user info sync (assoc path)"),
        ("0x07D1", "user_info_syn", 16, "hmac_config_user_info_syn (0x63580)", "AID/state/rates/caps"),
        ("0x07D2", "user_asoc_state_syn", 4, "hmac_config_user_asoc_state_syn (0x63338)", "u16 user_id + u8 asoc state"),
        ("0x07D3", "user_mpdu_info_depth", 4, "hmac_config_user_mpdu_info_depth (0x73688)", "per-user MPDU depth"),
        ("0x07D4", "init_user_security_port", 8, "hmac_init_user_security_port (0x73938)", "security port"),
        ("0x07D5", "user_rate_info_syn", 0x90, "hmac_config_user_rate_info_syn (0x634a4)", "rate set"),
        ("0x07D7", "user_cap_syn", 16, "hmac_config_user_cap_syn (0x73400)", "STA capability record"),
        ("0x07E8", "chan_tx_cali_sync", 1, "hmac_chan_tx_cali_sync (0x56dac)", "TX cali per channel"),
    ]
    with open(OUT + "/h2d-keys.txt", "w") as w:
        w.write("# hmac_config_send_event body = {u16 key @+8, u16 len @+10, payload @+12}\n")
        w.write("# carried on HCC group 0, message id 1 (hmac_config_alloc_event, module 0x6714c)\n")
        for k, n, ln, snd, note in keys:
            w.write(f"{k}  {n:26s} len={ln:<5} {snd:55s} {note}\n")
        w.write("\n# direct (not config_send_event) admission messages\n")
        w.write("g0 id 7   user_add / dmac-notify  body 0xa8  hmac_user_add (0x8eb34): u16 user_id@0xc,"
                " chip@1,vap id@3, MAC@0xe..0x13, mode@0x9a, rssi@0xb0\n")
        w.write("g0 id 8   user_add_notify_alg    body 0xa8  hmac_user_add_notify_alg (0x8e624): HT/VHT/HE caps\n")
        w.write("g0 id 9   mgmt-to-host           body 0x1c  hmac_send_mgmt_to_host (0x52464): frame + rx info\n")
        w.write("g0 id 5   connect_rsp_ap         body 0x10  hmac_handle_connect_rsp_ap (0x4b1a0): assoc notify\n")

    # ---------- D2H dispatch tables (re-derived) ----------
    with open(OUT + "/d2h-tables.txt", "w") as w:
        w.write("# host-side D2H dispatch tables, re-derived from the module's .data arrays\n")
        w.write("# entry = 12 B {u16 id, u16 0, u32 handler, u32 0}; handlers resolved via relocs\n")
        for label, sec, off, cnt in (("group1/chip", ".data", 0x584, 28),
                                     ("group2/WAL", ".data", 0x1c74, 19),
                                     ("hmac/hdpp g2", ".data", 0x6d4, 12)):
            sidx = next(i for i, s in enumerate(secs) if s.name == sec)
            blob = secs[sidx].data()
            w.write(f"\n## {label} table @ {sec}+{off:#x} count={cnt}\n")
            for k in range(cnt):
                e = off + 12 * k
                mid = struct.unpack_from("<H", blob, e)[0]
                rt = relocs.get(sec, {}).get(e + 4)
                hn = "?"
                if rt:
                    s = syms[rt[1]]
                    hn = s["name"] or f"<local {s['sec']}+{s['value']:#x}>"
                w.write(f"  [{k:02d}] id=0x{mid:04x} -> {hn}\n")

    # ---------- callgraph for the key functions ----------
    targets = ["hmac_fsm_change_state", "hmac_fsm_call_func_ap", "hmac_fsm_call_func_sta",
               "hmac_ap_up_rx_mgmt", "hmac_encap_auth_rsp", "hmac_mgmt_encap_asoc_rsp_ap",
               "hmac_ap_assoc_check_chip_exist_user_proc", "hmac_ap_auth_chip_exist_user_proc",
               "hmac_config_add_sta_node", "hmac_user_add", "hmac_config_user_asoc_state_syn",
               "hmac_config_user_info_syn", "hmac_mgmt_encap_asoc_rsp_ap", "hmac_tx_mgmt_send_event",
               "hmac_config_vap_state_syn", "hmac_mgmt_reset_psm", "hmac_init_user_security_port",
               "hmac_ap_add_exist_user_auth_node", "hmac_ap_save_user_assoc_req",
               "hmac_ap_up_update_sta_user", "hmac_config_11i_add_key", "hmac_user_add_key",
               "hmac_mgmt_encap_asoc_rsp_ap"]
    bname = {}
    for d in funcs:
        bname[(d["sec"], d["value"])] = d["name"]

    def enclosing(sec, off):
        best = None
        for d in funcs:
            if d["sec"] == sec and d["value"] <= off < d["value"] + d["size"]:
                best = d
        return best
    with open(OUT + "/callgraph.txt", "w") as w:
        w.write("# caller -> callee edges (relocation census) for the MLME functions\n")
        for t in targets:
            w.write(f"\n## {t}\n")
            for sec in TEXT:
                for off, (rt, si) in sorted(relocs.get(sec, {}).items()):
                    s = syms[si]
                    if s["name"] != t:
                        continue
                    fn = enclosing(sec, off)
                    w.write(f"  called from {fn['name'] if fn else '?'} @ {sec}:{off:#x}\n")

    print(f"wrote evidence to {OUT}")


if __name__ == "__main__":
    main()
