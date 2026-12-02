#!/usr/bin/env python3
"""elfinfo.py - section/symbol layout of the pinned vendor module (ET_REL) and how it
maps onto the Ghidra dump addresses (dump_addr = ?).
Reads: rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
"""
import sys
from elftools.elf.elffile import ELFFile
from collections import Counter, defaultdict

KO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
f = open(KO, "rb")
e = ELFFile(f)
print("sections:")
for i, s in enumerate(e.iter_sections()):
    if s["sh_flags"] & 2 or s.name in (".text", ".text.unlikely", ".init.text"):
        print("  %-2d %-22s addr=0x%06x size=0x%06x flags=0x%x" % (i, s.name, s["sh_addr"], s["sh_size"], s["sh_flags"]))
symtab = e.get_section_by_name(".symtab")
syms = []
secidx = {}
for i, s in enumerate(e.iter_sections()):
    secidx[i] = s.name
for sym in symtab.iter_symbols():
    if sym["st_info"]["type"] in ("STT_FUNC", "STT_NOTYPE") and sym["st_shndx"] not in ("SHN_UNDEF",):
        sec = secidx.get(sym["st_shndx"], str(sym["st_shndx"]))
        syms.append((sym.name, sym["st_value"], sec, sym["st_size"], sym["st_info"]["type"]))
cnt = Counter(s[2] for s in syms)
print("symbol count by section:", dict(cnt))
# known functions to test dump mapping
want = ["hmac_config_send_event", "oal_netbuf_is_tcp_ack", "deinit_dev_excp_handler",
        "hmac_config_send_deauth", "hmac_mgmt_rx_delba", "wal_config_add_vap",
        "hmac_config_add_vap_sync_all", "hmac_chan_tx_cali_sync", "hmac_set_mode_event"]
for w in want:
    for name, val, sec, size, typ in syms:
        if name == w:
            print("%-32s value=0x%06x sec=%-14s size=0x%x" % (name, val, sec, size))
# print first 8 functions in .text.unlikely and .init.text
for target in (".text.unlikely", ".init.text"):
    got = [(n, v, sz) for (n, v, s, sz, t) in syms if s == target]
    got.sort(key=lambda x: x[1])
    print(target, "first:", got[:6], "... n=", len(got))
