#!/usr/bin/env python3
"""ko_rel.py -- ELF32 ARM relocatable-module analysis for hi5622v100_wifi.ko.

Subcommands:
  syms                     list symbol table entries usable for function ranges
  xrefs  SYM [SYM...]      call/reference sites of SYM: enclosing function + site offset
  trefs  SYM [SYM...]      only REL/MOVW/MOVT sites (data references), with addend+section
  calls  FUNC              callees of FUNC/name (symbols referenced inside its range)
  lits   FUNC              literal-pool + movw/movt resolution inside FUNC (name -> value)
  strtab                   string table dump

Design: the module is ET_REL. Every section has sh_addr 0, so a "symbol address" is a
section-relative offset; sites in .text are (shndx, value). Function identity = symbol name.
Relocation addends are *section relative* (e.g. R_ARM_ABS32 .bss + 0x1db50).
"""
import sys
from elftools.elf.elffile import ELFFile
from elftools.elf.sections import SymbolTableSection
from elftools.elf.relocation import RelocationSection

REPO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2"
KO = REPO + "/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"

TEXT_SECS = {".text", ".text.unlikely", ".init.text", ".exit.text"}


class KO:
    def __init__(self, path=KO):
        self.f = open(path, "rb")
        self.elf = ELFFile(self.f)
        self.syms = []          # list of dicts
        self.by_name = {}
        self.secs = {i: s for i, s in enumerate(self.elf.iter_sections())}
        self.secnames = {i: s.name for i, s in self.secs.items()}
        self.shndx = {s.name: i for i, s in self.secs.items()}
        self.textsym = None
        for i, s in self.secs.items():
            if isinstance(s, SymbolTableSection) and s.name == ".symtab":
                self.textsym = s
                for n, sym in enumerate(s.iter_symbols()):
                    d = dict(idx=n, name=sym.name, value=sym["st_value"],
                             shndx=sym["st_shndx"], typ=sym["st_info"]["type"],
                             bind=sym["st_info"]["bind"], size=sym["st_size"],
                             sec=self.secnames.get(sym["st_shndx"], str(sym["st_shndx"])))
                    self.syms.append(d)
                    # keep first non-empty name; duplicates (local statics) get a suffix
        self.relocs = []        # dicts: shndx(section of site), off, type, symidx, addend, sec
        for sec in self.elf.iter_sections():
            if not isinstance(sec, RelocationSection):
                continue
            target = self.secnames.get(sec["sh_info"], "?")
            for rel in sec.iter_relocations():
                si = rel["r_info_sym"]
                typ = rel["r_info_type"]
                sym = self.syms[si] if si < len(self.syms) else None
                self.relocs.append(dict(site_sec=target, off=rel["r_offset"], type=typ,
                                        sym=sym, addend=(rel["r_addend"] if "r_addend" in rel.entry else None)))
        # function ranges per text section (symbols typed STT_FUNC with size>0)
        self.funcs = {}
        for d in self.syms:
            if d["typ"] == "STT_FUNC" and d["size"] > 0 and d["sec"] in TEXT_SECS:
                self.funcs[(d["sec"], d["value"])] = d
        self.func_list = sorted(self.funcs.values(), key=lambda d: (d["sec"], d["value"]))
        self.secdata = {}
        for name in TEXT_SECS:
            i = self.shndx.get(name)
            if i is not None:
                self.secdata[name] = (i, self.secs[i].data())
        self.pools = self._pools()

    def _pools(self):
        return {}

    def find_sym(self, name_all):
        for d in self.syms:
            if d["name"] == name_all and d["typ"] == "STT_FUNC":
                return d
        for d in self.syms:
            if d["name"] == name_all:
                return d
        return None

    def enclosing(self, secname, off):
        best = None
        for (s, v), d in self.funcs.items():
            if s != secname:
                continue
            if v <= off < v + d["size"]:
                best = d
        return best

    def func_range(self, d):
        return (d["sec"], d["value"], d["value"] + d["size"])

    def sites(self, target_name):
        """Return relocs mentioning data symbol target_name (functions OR objects)."""
        out = []
        for r in self.relocs:
            sym = r["sym"]
            if sym is None:
                continue
            if sym["name"] == target_name or (
                    target_name.startswith("SEC:") and sym["sec"] == target_name[4:]):
                out.append(r)
        return out


def sec_of_sym(k, sym):
    return sym["sec"]


def reloc_addend_sym(k, r):
    """Resolve the (section, offset) a reloc refers to when the symbol is a section sym."""
    s = r["sym"]
    if s is None:
        return None
    if s["typ"] == "STT_SECTION":
        return (s["sec"], r["addend"])
    return (s["sec"], s["value"] + (r["addend"] or 0))


def main():
    k = KO()
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "syms":
        pat = sys.argv[2] if len(sys.argv) > 2 else ""
        for d in sorted(k.syms, key=lambda d: (d["sec"], d["value"])):
            if not d["name"] or d["name"].startswith("$"):
                continue
            if pat and pat not in d["name"]:
                continue
            print(f"{d['sec']:18s} {d['value']:08x} {d['size']:6d} {d['typ']:10s} {d['bind']:12s} {d['name']}")
    elif cmd == "xrefs":
        for t in sys.argv[2:]:
            print(f"### xrefs {t}")
            for r in k.sites(t):
                if r["site_sec"] not in TEXT_SECS:
                    continue
                f = k.enclosing(r["site_sec"], r["off"])
                fn = f["name"] if f else "?"
                print(f"  {r['site_sec']:14s} {r['off']:08x} typ={r['type']:<3} in {fn}")
    elif cmd == "trefs":
        for t in sys.argv[2:]:
            print(f"### trefs {t}")
            for r in k.sites(t):
                if r["site_sec"] not in TEXT_SECS:
                    continue
                f = k.enclosing(r["site_sec"], r["off"])
                fn = f["name"] if f else "?"
                ref = reloc_addend_sym(k, r)
                print(f"  {r['site_sec']:14s} {r['off']:08x} typ={r['type']:<3} add={r['addend']} ref={ref} in {fn}")
    elif cmd == "calls":
        for t in sys.argv[2:]:
            d = k.find_sym(t)
            if not d:
                print(f"?? {t}"); continue
            print(f"### callees {t} ({d['sec']}:{d['value']:x}+{d['size']})")
            for r in k.relocs:
                if r["site_sec"] != d["sec"]:
                    continue
                if not (d["value"] <= r["off"] < d["value"] + d["size"]):
                    continue
                s = r["sym"]
                if s is None or not s["name"]:
                    continue
                print(f"  {r['off']:08x} typ={r['type']:<3} {s['name']}")
    elif cmd == "callers":
        for t in sys.argv[2:]:
            print(f"### callers {t}")
            for r in k.relocs:
                if r["site_sec"] not in TEXT_SECS:
                    continue
                s = r["sym"]
                if s is None or s["name"] != t:
                    continue
                f = k.enclosing(r["site_sec"], r["off"])
                print(f"  {r['site_sec']:14s} {r['off']:08x} typ={r['type']:<3} in {f['name'] if f else '?'}")
    elif cmd == "strtab":
        for sec in k.elf.iter_sections():
            if sec.name in (".strtab", ".dynstr"):
                data = sec.data().split(b"\x00")
                for s in data:
                    if s:
                        print(s.decode("utf-8", "replace"))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
