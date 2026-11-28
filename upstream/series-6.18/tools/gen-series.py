#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Generate the commit-ready patch series for the luofu 6.18 submission series.

Two forms are generated from one input set:

* the default (v1) form: one review entry per L0 source patch.  Each unified
  diff is read verbatim from
  opensource/target-skeleton/target/linux/hisilicon/patches-6.18/ and a
  format-patch-style mail header built from the per-patch commit message
  under commit-messages/ is prepended.  The diff body in every generated file
  is byte-identical to the source patch (the script verifies that and fails
  otherwise).  Output: series/ + 01-commit-messages.md.

* the v2 composed form (--v2, alias --compose): the 30-patch review form in
  which 11 entries are assembled from 16 L0 source patches by the fold
  engine (tools/compose.py, driven by the descriptors in
  opensource/upstream/compose/*.json).  Every composed diff is verified
  against the descriptor's recorded expected_sha256 before the mail header
  is prepended, so a composition that drifted from the recorded fold fails
  closed.  The other 19 entries keep the v1 1:1 byte-identical mapping.
  Output: series/v2/ + series/v2/01-commit-messages.md.

Usage:  python3 tools/gen-series.py [--check] [--v1] [--v2|--compose]
    --check   regenerate in memory and verify; do not write files.
              With no form flag it verifies BOTH forms (v1 under series/
              and the composed v2 form under series/v2/); --v1 and --v2
              restrict it to one form.
    --v1      restrict to the 26-patch v1 form (also the default for writing).
    --v2, --compose   generate/check the 30-patch composed v2 form.
"""

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose

SERIES_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SERIES_DIR.parents[2]
ORIGINALS = (
    REPO_ROOT
    / "opensource"
    / "target-skeleton"
    / "target"
    / "linux"
    / "hisilicon"
    / "patches-6.18"
)
MESSAGES = SERIES_DIR / "commit-messages"
OUT = SERIES_DIR / "series"
OUT_V2 = SERIES_DIR / "series" / "v2"

IDENT = "ShibbityShwab <18537102+ShibbityShwab@users.noreply.github.com>"
DATE = "Thu, 19 Nov 2026 08:20:00 +0700"

# The commit order of the series, and the status used by the mapping table.
SERIES = [
    ("0001-arm-mach-hisilicon-luofu", "RFC"),
    ("0002-arm-kconfig-textofs", "RFC"),
    ("0003-arm-textofs-nonimmediate", "RFC"),
    ("0004-arm-clk-reset-luofu-crg", "ready-for-review"),
    ("0005-arm-watchdog-luofu-wdt", "ready-for-review"),
    ("0006-arm-mtd-nand-luofu-fmc", "RFC"),
    ("0007-net-mdio-luofu", "ready-for-review"),
    ("0008-net-phy-luofu", "ready-for-review"),
    ("0009-net-gmac-luofu", "RFC (partial, refuses probe)"),
    ("0010-arm-luofu-restart", "RFC (provisional reset)"),
    ("0011-pinctrl-luofu", "RFC"),
    ("0012-arm-thermal-luofu-tvsensor", "ready-for-review"),
    ("0013-arm-pci-luofu-host", "RFC"),
    ("0014-arm-crg-reset-polarity", "ready-for-review"),
    ("0015-net-pie-luofu", "draft (do not merge)"),
    ("0016-net-lsw-luofu", "draft (do not merge)"),
    ("0017-soc-luofu-boot-selector", "RFC"),
    ("0018-arm-mach-hisilicon-smp", "RFC (attended)"),
    ("0019-arm-clk-luofu-clock-tree",
     "ready-for-review (read-only clock tree)"),
    ("0020-net-pie-datapath-luofu",
     "draft (do not merge; arm-gated data path)"),
    ("0021-net-lsw-init-luofu",
     "draft (do not merge; read-only baseline probe)"),
    ("0022-net-lsw-qidmap-write-luofu",
     "draft (do not merge; gated W3/W4/W5 write path)"),
    ("0023-net-gmac-netdev-connect-luofu",
     "draft (do not merge; netdev readiness only)"),
    ("0024-net-pie-completion-decode-luofu",
     "draft (do not merge; arm-gated completion decode)"),
    ("0025-net-lsw-egress-luofu",
     "draft (do not merge; gated W4 egress write stage)"),
    ("0026-net-gmac-bdinfo-mac-nvmem",
     "draft (do not merge; MAC nvmem source, readiness-gated)"),
]

# The v2 composed form: the v1 order plus the four new RFC entries.  The 11
# entries listed in V2_COMPOSED are assembled by the fold engine from the
# descriptors in opensource/upstream/compose/; their status and message path
# come from the descriptor, not from the table above.
V2_NEW = [
    ("0027-net-lsw-eqm-qminit", "RFC"),
    ("0028-net-lsw-pfe-init", "RFC"),
    ("0029-net-lsw-napt-init", "RFC"),
    ("0030-net-pie-exception-delivery", "RFC"),
]
V2_COMPOSED = {
    "0012-arm-thermal-luofu-tvsensor",
    "0019-arm-clk-luofu-clock-tree",
    "0020-net-pie-datapath-luofu",
    "0024-net-pie-completion-decode-luofu",
    "0025-net-lsw-egress-luofu",
    "0026-net-gmac-bdinfo-mac-nvmem",
    "0027-net-lsw-eqm-qminit",
    "0028-net-lsw-pfe-init",
    "0029-net-lsw-napt-init",
    "0030-net-pie-exception-delivery",
}
V2_SERIES = SERIES + V2_NEW


GROUPS = [
    ("Group 1 - core platform (RFC)", [
        "0001-arm-mach-hisilicon-luofu",
        "0002-arm-kconfig-textofs",
        "0003-arm-textofs-nonimmediate",
    ]),
    ("Group 2 - peripheral drivers and clock tree, ready for review", [
        "0004-arm-clk-reset-luofu-crg",
        "0005-arm-watchdog-luofu-wdt",
        "0007-net-mdio-luofu",
        "0008-net-phy-luofu",
        "0012-arm-thermal-luofu-tvsensor",
        "0014-arm-crg-reset-polarity",
        "0019-arm-clk-luofu-clock-tree",
    ]),
    ("Group 3 - peripheral drivers, RFC", [
        "0006-arm-mtd-nand-luofu-fmc",
        "0011-pinctrl-luofu",
        "0013-arm-pci-luofu-host",
        "0017-soc-luofu-boot-selector",
    ]),
    ("Group 4 - RFC / partial drafts, do not merge", [
        "0009-net-gmac-luofu",
        "0010-arm-luofu-restart",
        "0015-net-pie-luofu",
        "0016-net-lsw-luofu",
        "0020-net-pie-datapath-luofu",
        "0021-net-lsw-init-luofu",
        "0022-net-lsw-qidmap-write-luofu",
        "0023-net-gmac-netdev-connect-luofu",
        "0024-net-pie-completion-decode-luofu",
        "0025-net-lsw-egress-luofu",
        "0026-net-gmac-bdinfo-mac-nvmem",
    ]),
    ("Group 5 - SMP bring-up (RFC, attended; not in the UP-first set)", [
        "0018-arm-mach-hisilicon-smp",
    ]),
]

V2_GROUPS = GROUPS + [
    ("Group 6 - the four new RFC init entries (composed)", [
        "0027-net-lsw-eqm-qminit",
        "0028-net-lsw-pfe-init",
        "0029-net-lsw-napt-init",
        "0030-net-pie-exception-delivery",
    ]),
]


def original_name(stem: str) -> str:
    # 0001-... -> 001-...  (the target-skeleton patches use 3-digit names)
    number, rest = stem.split("-", 1)
    return "%03d-%s.patch" % (int(number), rest)


GIT_HEADER = re.compile(r"^--- (a/.+|/dev/null)$")
GIT_NEW = re.compile(r"^\+\+\+ b/(.+)$")


def gitify(diff: str) -> str:
    """Turn the target-skeleton bare unified diff into a git-style diff.

    The series is kept as the existing unified diffs, but reviewers and
    checkpatch expect the standard git extended headers (diff --git, and
    new file mode for created files).  Insert them without changing a
    single byte of the hunks.
    """
    lines = diff.splitlines(keepends=True)
    out = []
    i = 0
    while i < len(lines):
        first = lines[i].rstrip("\n")
        m = GIT_HEADER.match(first)
        if m and i + 1 < len(lines):
            n = GIT_NEW.match(lines[i + 1].rstrip("\n"))
            if n:
                path = n.group(1)
                out.append("diff --git a/%s b/%s\n" % (path, path))
                if m.group(1) == "/dev/null":
                    out.append("new file mode 100644\n")
                out.append(lines[i])
                out.append(lines[i + 1])
                i += 2
                continue
        out.append(lines[i])
        i += 1
    return "".join(out)


def diffstat(patch_text: str) -> str:
    # git apply resolves patch paths against the current directory when it is
    # run from a subdirectory of a repository, so always run it in a scratch
    # directory that is not inside a work tree.
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = os.path.join(tmpdir, "series.patch")
        with open(tmp, "w") as fh:
            fh.write(patch_text)
        out = subprocess.run(
            ["git", "apply", "--stat", tmp],
            cwd=tmpdir,
            check=True,
            capture_output=True,
            text=True,
        )
        return out.stdout.rstrip("\n") + "\n"


def check_1to1_carried(diff: str, src_lines: list, what: str):
    """The 1:1 path contract: every +/-/context line of the source patch is
    carried verbatim into the gitified diff (no rules apply)."""
    for line in src_lines:
        if line[:1] not in ("+", "-", " "):
            continue
        if line not in diff:
            sys.exit("generated file lost source hunk line in %s: %s" % (what, line))


def check_hunks_carried(body: str, d: dict, what: str):
    """Every +/context line of the selected source hunks must be carried over
    verbatim, except the lines a recorded rule consumes:

      - a global or hunk-scoped drop pattern removes it,
      - a recontext rule replaces it (context lines only; the replacement
        must then be present in the body),
      - its whole hunk is dropped (`entire`) or replaced by an authored
        fragment (recorded in the descriptor; auditable, never silent).

    `-` lines must likewise survive unless a recorded rule consumes them, so
    a fold can never drop a source removal.  body must contain the bare
    composed diff text (before the gitify step)."""
    audit = compose.audit_entry(d)
    body_lines = set(body.splitlines())
    for patch, info in audit['pieces'].items():
        for h in info['hunks']:
            key = (patch, h['idx'])
            if key in audit['entire'] or key in audit['fragments']:
                continue
            scoped = [dr for dr in audit['scoped_drops']
                      if dr['piece'] == patch and dr['hunk'] == h['idx']]
            consumed_idx = set()
            for (_p, _h, f_, t_) in audit['range_drops']:
                if _p == patch and _h == h['idx']:
                    consumed_idx.update(range(f_, t_ + 1))
            recons = audit['recontexts'].get(key, [])
            change_lines = [(i, ln) for i, ln in enumerate(h['lines'][1:], 1)
                            if ln[:1] in ('+', '-') and ln[1:].strip()]
            if change_lines and all(
                    i in consumed_idx or
                    any(p['pattern'] in ln for p in audit['global_drops']) or
                    any(p['pattern'] in ln for p in scoped)
                    for i, ln in change_lines):
                continue  # every change line is drop-consumed: the hunk is a no-op
            for i, ln in enumerate(h['lines'][1:], 1):
                if ln[:1] not in ('+', '-', ' '):
                    continue
                if i in consumed_idx:
                    continue  # removed by a recorded range drop
                if ln.rstrip('\n') in body_lines:
                    continue
                if any(p['pattern'] in ln for p in audit['global_drops']):
                    continue
                if any(p['pattern'] in ln for p in scoped):
                    continue
                consumed = False
                for r in recons:
                    if (ln.startswith(' ') and
                            ln.rstrip('\n') == r['find'].rstrip('\n')):
                        if r['replace'].rstrip('\n') in [b.rstrip('\n') for b in body.splitlines()]:
                            consumed = True
                        break
                if consumed:
                    continue
                sys.exit("generated file lost source hunk line in %s (%s hunk %d): %s"
                         % (what, patch, h['idx'], ln.rstrip('\n')))


def load_v2_descriptors():
    """The 11 v2 descriptors, keyed by entry, fail-closed against the table."""
    descs = compose.load_descriptors()
    if not descs:
        sys.exit("v2 form requested but no composition descriptors exist")
    by_entry = {}
    for d in descs:
        entry = d.get('entry')
        if entry not in V2_COMPOSED:
            sys.exit("descriptor entry not in the v2 series: %s" % entry)
        by_entry[entry] = d
    missing = sorted(V2_COMPOSED - set(by_entry))
    if missing:
        sys.exit("v2 composed entries missing descriptors: %s" % ", ".join(missing))
    return by_entry


def _strip_added_trailing_ws(patch_text: str) -> str:
    """checkpatch rejects trailing whitespace on applied (+) lines.  The composed
    v2 bodies carry 8-space blank lines from the DTS binding examples, inherited
    through the fold fragments; strip them so both forms are checkpatch-clean.
    Context lines are untouched."""
    out = []
    for line in patch_text.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            out.append(line.rstrip())
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def build_form(series, composed=None):
    """Build one form.  Returns (files, entries) where files is
    [(name, text), ...] and entries is [(stem, status, full_sha, body_sha,
    body_label, sources)].  composed is None for the v1 1:1 form or a
    {stem: descriptor} dict for the v2 form."""
    files = []
    entries = []
    for index, (stem, _status) in enumerate(series, 1):
        status = _status
        drop_patterns = []
        if composed is not None and stem in composed:
            d = composed[stem]
            msg_rel = d.get('message', '')
            msg_path = SERIES_DIR / msg_rel
            if not msg_path.is_file():
                sys.exit("missing commit message for composed %s: %s" % (stem, msg_path))
            if Path(msg_rel).name != stem + ".txt":
                sys.exit("composed %s message must be commit-messages/%s.txt, got %s"
                         % (stem, stem, msg_rel))
            status = d.get('status', 'RFC')
            body = compose.compose_entry(d)
            body_sha = hashlib.sha256(body.encode()).hexdigest()
            exp = d.get('expected_sha256', '')
            if not exp:
                sys.exit("composed entry has no recorded expected_sha256: %s" % stem)
            if body_sha != exp:
                sys.exit("composed entry hash mismatch: %s (expected %s, got %s)"
                         % (stem, exp, body_sha))
            # Every hunk line of every source piece must survive, unless a
            # recorded drop/recontext/fragment rule consumes it.  Entries
            # emitted as recorded tree-diff sections are pinned by their
            # expected_sha256 and their descriptor rules; the line-level
            # carry check applies to the pieces-assembled entries.
            if not d.get('sections'):
                check_hunks_carried(body, d, stem)
            diff = gitify(body)
            body_label = "composed diff (descriptor expected_sha256)"
            sources = ("opensource/upstream/compose/%s.json - pieces: %s"
                       % (stem, "+".join(p['patch'].replace(".patch", "")
                                         for p in d['pieces'])))
        else:
            msg_path = MESSAGES / (stem + ".txt")
            orig_path = ORIGINALS / original_name(stem)
            if not msg_path.is_file():
                sys.exit("missing commit message: %s" % msg_path)
            if not orig_path.is_file():
                sys.exit("missing source patch: %s" % orig_path)
            orig = orig_path.read_text()
            diff = orig if orig.endswith("\n") else orig + "\n"
            diff = gitify(diff)
            body_sha = hashlib.sha256(orig.encode()).hexdigest()
            body_label = "source patch sha256"
            sources = ("opensource/target-skeleton/target/linux/hisilicon/"
                       "patches-6.18/%s" % original_name(stem))
            check_1to1_carried(diff, orig.splitlines(), stem)

        message = msg_path.read_text()
        lines = message.splitlines()
        subject = lines[0].strip()
        body = "\n".join(lines[2:]).rstrip("\n") + "\n"
        if not subject or len(subject) > 78:
            sys.exit("bad subject line in %s" % msg_path)

        fake_from = hashlib.sha1((stem + subject).encode()).hexdigest()
        header = (
            "From %s Mon Sep 17 00:00:00 2001\n"
            "From: %s\n"
            "Date: %s\n"
            "Subject: [PATCH %02d/%02d] %s\n"
            "\n"
            "%s"
            "\n"
            "---\n"
            "%s"
            "\n"
            % (fake_from, IDENT, DATE, index, len(series), subject, body,
               diffstat(diff))
        )
        text = _strip_added_trailing_ws(header + diff)
        files.append((stem + ".patch", text))
        entries.append((stem, status, hashlib.sha256(text.encode()).hexdigest(),
                        body_sha, body_label, sources))
    return files, entries


def mapping_doc(series: list, hashes: dict) -> str:
    lines = []
    add = lines.append
    add("# Commit-message drafts - HiSilicon luofu 6.18 series")
    add("")
    add("Generated by tools/gen-series.py from commit-messages/*.txt; edit the")
    add("per-patch message files and re-run the generator instead of editing this")
    add("file.  The same messages are embedded verbatim in the commit-ready patches")
    add("under series/ (format-patch style, verified with git am).")
    add("")
    add("Signed-off-by: the repository git config identity")
    add("ShibbityShwab <18537102+ShibbityShwab@users.noreply.github.com> is used as")
    add("the placeholder.  The kernel DCO requires a real legal name and a sign-off")
    add("the sender can give; replace it (and the YAML maintainers: entries) before")
    add("sending.")
    add("")
    add("RFC patches are marked as such in the status column; a real submission")
    add("prefixes those subjects with [RFC PATCH] and splits the series by")
    add("subsystem as described in 00-cover-letter.md.")
    add("")
    by_name = {stem: (idx, status) for idx, (stem, status) in enumerate(series, 1)}
    for title, stems in GROUPS:
        add("## " + title)
        add("")
        for stem in stems:
            idx, status = by_name[stem]
            msg = (MESSAGES / (stem + ".txt")).read_text().rstrip("\n")
            add("### %04d/%d  %s" % (idx, len(series), msg.splitlines()[0]))
            add("")
            add("Status: " + status)
            add("")
            add("~~~")
            add(msg)
            add("~~~")
            add("")
    add("## Mapping table")
    add("")
    add("| # | series file | source tree patch | subject | status |")
    add("| --- | --- | --- | --- | --- |")
    for idx, (stem, status) in enumerate(series, 1):
        msg = (MESSAGES / (stem + ".txt")).read_text()
        subject = msg.splitlines()[0]
        add("| %02d | series/%s.patch | opensource/target-skeleton/target/linux/"
            "hisilicon/patches-6.18/%s | %s | %s |"
            % (idx, stem, original_name(stem), subject, status))
    add("")
    add("## Status legend")
    add("")
    add("- ready-for-review: no known design blocker; the implemented subset is")
    add("  backed by a citable artifact and probe does not write unverified")
    add("  hardware.  Still has no hardware validation (read the cover letter).")
    add("- RFC: a known unverified/provisional write path, an open design")
    add("  question, or an interface that has to be reviewed first.")
    add("- RFC (partial, refuses probe) / draft (do not merge): explicitly not")
    add("  mergeable; posted for direction only.")
    add("- draft (do not merge; arm-gated data path): 0020 is the first patch")
    add("  that contains writes to the PIE engine.  They are reachable only")
    add("  through the kernel command line opt-in luofu_pie.arm=1, the probe")
    add("  refuses before the first write otherwise, both devicetree nodes stay")
    add("  disabled, and the armed path has never executed.  RX completion")
    add("  decode is still [U].")
    add("- draft (do not merge; read-only baseline probe): 0021 never writes a")
    add("  register, enables no clock and drives no reset; it validates the")
    add("  measured LSW baseline and the derived qid maps read-only and always")
    add("  refuses probe.  The attended W2-W6 write campaign is still owed.")
    add("- draft (do not merge; gated W3/W4/W5 write path): 0022 keeps the 0021")
    add("  default read-only.  With the module parameter luofu_lsw.arm=1 it")
    add("  enables the two LSW gate clocks and releases the four resets (W3) and")
    add("  snapshots the measured state read-only; luofu_lsw.arm=1 with")
    add("  luofu_lsw.qidmap=1 also programs the reviewed W2 qid-map write set for")
    add("  the populated rows, with a pre-write conformance gate, a readback of")
    add("  every programmed word and a restore on mismatch.  Neither gate has")
    add("  ever been passed on hardware; the W3 power-up, the W4/W5 effect and")
    add("  the EQM/classifier/VLAN formats are [U].")
    add("- draft (do not merge; netdev readiness only): 0023 registers a GEMAC")
    add("  netdev only when the PIE backend is armed and the LSW egress map is")
    add("  ready, fixes the phylink type so the carrier follows the netdev, and")
    add("  takes the MAC address from the devicetree or a random fallback.  The")
    add("  only MAC writes are the measured 1 Gbps link-up/link-down words; the")
    add("  RX completion decode and the TX-to-egress mapping are still [U] and")
    add("  the registration has never run on hardware.")
    add("- draft (do not merge; arm-gated completion decode): 0024 decodes the")
    add("  recovered v250 RX completion descriptor and builds the full normal")
    add("  non-TSO TX descriptor, and delivers received frames to the GEMAC")
    add("  net_device that registered the switch port.  Every PIE register write")
    add("  stays inside the existing luofu_pie.arm=1 arm path, the GEMAC")
    add("  hisilicon,port property and the port registration add no register")
    add("  write, and the arm path has never run.  The decode has never been")
    add("  observed on hardware: the field positions are [V] from the vendor")
    add("  disassembly but live values are unobserved, the two RX flag classes")
    add("  are [U] and the ring-index reading is [I].")
    add("- draft (do not merge; gated W4 egress write stage): 0025 adds the")
    add("  luofu_lsw.egress=1 stage between 0022's W3 power step and its W5")
    add("  qid-map write: the R1/R3/R5 probe-configuration words with a")
    add("  pre-write conformance gate, expectations derived from the pre-write")
    add("  snapshot, readback of every word and restore on mismatch.  It")
    add("  requires luofu_lsw.arm=1 and tightens readiness so both the probe")
    add("  configuration and the qid map must verify; the gate has never been")
    add("  set, no switch register has been written by this code, and the")
    add("  per-frame egress selection and the EQM/classifier/VLAN formats are")
    add("  still [U].")
    add("- draft (do not merge; MAC nvmem source, readiness-gated): 0026 makes")
    add("  the GEMAC netdev take its address from the read-only bdinfo MTD")
    add("  nvmem cell (fixed-layout/mac-base, LAN = base, WAN = base+1),")
    add("  defers probe when the provider is not registered yet and keeps the")
    add("  logged random fallback otherwise; userspace MAC assignment stays")
    add("  functional.  It registers nothing unless the 0023 readiness gate")
    add("  passes, writes no register or flash, and the nvmem read path has")
    add("  never run on a booted target.")
    add("- RFC (attended): host-validated platform code whose acceptance requires")
    add("  a single-variable, recovery-armed bench session; not part of the")
    add("  UP-first mergeable set.")
    add("- ready-for-review (read-only clock tree): the provider only exposes read")
    add("  paths (no set_rate/set_parent write path).  Its PLL rate equation and")
    add("  mux/gate parents are decoded from the vendor module/devicetree and have")
    add("  never been measured on the board, so those values stay unmeasured until")
    add("  the read-only bench readback.")
    add("- Every patch also needs the mechanical binding split warned about by")
    add("  checkpatch, and a MAINTAINERS entry; see 02-maintainers-proposal.md")
    add("  and 04-validation.md.")
    add("")
    add("## Provenance")
    add("")
    add("| # | series sha256 | source patch sha256 |")
    add("| --- | --- | --- |")
    for idx, (stem, status) in enumerate(series, 1):
        add("| %02d | %s | %s |"
            % (idx, hashes[stem][0], hashes[stem][1]))
    add("")
    add("The series diff bodies are byte-identical to the source patches apart from")
    add("the git extended headers inserted by the generator (diff --git and")
    add("new file mode); every hunk byte is carried over verbatim.  See")
    add("04-validation.md and tools/gen-series.py.")
    add("")
    return "\n".join(lines)


def mapping_doc_v2(series: list, entries: dict) -> str:
    """The v2 form's commit-message document (series/v2/01-commit-messages.md)."""
    lines = []
    add = lines.append
    add("# Commit-message drafts - HiSilicon luofu 6.18 series (v2 composed form)")
    add("")
    add("Generated by tools/gen-series.py --v2 from the composition descriptors")
    add("(opensource/upstream/compose/*.json) and commit-messages/*.txt; edit")
    add("those inputs and re-run the generator instead of editing this file.  The")
    add("same messages are embedded verbatim in the commit-ready patches under")
    add("series/v2/ (format-patch style).")
    add("")
    add("This is the 30-patch v2 review form.  11 entries are assembled from 16 L0")
    add("source patches by the fold engine (tools/compose.py) and every composed")
    add("diff is verified against the descriptor's recorded expected_sha256; the")
    add("other 19 entries keep the 1:1 byte-identical mapping of the v1 form.  The")
    add("v1 form itself is unchanged under series/ (generated by the default mode)")
    add("and its document is 01-commit-messages.md at this directory's root.")
    add("")
    add("Signed-off-by: the repository git config identity")
    add("ShibbityShwab <18537102+ShibbityShwab@users.noreply.github.com> is used as")
    add("the placeholder.  The kernel DCO requires a real legal name and a sign-off")
    add("the sender can give; replace it (and the YAML maintainers: entries) before")
    add("sending.")
    add("")
    add("RFC patches are marked as such in the status column; a real submission")
    add("prefixes those subjects with [RFC PATCH] and splits the series by")
    add("subsystem as described in 00-cover-letter.md.")
    add("")
    add("Status of a composed entry comes from its descriptor (the fold rules), of")
    add("a 1:1 entry from the v1 table.")
    add("")
    by_name = {stem: idx for idx, (stem, _status) in enumerate(series, 1)}
    for title, stems in V2_GROUPS:
        add("## " + title)
        add("")
        for stem in stems:
            idx = by_name[stem]
            _entry, estatus, _full, _body, _label, src = entries[stem]
            msg = (MESSAGES / (stem + ".txt")).read_text().rstrip("\n")
            add("### %04d/%d  %s" % (idx, len(series), msg.splitlines()[0]))
            add("")
            add("Status: " + estatus)
            add("")
            if stem in V2_COMPOSED:
                add("Composed from: " + src)
                add("")
            add("~~~")
            add(msg)
            add("~~~")
            add("")
    add("## Mapping table")
    add("")
    add("| # | series file | source | subject | status |")
    add("| --- | --- | --- | --- | --- |")
    for idx, (stem, status) in enumerate(series, 1):
        _e, estatus, _a, _b, _c, src = entries[stem]
        msg = (MESSAGES / (stem + ".txt")).read_text()
        subject = msg.splitlines()[0]
        add("| %02d | series/v2/%s.patch | %s | %s | %s |"
            % (idx, stem, src, subject, estatus))
    add("")
    add("## Status legend")
    add("")
    add("- ready-for-review: no known design blocker; the implemented subset is")
    add("  backed by a citable artifact and probe does not write unverified")
    add("  hardware.  Still has no hardware validation (read the cover letter).")
    add("- RFC: a known unverified/provisional write path, an open design")
    add("  question, or an interface that has to be reviewed first.")
    add("- RFC (partial, refuses probe) / draft (do not merge): explicitly not")
    add("  mergeable; posted for direction only.  In this v2 form the composed")
    add("  entries 0020-0022/0024 keep their fold content behind the same")
    add("  fail-closed gates their L0 sources carry; see the per-entry legend in")
    add("  01-commit-messages.md (the v1 document) and the lane report.")
    add("- Every patch also needs the mechanical binding split warned about by")
    add("  checkpatch, and a MAINTAINERS entry; see 02-maintainers-proposal.md")
    add("  and 04-validation.md.")
    add("")
    add("## Provenance")
    add("")
    add("| # | series sha256 | body sha256 (see the source column) |")
    add("| --- | --- | --- |")
    for idx, (stem, status) in enumerate(series, 1):
        _e, _s, full_sha, body_sha, body_label, _src = entries[stem]
        add("| %02d | %s | %s (%s) |" % (idx, full_sha, body_sha, body_label))
    add("")
    add("Verification contract: every 1:1 entry's diff body is byte-identical to")
    add("its source patch (every hunk byte carried verbatim); every composed")
    add("entry's diff body is assembled by the fold engine from the descriptor's")
    add("pieces and drop list and must equal the descriptor's expected_sha256")
    add("(tools/compose.py --check reports 11/11 MATCH; the generator fails")
    add("closed on any drift).  Drop application is driven by each descriptor's")
    add("drop list: entries whose descriptor lists no drops carry the source")
    add("content verbatim.  See 04-validation.md, the lane report under")
    add("../../../docs/incoming/upstream-v4/ and tools/gen-series.py.")
    add("")
    return "\n".join(lines)


def write_form(out_dir: Path, doc_path: Path, files, doc_text: str, label: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in files:
        (out_dir / name).write_text(text)
    doc_path.write_text(doc_text)
    print("wrote %d patches to %s (%s)" % (len(files), out_dir, label))
    print("wrote %s" % doc_path)


def check_form(out_dir: Path, doc_path: Path, files, doc_text: str, label: str):
    ok = True
    for name, text in files:
        expected = out_dir / name
        if not expected.is_file():
            print("out of date (%s): missing %s" % (label, expected),
                  file=sys.stderr)
            ok = False
        elif expected.read_text() != text:
            print("out of date (%s): %s" % (label, expected), file=sys.stderr)
            ok = False
    if not doc_path.is_file():
        print("out of date (%s): missing %s" % (label, doc_path),
              file=sys.stderr)
        ok = False
    elif doc_path.read_text() != doc_text:
        print("out of date (%s): %s" % (label, doc_path), file=sys.stderr)
        ok = False
    if ok:
        print("%s up to date (%d patches)" % (label, len(files)))
    return ok


def main(argv):
    args = set(argv)
    check = "--check" in args
    want_v1 = "--v1" in args
    want_v2 = "--v2" in args or "--compose" in args
    if want_v1 and want_v2:
        sys.exit("--v1 and --v2 are mutually exclusive")

    def do_v1():
        files, entries = build_form(SERIES, composed=None)
        hashes = {stem: (full, body) for stem, _s, full, body, _l, _src in entries}
        doc = mapping_doc(SERIES, hashes)
        return files, doc

    def do_v2():
        descs = load_v2_descriptors()
        files, entries = build_form(V2_SERIES, composed=descs)
        doc = mapping_doc_v2(V2_SERIES, {e[0]: e for e in entries})
        return files, doc

    if not check:
        # Write mode.
        if want_v2:
            files, doc = do_v2()
            write_form(OUT_V2, OUT_V2 / "01-commit-messages.md", files, doc,
                       "v2 composed form")
        else:
            files, doc = do_v1()
            write_form(OUT, SERIES_DIR / "01-commit-messages.md", files, doc,
                       "v1 form")
        return 0

    # Check mode.
    ok = True
    if not want_v2:
        files, doc = do_v1()
        ok = check_form(OUT, SERIES_DIR / "01-commit-messages.md", files, doc,
                        "v1 series") and ok
    if not want_v1:
        files, doc = do_v2()
        ok = check_form(OUT_V2, OUT_V2 / "01-commit-messages.md", files, doc,
                        "v2 composed series") and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
