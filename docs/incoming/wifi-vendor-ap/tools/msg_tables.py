#!/usr/bin/env python3
"""Dump the module's hcc dispatch tables (group1/2/3) with their msg ids and handlers.

Reads the local vendor .ko in place (no copy): pyelftools + relocation resolution.
Only derived ids/handler names are printed; no vendor bytes.
"""
import struct, sys
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

KO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"

f = open(KO, "rb")
elf = ELFFile(f)
secs = [s for s in elf.iter_sections()]
symtab = elf.get_section(elf.get_section_by_name(".symtab").name) if False else elf.get_section_by_name(".symtab")

# symbol table access
sym_by_idx = {}
for i, s in enumerate(symtab.iter_symbols()):
    sym_by_idx[i] = s

def symname(shndx, value):
    # best-effort: find symbol at (shndx,value)
    for i, s in sym_by_idx.items():
        if s["st_shndx"] == shndx and s["st_value"] == value and s.name:
            return s.name
    return None

# relocations for a target section (by sh_info)
def relocs_for(target_sec):
    out = []
    for sec in elf.iter_sections():
        if isinstance(sec, RelocationSection) and sec["sh_info"] == target_sec["sh_index"]:
            out.extend(list(sec.iter_relocations()))
    return out

# preload reloc maps: (shndx) -> dict(offset -> (sym, type))
relmap = {}
for sec in elf.iter_sections():
    if isinstance(sec, RelocationSection):
        tgt = sec["sh_info"]
        m = relmap.setdefault(tgt, {})
        for r in sec.iter_relocations():
            m[r["r_offset"]] = (r["r_info_sym"], r["r_info_type"])

def secdata(sec):
    if sec["sh_type"] == "SHT_NOBITS":
        return bytearray(sec["sh_size"])
    b = bytearray(sec.data())
    if len(b) < sec["sh_size"]:
        b.extend(b"\x00" * (sec["sh_size"] - len(b)))
    return b

def read_u32_resolved(sec_idx, off):
    """read a 4-byte little-endian word at sec+off, resolving an ABS32 reloc if present."""
    sec = secs[sec_idx]
    data = secdata(sec)
    raw = struct.unpack_from("<I", data, off)[0]
    m = relmap.get(sec_idx, {})
    if off in m:
        si, ty = m[off]
        s = sym_by_idx.get(si)
        if s is not None:
            # REL: addend in place; value could be a section symbol (addr 0) + addend
            if ty in (2,):  # R_ARM_ABS32
                return s["st_value"] + raw, symname(s["st_shndx"], s["st_value"]) or ("sec%d" % s["st_shndx"]), s["st_shndx"]
    return raw, None, None

def fmt_ptr(sec_idx, off):
    v, nm, shndx = read_u32_resolved(sec_idx, off)
    if nm:
        return v, nm
    # direct: resolve by (shndx,value) match
    sname = None
    if shndx is not None:
        sname = symname(shndx, v - _addend_of(sec_idx, off))
    return v, sname or ("0x%x" % v)

def _addend_of(sec_idx, off):
    sec = secs[sec_idx]
    data = secdata(sec)
    return struct.unpack_from("<I", data, off)[0]

# locate section indexes
def sidx(name):
    for i, s in enumerate(secs):
        if s.name == name:
            return i
    raise KeyError(name)

TEXT = sidx(".text")
DATA = sidx(".data")
RODATA = sidx(".rodata")

# resolve the literal pointers in hmac_main_init at text+0x3f968 / 0x3f96c
g2tab, g2name, _ = read_u32_resolved(TEXT, 0x3f968)
g3tab, g3name, _ = read_u32_resolved(TEXT, 0x3f96c)
print("hmac_main_init literals: g2tab=0x%x (%s)  g3tab=0x%x (%s)" % (g2tab, g2name, g3tab, g3name))

# .LANCHOR1 referenced at wal_main_init 0x123cd4 (group2 table) and hmac_main_init 0x3f770 (group1)
def movw_sym(off):
    m = relmap.get(TEXT, {})
    si, ty = m[off]
    return sym_by_idx[si]

s1 = movw_sym(0x3f770)   # group1 table
print("hmac_main_init group1 table symbol: name=%s shndx=%d value=0x%x" % (s1.name, s1["st_shndx"], s1["st_value"]))
s2 = movw_sym(0x123cd4)  # group2 table
print("wal_main_init group2 table symbol: name=%s shndx=%d value=0x%x" % (s2.name, s2["st_shndx"], s2["st_value"]))

# group1 table: known from decompile: &_LANCHOR1 = .data+0x584, count 0x1c, entry 12 bytes
def dump_table(sec_idx, base, count, label):
    print("\n== %s @ sec%d+0x%x count=%d ==" % (label, sec_idx, base, count))
    sec = secs[sec_idx]
    data = secdata(sec)
    for k in range(count):
        off = base + k * 12
        if off + 12 > len(data):
            break
        id0, id1 = struct.unpack_from("<HH", data, off)
        ptr, nm = fmt_ptr(sec_idx, off + 4)
        extra = struct.unpack_from("<I", data, off + 8)[0]
        print("  [%02d] +0x%04x  u16=0x%04x/0x%04x  fn=0x%x %-40s extra=0x%x"
              % (k, off, id0, id1, ptr, nm, extra))

dump_table(DATA, s1["st_value"] if s1["st_shndx"] == DATA else 0x584, 0x1c, "group1 (chip) table")
dump_table(DATA, s2["st_value"], 0x13, "group2 (WAL) table")
if g3tab is not None and g3name == "sec%d" % DATA or True:
    pass
dump_table(DATA, g2tab, 0xc, "hmac group2 table")
dump_table(DATA, g3tab, 8, "hmac group3 table")
