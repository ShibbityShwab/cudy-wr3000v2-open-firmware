#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""compose.py - the v2 review-form fold engine (the Option B mechanism).

Builds one review entry from several L0 source patches (the piece selection),
applies the textual drops (the bench gates and the diagnostic-only lines the
fold rules exclude), the re-contextualization rules (context-line-only edits
that adapt the folded hunks to the v2 entry order) and the authored hunk
fragments (whole-hunk replacements where the de-gated code itself must differ
from the L0 source text), and verifies the composed diff against the
descriptor's recorded sha256.  The L0 bench stack is never modified.

Descriptor format: upstream/compose/<entry>.json (see the README there).

Per-descriptor rule kinds (all optional):

  pieces:    [{patch, hunks: "all" | [1-based hunk indices]}]
             the L0 source hunks the fold carries.  Hunk indices are numbered
             per piece in the order the hunks appear in the source patch
             (across its files), matching the fold-probe numbering.

  drop:      [{pattern, reason}]                     global textual drop
             [{pattern, piece, hunk, reason}]        drop lines of one hunk
             [{piece, hunk, entire: true, reason}]   drop the whole hunk
             Every drop must remove at least one line from the composed diff
             (a pattern that matches nothing is a hard error, so a stale drop
             cannot silently bit-rot).

  recontext: [{piece, hunk, find, replace, reason}]
             Context-only re-contextualization: within that hunk every line
             equal to "find" is replaced by "replace".  Both must be context
             lines (start with a space); +/- lines can never be rewritten
             here - the fold keeps every functional source change verbatim.
             Hunk line counts are recomputed from the surviving lines and the
             @@ header is rewritten (the -/+ start numbers are kept; patch(1)
             and git apply resolve the offsets).

  fragments: [{piece, hunk, file, reason}]
             Authored replacement: the file under compose/fragments/ holds
             exactly one --- / +++ section whose hunks replace the source
             hunk (used only where the de-gated code must differ from the L0
             text; the descriptor records the reason, so no change vanishes
             silently).

Usage:  python3 tools/compose.py --check        # verify every descriptor
        python3 tools/compose.py --write        # write the bare composed diffs
                                                # (series/v2/source/<entry>.diff)
        python3 tools/compose.py --selftest     # the engine's own checks

