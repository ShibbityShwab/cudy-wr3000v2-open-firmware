# pie-dp-rev — PIE data path: RX/TX descriptors, offload flags, WoC/GRO, ACP, port/queue model

**Lane:** `pie-dp-rev` (successor of the `soc-port` lane residue), 2026-11-28. **HOST-ONLY**:
no router contact, no register write, no bench claim; static disassembly of local vendor-module
fixtures only (GPL-declared modules, read-only; no vendor bytes in this repository).

**Deliverable:** [PIE-DATAPATH-REFERENCE.md](PIE-DATAPATH-REFERENCE.md) — the reference doc the
`soc-port` residue asked for (`incoming/soc-port/REPORT.md` section 6.2): RX checksum/VLAN flag
semantics, the TSO descriptor path, WoC/GRO channels, ACP coherency for `hwver 0x250`, and the
per-port queue model, plus the full v250 register map and the driver implications.

**One line:** PIE is a 32-byte-descriptor DMA engine (2 wired RX/TX channels live on this board,
4 WoC RX channels also configured, 4 IRQ vectors hard-wired to channel pairs, channel→vector
routing in `0x3404`); RX has no Linux checksum verdict and only a VLAN/tag class that feeds the
vendor's private skb block; TX uses a 32-byte request → normal/TSO descriptor with
`SG|IP_CSUM|IPV6_CSUM|TSO|TSO6` (`0x00110013`), per-CPU TX channels and poll-only completion;
the egress queue is decided by the LSW (the PIE per-port "queue handle" is always 0 on this
build); the ACP entry for the PIE node is programmed by `hi_acp` at boot from the DT
`acp-gate`/`acp-pre-cfg-attr` values, not by `hi_kpie` on 0x250.

**Evidence base:** `hi_kpie.ko` sha256 `333cb968…` (both rootfs images), `hi_acp.ko`,
`hi_lsw_dp.ko`, `hi_kmac.ko` (hashes in the doc section 0); Ghidra decompiler dump + `objdump`
disassembly kept outside the repository in the lane scratch tree (`~/piedp/`, untracked).
The doc carries [V]/[I]/[U] markers per claim and a corrections table against
[PIE-DATAPATH.md](../../PIE-DATAPATH.md).

**Not claimed:** any hardware acceptance of the descriptor images (host-compiled only), the
meaning of the second 2-bit RX flag class, the ACP attribute encoding, and any traffic result.
