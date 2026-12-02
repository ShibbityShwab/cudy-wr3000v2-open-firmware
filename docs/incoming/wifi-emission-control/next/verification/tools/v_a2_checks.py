#!/usr/bin/env python3
"""v-a2 raw checks: key scan over ALL records, torn geometry, preamble census,
0x00F7 body decode.  Independent of A2's /tmp scripts and of the census lane's decoder.
Usage: python3 v_a2_checks.py [--log PATH] all|rawkeys|torn|preamble|country0073
"""
import sys, re, struct, collections

LOG = "build/wifi-stock-h2d-census/h2d-stock.log"
MRE = re.compile(
    r'^M ts_ms=(\d+) ch=(\d+) idx=(\d+) prime=(\d+) node=0x([0-9a-f]+) len=(\d+) '
    r'flags=0x([0-9a-f]+) total=(\d+) group=(\d+) bid=0x([0-9a-f]+) vap=(\d+) '
    r'chip=(\d+) id=(\d+) dst=(\d+) hex=([0-9a-f]*)$')

def load(path):
    recs = []
    for ln, raw in enumerate(open(path, errors='replace'), 1):
        m = MRE.match(raw.rstrip('\n'))
        if not m:
            continue
        g = m.groups()
        recs.append(dict(line=ln, ts=int(g[0]), length=int(g[5]), total=int(g[7]),
                         group=int(g[8]), chip=int(g[11]), id=int(g[12]),
                         data=bytes.fromhex(g[14])))
    return recs

def torn(r):
    d = r['data']
    return not (len(d) == r['length'] and r['length'] == r['total']
                and struct.unpack('<H', d[4:6])[0] == r['total']
                and 12 <= r['total'] <= 0x700
                and struct.unpack('<H', d[10:12])[0] == 0x5a5a)

def geom(r):
    """complete g0-id1 config geometry incl. the group low nibble and id byte."""
    d = r['data']
    if len(d) < 28 or struct.unpack('<H', d[10:12])[0] != 0x5a5a:
        return None
    if (d[0] & 0x0f) != 0 or d[6] != 1:
        return None
    tot = struct.unpack('<H', d[4:6])[0]
    key = struct.unpack('<H', d[20:22])[0]
    dlen = struct.unpack('<H', d[22:24])[0]
    if tot < 28 or tot > 0x700 or 28 + dlen != tot or len(d) < 24 + dlen:
        return None
    return dict(key=key, dlen=dlen, tot=tot, body=d[24:24 + dlen], hg=d[0])

def main():
    global LOG
    args = sys.argv[1:]
    if '--log' in args:
        i = args.index('--log'); LOG = args[i + 1]; del args[i:i + 2]
    secs = args or ['all']
    recs = load(LOG)
    if secs == ['all'] or 'rawkeys' in secs:
        print('== every record with a plausible g0-id1 header (ANY length validity) ==')
        for key in (0x0000, 0x0065, 0x0069, 0x0073, 0x00F7):
            hits = []
            for r in recs:
                d = r['data']
                if len(d) < 24 or struct.unpack('<H', d[10:12])[0] != 0x5a5a:
                    continue
                if (d[0] & 0x0f) != 0 or d[6] != 1:
                    continue
                if struct.unpack('<H', d[20:22])[0] != key:
                    continue
                hits.append((r['line'], r['ts'], r['chip'], r['length'],
                             r['total'], geom(r) is not None))
            print('key 0x%04X: %d record(s)' % (key, len(hits)))
            for h in hits:
                print('   L%d ts%d chip%d len%d total%d complete_geometry=%s' % h)
    if secs == ['all'] or 'torn' in secs:
        print('== torn g0-id1 records with complete config geometry ==')
        t01 = [r for r in recs if torn(r) and r['group'] == 0 and r['id'] == 1]
        full = [r for r in t01 if geom(r)]
        print('torn log g0/id1: %d, complete geometry: %d' % (len(t01), len(full)))
        valid_keys = set()
        for r in recs:
            if not torn(r):
                g = geom(r)
                if g:
                    valid_keys.add(g['key'])
        keys = collections.Counter(geom(r)['key'] for r in full)
        print('keys:', dict(('0x%04x' % k, v) for k, v in sorted(keys.items())))
        print('torn-only keys:', ['0x%04x' % k for k in sorted(keys) if k not in valid_keys])
    if secs == ['all'] or 'preamble' in secs:
        print('== preamble/token census of valid config-shaped records ==')
        cfg = [r for r in recs if not torn(r) and (r['data'][0] & 0x0f) == 0
               and r['data'][6] == 1 and len(r['data']) >= 28]
        c = collections.Counter(r['data'][12:20].hex() for r in cfg)
        print('valid config-shaped:', len(cfg))
        for p, n in c.most_common(12):
            print('  preamble %s n=%d' % (p, n))
    if secs == ['all'] or 'country0073' in secs:
        print('== key 0x00F7 body decode ==')
        for r in recs:
            g = geom(r)
            if not g or g['key'] != 0x00F7:
                continue
            b = g['body']
            print('L%d ts%d chip%d wire=%d dlen=%d hdrB=%d body[0:2]=%r [2]=%d [3]=%d [4]=%d'
                  % (r['line'], r['ts'], r['chip'], r['total'], g['dlen'],
                     r['data'][3], b[:2], b[2], b[3], b[4]))
            n = b[4]
            for i in range(min(n, (g['dlen'] - 8) // 16)):
                o = 8 + 16 * i
                print('   rec%d word=0x%08x f4=%d f6=%d bitmap=0x%08x'
                      % (i, struct.unpack('<I', b[o:o + 4])[0], b[o + 4],
                         struct.unpack('<H', b[o + 6:o + 8])[0],
                         struct.unpack('<I', b[o + 12:o + 16])[0]))

if __name__ == '__main__':
    main()