The same engine is imported by tools/gen-series.py --v2, which prepends the
format-patch mail header to each composed diff and verifies the descriptor's
expected_sha256 fail-closed before writing the review-form entry.
"""

import hashlib
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SERIES_DIR = TOOLS.parent
REPO_ROOT = SERIES_DIR.parents[1]
ORIGINALS = REPO_ROOT / 'target-skeleton' / 'target' / 'linux' / 'hisilicon' / 'patches-6.18'
COMPOSE = SERIES_DIR.parent / 'compose'
# The bare composed diffs (provenance artefacts; the generator reads the
# descriptors, not these files).
WRITE_DIR = SERIES_DIR / 'series' / 'v2' / 'source'


def parse_unified(text, piece=None):
    """Split a unified diff into files.  Each hunk is
    {'lines': [...], 'piece': piece, 'idx': 1-based hunk index within the
    piece (across its files, in source order)}."""
    lines = text.splitlines(keepends=True)
    files = []
    cur = None
    hunk_idx = 0
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('--- ') and i + 1 < len(lines) and lines[i + 1].startswith('+++ '):
            cur = {'head': [ln, lines[i + 1]], 'hunks': []}
            files.append(cur)
            i += 2
            continue
        if cur is None:
            i += 1
            continue
        if ln.startswith('@@'):
            hunk_idx += 1
            cur['hunks'].append({'lines': [ln], 'piece': piece, 'idx': hunk_idx})
            i += 1
            continue
        if cur['hunks']:
            cur['hunks'][-1]['lines'].append(ln)
        i += 1
    return files


def select_hunks(files, spec):
    """Select hunks: spec is "all" or a list of 1-based indices (per file order)."""
    out = []
    for f in files:
        if spec == 'all':
            out.append({'head': f['head'], 'hunks': list(f['hunks'])})
        else:
            hs = [h for h in f['hunks'] if h['idx'] in spec]
            if hs:
                out.append({'head': f['head'], 'hunks': hs})
    return out


def merge_files(parts):
    """Merge every piece that touches the same file (the header kept once;
    the hunks are re-sorted into file order so the composed diff applies
    against the v2 tree the same way the L0 stack authored it)."""
    merged = []
    index = {}
    for p in parts:
        for f in p:
            # the +++ target path identifies the file across pieces (the
            # --- a/<path> line would collide on '--- /dev/null' for every
            # created file); creation and modification sections of the same
            # path stay separate so the creation reduction can merge them
            # into one final --- /dev/null section.
            key = (f['head'][1].strip(),
                   f['head'][0].startswith('--- /dev/null'))
            if key in index:
                merged[index[key]]['hunks'].extend(f['hunks'])
            else:
                index[key] = len(merged)
                merged.append({'head': f['head'], 'hunks': list(f['hunks'])})
    for f in merged:
        f['hunks'].sort(key=_hunk_sort_key)
    return merged


def _hunk_start(hunk):
    """The -file start line from the @@ header (0 for a /dev/null creation)."""
    hdr = hunk['lines'][0]
    try:
        part = hdr.split(' ')[1]
        start = part.split(',')[0]
        return int(start.lstrip('-'))
    except (IndexError, ValueError):
        return 0


def _hunk_sort_key(hunk):
    # (-start, piece order) keeps same-anchor inserts in piece (L0) order.
    return (_hunk_start(hunk), hunk['piece'] or '', hunk['idx'])


def _rewrite_hunk_header(lines, renum_start=None):
    """Regenerate the @@ header counts from the surviving hunk lines.

    renum_start overrides the -/+ start numbers with the recorded v2-tree
    position (the descriptors carry the renumber map; patch(1) on this host
    requires near-exact start numbers, and the recorded positions make every
    composed hunk carry the true line number it has in the v2 tree)."""
    hunk_ctx = {'renum_start': renum_start}
    hdr = lines[0].rstrip('\n')
    parts = hdr.split(' ')
    # parts: ['@@', '-a,b', '+c,d', '@@', 'tail', ...]
    body = lines[1:]
    pre = sum(1 for ln in body if ln.startswith(' '))
    post = sum(1 for ln in body if ln.startswith('+'))
    minus = sum(1 for ln in body if ln.startswith('-'))

    def start_of(hdr_part, sign):
        try:
            n = int(hdr_part.lstrip(sign).split(',')[0])
        except ValueError:
            n = 1
        return n

    old_n = hunk_ctx['renum_start'] if hunk_ctx['renum_start'] is not None \
        else start_of(parts[1], '-')
    new_n = hunk_ctx['renum_start'] if hunk_ctx['renum_start'] is not None \
        else start_of(parts[2], '+')
    tail = ' '.join(parts[4:])
    old = '-%d%s' % (old_n, (',' + str(pre + minus)) if pre + minus != 1 else '')
    new = '+%d%s' % (new_n, (',' + str(pre + post)) if pre + post != 1 else '')
    return '@@ %s %s @@%s\n' % (old, new, (' ' + tail) if tail else '')


def _find_hunk(merged, piece, hunk_idx):
    """Locate one hunk by (piece, idx); hard error when ambiguous/missing."""
    found = []
    for f in merged:
        for h in f['hunks']:
            if h['piece'] == piece and h['idx'] == hunk_idx:
                found.append((f, h))
    if not found:
        raise SystemExit('hunk not found: piece %s hunk %d (selected hunks only)' % (piece, hunk_idx))
    if len(found) > 1:
        raise SystemExit('ambiguous hunk: piece %s hunk %d matched %d hunks' % (piece, hunk_idx, len(found)))
    return found[0]


def _fragment_file(frag):
    """Load a fragment file; it must be exactly one --- / +++ section."""
    p = COMPOSE / 'fragments' / frag['file']
    if not p.is_file():
        raise SystemExit('missing fragment file: %s' % p)
    files = parse_unified(p.read_text(), piece=None)
    if len(files) != 1 or not files[0]['hunks']:
        raise SystemExit('fragment %s must contain exactly one file section with hunks' % frag['file'])
    return files[0]


def _apply_fragments(merged, fragments):
    for frag in fragments:
        f, h = _find_hunk(merged, frag['piece'], frag['hunk'])
        frag_f = _fragment_file(frag)
        if frag_f['head'][0].strip() != f['head'][0].strip():
            raise SystemExit('fragment %s header %s does not match hunk file %s'
                             % (frag['file'], frag_f['head'][0].strip(), f['head'][0].strip()))
        # The fragment may carry several hunks (e.g. a hook plus a trailing
        # description hunk); splice each in place of the source hunk.
        pos = f['hunks'].index(h)
        new_hunks = [
            {'lines': list(fh['lines']), 'piece': h['piece'], 'idx': h['idx'],
             'fragment': frag['file']}
            for fh in frag_f['hunks']
        ]
        f['hunks'][pos:pos + 1] = new_hunks


def _apply_drops(merged, drops):
    """Every drop must remove at least one line; a stale pattern fails closed.

    Range drops are applied in descending line order per hunk, so their
    1-based line numbers always refer to the original hunk body."""
    ordered = sorted(drops, key=lambda d: -(d.get('line_from') or 0))
    for d in ordered:
        entire = d.get('entire', False)
        pat = d.get('pattern', '' if entire else None)
        reason = d.get('reason', '')
        piece = d.get('piece')
        hunk_idx = d.get('hunk')
        line_from = d.get('line_from')
        line_to = d.get('line_to')
        removed = 0
        if piece is not None and line_from is not None:
            # a contiguous 1-based line range inside the hunk (incl. endpoints)
            if line_to is None or line_to < line_from:
                raise SystemExit('range drop needs line_from <= line_to: %r' % reason)
            f, h = _find_hunk(merged, piece, hunk_idx)
            body = h['lines'][1:]
            if line_from < 1 or line_to > len(body):
                raise SystemExit('range drop out of hunk bounds: %r (%s)' % (reason, pat))
            h['lines'] = h['lines'][:1] + body[:line_from - 1] + body[line_to:]
            removed = 1
            continue
        if piece is not None:
            if entire and hunk_idx is None:
                raise SystemExit('entire-hunk drop needs piece and hunk: %r' % reason)
            f, h = _find_hunk(merged, piece, hunk_idx)
            if entire:
                h['lines'] = ['\x00']  # marker: whole hunk dropped
                removed = 1
            else:
                kept = []
                for ln in h['lines']:
                    if pat in ln:
                        removed += 1
                    else:
                        kept.append(ln)
                h['lines'] = kept
        else:
            for f in merged:
                for h in f['hunks']:
                    kept = []
                    for ln in h['lines']:
                        if pat in ln:
                            removed += 1
                        else:
                            kept.append(ln)
                    h['lines'] = kept
        if removed == 0:
            raise SystemExit('drop did not remove a line: %r (%s)' % (pat, reason))



def _apply_hunk_to_lines(base, hunk_lines):
    """Apply one hunk (lines with markers) to a list of file lines in place.

    The hunk's pre-image (its context and '-' lines, in order) is located in
    the current base by content, so earlier drops/inserts of the fold cannot
    shift it out of reach."""
    pre = [ln[1:].rstrip('\n') for ln in hunk_lines[1:]
           if ln.startswith(' ') or ln.startswith('-')]
    if pre:
        found = -1
        for i in range(len(base) - len(pre) + 1):
            if all(base[i + j] == pre[j] for j in range(len(pre))):
                found = i
                break
        if found < 0:
            raise SystemExit('creation merge: pre-image not found: %r'
                             % (pre[0][:60] if pre else ''))
    else:
        found = len(base)
    out = base[:found]
    # walk the hunk against the located pre-image
    for ln in hunk_lines[1:]:
        if ln.startswith(' '):
            out.append(ln[1:].rstrip('\n'))
        elif ln.startswith('+'):
            out.append(ln[1:].rstrip('\n'))
        elif ln.startswith('-'):
            pass  # the removal is consumed by the located pre-image
        elif ln.startswith('@@'):
            continue
    out.extend(base[found + len(pre):])
    return out


def _reduce_creations(merged):
    """A file created and then modified inside one fold must be a single
    --- /dev/null section whose one hunk carries the complete final content
    (git apply and patch(1) both refuse a creation followed by a same-patch
    modification section on this host).  The modification hunks are applied
    to the creation content in memory; a mismatch fails closed."""
    by_old = {}
    for f in merged:
        if f['head'][0].startswith('--- a/'):
            by_old[f['head'][0][6:].rstrip('\n')] = f
    absorbed_paths = set()
    reduced = []
    absorbed = []
    for f in merged:
        if not f['head'][0].startswith('--- /dev/null'):
            reduced.append(f)
            continue
        path = f['head'][1][6:].rstrip('\n')
        extra = by_old.get(path)
        if not extra:
            reduced.append(f)
            continue
        creation = [h for h in f['hunks'] if h['lines'] != ['\x00']]
        if not creation:
            raise SystemExit('creation merge: no creation hunk for %s' % path)
        base = []
        for h in creation:
            base.extend(l[1:].rstrip('\n') for l in h['lines'][1:] if l.startswith('+'))
        for h in extra['hunks']:
            if h['lines'] == ['\x00']:
                absorbed.append(h)
                continue
            base = _apply_hunk_to_lines(base, h['lines'])
            absorbed.append(h)
        absorbed.extend(creation)
        f['hunks'] = [{'lines': ['@@ -0,0 +1,%d @@\n' % len(base)]
                       + ['+' + l + '\n' for l in base],
                       'piece': creation[0]['piece'], 'idx': creation[0]['idx'],
                       'merged_creation': True}]
        reduced.append(f)
        absorbed_paths.add(path)
    reduced = [f for f in reduced
               if not (f['head'][0].startswith('--- a/')
                       and f['head'][0][6:].rstrip('\n') in absorbed_paths)]
    return reduced, absorbed

def _apply_inserts(merged, inserts):
    """Authored insertions: add + lines after an anchored line of one hunk.

    Used only where the de-gated code must differ from the L0 text (recorded
    in the descriptor, so the authoring is auditable).  Every insert must add
    at least one line.

    after_match is either a single line substring (anchored after its last
    hit, the legacy behavior) or a list of substrings that must match a
    consecutive run of lines (anchored after the run's last line).  The list
    form fails closed unless exactly one run matches, so an anchor that
    occurs twice in a hunk cannot silently pick the wrong occurrence."""
    for ins in inserts:
        piece = ins['piece']
        hunk_idx = ins['hunk']
        match = ins.get('after_match')
        lines = ins['lines']
        if not lines:
            raise SystemExit('insert with no lines: %r' % ins.get('reason', ''))
        if not match:
            raise SystemExit('insert needs after_match: %r' % ins.get('reason', ''))
        f, h = _find_hunk(merged, piece, hunk_idx)
        body = h['lines'][1:]
        if isinstance(match, list):
            if not match:
                raise SystemExit('multi-line insert anchor is empty: %r'
                                 % ins.get('reason', ''))
            runs = [i + len(match) - 1
                    for i in range(len(body) - len(match) + 1)
                    if all(match[j] in body[i + j]
                           for j in range(len(match)))]
            if not runs:
                raise SystemExit('multi-line insert anchor not found: %r (%s)'
                                 % (match, ins.get('reason', '')))
            if len(runs) > 1:
                raise SystemExit('multi-line insert anchor is ambiguous (%d runs): %r (%s)'
                                 % (len(runs), match, ins.get('reason', '')))
            after = runs[0] + 1
        else:
            hits = [i for i, ln in enumerate(body) if match in ln]
            if not hits:
                raise SystemExit('insert anchor not found: %r (%s)' % (match, ins.get('reason', '')))
            after = hits[-1] + 1
        add = []
        for ln in lines:
            if not ln.startswith('+'):
                ln = '+' + ln
            add.append(ln if ln.endswith('\n') else ln + '\n')
        h['lines'] = h['lines'][:1] + body[:after] + add + body[after:]


def _apply_recontext(merged, rules):
    """Context-only line replacements inside one hunk; every rule must match."""
    for rule in rules:
        piece = rule['piece']
        hunk_idx = rule['hunk']
        find = rule['find']
        replace = rule['replace']
        if not find.startswith(' ') or not replace.startswith(' '):
            raise SystemExit('recontext may only rewrite context lines: %r' % find)
        if not find.strip():
            raise SystemExit('recontext find must not be a blank context line: %r' % find)
        f, h = _find_hunk(merged, piece, hunk_idx)
        replaced = 0
        out = []
        for ln in h['lines']:
            if ln.startswith(' ') and ln.rstrip('\n') == find.rstrip('\n'):
                out.append(replace if replace.endswith('\n') else replace + '\n')
                replaced += 1
            else:
                out.append(ln)
        if replaced == 0:
            raise SystemExit('recontext find not found: piece %s hunk %d %r (%s)'
                             % (piece, hunk_idx, find, rule.get('reason', '')))
        h['lines'] = out


def compose_diff(pieces):
    """Assemble the composed unified diff from the descriptor pieces."""
    all_files = []
    for piece in pieces:
        src = ORIGINALS / piece['patch']
        if not src.is_file():
            raise SystemExit('missing source patch: %s' % src)
        files = parse_unified(src.read_text(), piece=piece['patch'])
        all_files.append(select_hunks(files, piece.get('hunks', 'all')))
    merged = merge_files(all_files)
    return merged


def render(merged, renumber=None):
    """Render the merged structure back to a unified diff text."""
    out = []
    for f in merged:
        live = []
        for h in f['hunks']:
            if h['lines'] == ['\x00']:
                continue  # whole hunk dropped
            body = h['lines'][1:]
            if not any(ln[:1] in ('+', '-') and ln[1:].strip() for ln in body):
                continue  # every real change line was dropped: no-op hunk
            live.append(h)
        if not live:
            continue  # every hunk of this file section was dropped
        # the recorded v2-tree start numbers, keyed by the +++ path and the
        # 1-based position of the hunk in this file section's emission order
        path = f['head'][1][6:].rstrip('\n')
        starts = {}
        trails = {}
        if renumber:
            for r in renumber:
                if r['file'] == path:
                    starts[r['hunk']] = r['start']
                    trails[r['hunk']] = r.get('trailing', [])
        out.append(f['head'][0])
        out.append(f['head'][1])
        for k, h in enumerate(live, 1):
            own_tail = []
            for l in reversed(h['lines'][1:]):
                if l.startswith(' '):
                    own_tail.insert(0, l[1:].rstrip('\n'))
                else:
                    break
            trail = list(trails.get(k, []))
            # never duplicate the hunk's own trailing context: the appended
            # lines may continue the hunk's own trailing context or overlap
            # it entirely, so drop the longest matching overlap
            overlap = 0
            for ov in range(1, min(len(own_tail), len(trail)) + 1):
                if own_tail[-ov:] == trail[:ov]:
                    overlap = ov
            trail = trail[overlap:]
            for t in trail:
                h['lines'].append(' ' + t + '\n')
            h['lines'][0] = _rewrite_hunk_header(h['lines'],
                                                 renum_start=starts.get(k))
            out.extend(h['lines'])
    return ''.join(out)


def apply_drops(text, drops):
    """Back-compatible wrapper: global pattern drops on a rendered text."""
    for d in drops:
        pat = d['pattern']
        if pat not in text:
            raise SystemExit('drop pattern not found: %r (%s)' % (pat, d.get('reason', '')))
        lines = text.splitlines(keepends=True)
        kept = [ln for ln in lines if pat not in ln]
        if len(kept) == len(lines):
            raise SystemExit('drop pattern did not remove a line: %r' % pat)
        text = ''.join(kept)
    return text


def load_descriptors():
    descs = []
    if COMPOSE.is_dir():
        for p in sorted(COMPOSE.glob('*.json')):
            d = json.loads(p.read_text())
            d['_path'] = p
            descs.append(d)
    return descs


def compose_entry(d):
    """Assemble one descriptor's composed diff (the bare unified body).

    Entries with a 'sections' list emit the recorded tree-diff sections
    (the true diff between the entry's parent tree and its tree, captured
    host-side during the fold execution; perfect line numbers and trailing
    context, and the descriptor sha pins them).  The pieces/drop/recontext/
    fragment rules remain the audit contract: the generator still verifies
    that every source + line is carried by the emitted sections unless a
    recorded rule consumed it."""
    sections = d.get('sections')
    if sections:
        out = []
        for s in sections:
            p = COMPOSE / 'fragments' / s['file']
            if not p.is_file():
                raise SystemExit('missing section file: %s' % s['file'])
            out.append(p.read_text())
            if not out[-1].endswith('\n'):
                out[-1] += '\n'
        return ''.join(out)
    merged = compose_diff(d['pieces'])
    _apply_fragments(merged, d.get('fragments', []))
    _apply_drops(merged, d.get('drop', []))
    _apply_recontext(merged, d.get('recontext', []))
    _apply_inserts(merged, d.get('inserts', []))
    merged, creation_absorbed = _reduce_creations(merged)
    d['_creation_absorbed'] = creation_absorbed
    body = render(merged, renumber=d.get('renumber'))
    # Drops recorded as applied inside an authored fragment: the pattern must
    # be gone from the final body (fail-closed proof the fragment really did
    # apply them) and must exist in the raw pieces text (proof it was a real
    # source line, not a fictional drop).
    raw = render(compose_diff(d['pieces']), renumber=d.get('renumber'))
    for rec in d.get('dropped_in_fragments', []):
        pat = rec['pattern']
        # The gate text may legitimately survive as a '-' removal line; it
        # must be gone from every context and '+' line of the final body.
        leftover = [ln for ln in body.splitlines()
                    if pat in ln and not ln.startswith('-')]
        if leftover:
            raise SystemExit('drop recorded as applied-in-fragment still present: %r' % pat)
        if pat not in raw:
            raise SystemExit('drop recorded as applied-in-fragment not found in source pieces: %r' % pat)
    return body


def check_descriptors():
    """Verify every descriptor; returns (num, all_match)."""
    descs = load_descriptors()
    if not descs:
        print('compose: no descriptors yet (the scaffold state)')
        return 0, True
    ok = True
    for d in descs:
        diff = compose_entry(d)
        sha = hashlib.sha256(diff.encode()).hexdigest()
        exp = d.get('expected_sha256', '')
        state = 'MATCH' if exp and exp == sha else ('unverified' if not exp else 'MISMATCH')
        print('%-40s %s' % (d['entry'], state))
        if exp and exp != sha:
            ok = False
    return len(descs), ok


def write_descriptors():
    """Write the bare composed diffs to series/v2/source/ (provenance)."""
    descs = load_descriptors()
    if not descs:
        print('compose: no descriptors to write')
        return 0
    WRITE_DIR.mkdir(parents=True, exist_ok=True)
    for d in descs:
        diff = compose_entry(d)
        sha = hashlib.sha256(diff.encode()).hexdigest()
        exp = d.get('expected_sha256', '')
        if exp and exp != sha:
            raise SystemExit('refusing to write a mismatching composed diff: %s' % d['entry'])
        (WRITE_DIR / (d['entry'] + '.diff')).write_text(diff)
        print('wrote %-40s %s' % (d['entry'] + '.diff', sha))
    return 0


def audit_entry(d):
    """Return per-piece/hunk audit data for the generator's carry check.

    The generator verifies that every +/-/context line of every selected
    source hunk survives in the composed body unless a recorded rule consumed
    it (drop pattern, recontext replacement) or the hunk was replaced by an
    authored fragment / dropped entirely.  This function returns the rule
    bookkeeping for that check; nothing here weakens the sha256 contract."""
    pieces = {}
    for piece in d['pieces']:
        src = ORIGINALS / piece['patch']
        files = parse_unified(src.read_text(), piece=piece['patch'])
        sel = select_hunks(files, piece.get('hunks', 'all'))
        hunks = []
        for f in sel:
            for h in f['hunks']:
                hunks.append(h)
        pieces[piece['patch']] = {'hunks': hunks}
    global_drops = [d for d in d.get('drop', []) if d.get('piece') is None]
    scoped_drops = [d for d in d.get('drop', []) if d.get('piece') is not None]
    pattern_drops = [d for d in scoped_drops if d.get('pattern')]
    range_drops = [(d['piece'], d['hunk'], d['line_from'], d['line_to'])
                   for d in scoped_drops if d.get('line_from') is not None]
    entire = set((d['piece'], d['hunk']) for d in scoped_drops if d.get('entire'))
    recontexts = {}
    for r in d.get('recontext', []):
        recontexts.setdefault((r['piece'], r['hunk']), []).append(r)
    fragments = set((f['piece'], f['hunk']) for f in d.get('fragments', []))
    return {
        'pieces': pieces,
        'global_drops': global_drops,
        'scoped_drops': pattern_drops,
        'range_drops': range_drops,
        'entire': entire,
        'recontexts': recontexts,
        'fragments': fragments,
    }


def main(argv):
    if '--selftest' in argv:
        # the engine's own checks: a parse/select/merge roundtrip
        sample = '--- a/x.c\n+++ b/x.c\n@@ -1 +1 @@\n-a\n+b\n--- a/y.c\n+++ b/y.c\n@@ -2 +2 @@\n-c\n+d\n'
        files = parse_unified(sample, piece='t')
        assert len(files) == 2, files
        assert [h['idx'] for f in files for h in f['hunks']] == [1, 2]
        sel = select_hunks(files, [1])
        assert len(sel) == 1 and len(sel[0]['hunks']) == 1
        merged = merge_files([sel])
        assert len(merged) == 1
        assert apply_drops('keep\ndrop_me\nkeep\n', [{'pattern': 'drop_me', 'reason': 't'}]) == 'keep\nkeep\n'
        print('compose engine selftest: PASS (parse/select/merge/drops)')
        return 0
    if '--write' in argv:
        return write_descriptors()
    # --check is the default: verify every descriptor against its recorded hash
    n, ok = check_descriptors()
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
