#!/usr/bin/env python3
"""v-a2: independent adversarial parser for the stock H2D sampler census.

Written from scratch by verifier agent v-a2 (NOT the census lane's decoder and NOT
a2's /tmp scripts). Artifact: build/wifi-stock-h2d-census/h2d-stock.log.

Validity rule re-derived from the log's own fields + record bytes:
  a real host send iff node len == header total (u16 @ +4) == bytes read,
  12 <= total <= 0x700, and the transport tag 0x5A5A is at +10.  A length-valid
  frame whose header group byte is outside the observed H2D group space is a
  stale-head alias, not a family.

Usage: python3 v_a2_census.py [--log PATH] section [section...]
sections: header validity families keys aliases states runtime tornkeys edca timeline
"""
import sys, re, struct, hashlib, collections

LOG = "build/wifi-stock-h2d-census/h2d-stock.log"
MRE = re.compile(
    r'^M ts_ms=(\d+) ch=(\d+) idx=(\d+) prime=(\d+) node=0x([0-9a-f]+) len=(\d+) '
    r'flags=0x([0-9a-f]+) total=(\d+) group=(\d+) bid=0x([0-9a-f]+) vap=(\d+) '
    r'chip=(\d+) id=(\d+) dst=(\d+) hex=([0-9a-f]*)$')

def parse(path):
    recs, header = [], None
    for ln, raw in enumerate(open(path, errors='replace'), 1):
        line = raw.rstrip('\n')
        if ln == 1:
            header = line
        m = MRE.match(line)
        if not m:
            continue
        g = m.groups()
        d = bytes.fromhex(g[14])
        recs.append(dict(line=ln, ts=int(g[0]), ch=int(g[1]), idx=int(g[2]),
                         prime=int(g[3]), node=int(g[4], 16), length=int(g[5]),
                         flags=int(g[6], 16), total=int(g[7]), group=int(g[8]),
                         bid=int(g[9], 16), vap=int(g[10]), chip=int(g[11]),
                         id=int(g[12]), dst=int(g[13]), data=d))
    return header, recs

def tag(d):
    return struct.unpack('<H', d[10:12])[0] if len(d) >= 12 else None

def htotal(d):
    return struct.unpack('<H', d[4:6])[0] if len(d) >= 6 else None

def classify(r):
    d = r['data']
    if len(d) != r['length']:
        return 'torn'
    if htotal(d) != r['total'] or r['length'] != r['total']:
        return 'torn'
    if not (12 <= r['total'] <= 0x700):
        return 'torn'
    if tag(d) != 0x5A5A:
        return 'torn'
    if r['group'] not in (0, 2):
        return 'alias'
    return 'valid'

def cfg(r):
    d = r['data']
    if len(d) < 28:
        return None
    tot = htotal(d)
    if tot is None or not (28 <= tot <= 0x700) or tag(d) != 0x5A5A:
        return None
    key = struct.unpack('<H', d[20:22])[0]
    dlen = struct.unpack('<H', d[22:24])[0]
    if 28 + dlen != tot:
        return None
    if len(d) < 24 + dlen:
        return None
    return dict(key=key, dlen=dlen, body=d[24:24 + dlen],
                hdr_group=d[0], hdr_id=d[6])

def fam(r):
    return 'g%d id%d' % (r['group'], r['id'])

def hx(b):
    return b.hex()

def sec_header(header, recs, path):
    print('== header ==')
    print(header)
    print('sha256', hashlib.sha256(open(path, 'rb').read()).hexdigest())
    print('M records', len(recs), 'span ts', min(r['ts'] for r in recs),
          '..', max(r['ts'] for r in recs),
          '= %.3f s' % ((max(r['ts'] for r in recs) - min(r['ts'] for r in recs)) / 1000.0))

def sec_validity(recs):
    print('== validity ==')
    c = collections.Counter(classify(r) for r in recs)
    print(dict(c), 'sum', sum(c.values()))
    print('read==loglen always:', all(len(r['data']) == r['length'] for r in recs))
    print('header total==log total always:',
          all(htotal(r['data']) == r['total'] for r in recs))
    print('tag==0x5A5A always:', all(tag(r['data']) == 0x5A5A for r in recs))
    print('valid group distribution:',
          dict(collections.Counter(r['group'] for r in recs if classify(r) == 'valid')))
    print('alias group distribution:',
          dict(collections.Counter(r['group'] for r in recs if classify(r) == 'alias')))
    print('torn total-values:', dict(collections.Counter(r['total'] for r in recs if classify(r) == 'torn').most_common(8)))

def sec_families(recs):
    print('== valid families ==')
    val = [r for r in recs if classify(r) == 'valid']
    fams = collections.Counter(fam(r) for r in val)
    print('families', dict(sorted(fams.items())))
    keys = collections.Counter()
    for r in val:
        if r['group'] == 0 and r['id'] == 1:
            c = cfg(r)
            keys[('0x%04x' % c['key']) if c else 'UNPARSED'] += 1
    print('keys n=%d distinct=%d' % (sum(keys.values()), len(keys)))
    for k, n in sorted(keys.items(), key=lambda kv: (-kv[1], kv[0])):
        print('   %s n=%d' % (k, n))

def sec_aliases(recs):
    print('== alias records (valid length, foreign group) ==')
    for r in recs:
        if classify(r) != 'alias':
            continue
        c = cfg(r)
        print('line %d ts %d chip %d len %d total %d group %d id %d key %s hdr %s' % (
            r['line'], r['ts'], r['chip'], r['length'], r['total'], r['group'],
            r['id'], ('0x%04x' % c['key']) if c else '-', hx(r['data'][:8])))

def sec_states(recs, T0):
    print('== every 0x0073 record (valid/alias/torn, complete config geometry) ==')
    rows = []
    for r in recs:
        c = cfg(r)
        if c and c['key'] == 0x0073:
            rows.append((r, c, classify(r)))
    print('total 0x0073 records: %d' % len(rows))
    for r, c, kind in rows:
        body = c['body']
        print('line %4d ts %6d t=%8.3f chip %2d grp %d total %4d len %4d kind %-5s body %-10s state {%s}' % (
            r['line'], r['ts'], (r['ts'] - T0) / 1000.0, r['chip'], r['group'],
            r['total'], r['length'], kind, hx(body),
            body[0] if body else None))
    print('state tally:', dict(collections.Counter(c['body'][0] for _, c, _ in rows if c['body'])))
    print('chip tally:', dict(collections.Counter(r['chip'] for r, _, _ in rows)))
    print('-- context: nearest other decodable config records same chip --')
    others = []
    for r in recs:
        c = cfg(r)
        if c and c['key'] != 0x0073:
            others.append((r['ts'], r['line'], r['chip'], c['key'], c['body']))
    others.sort()
    for r, c, kind in rows:
        before = [x for x in others if x[0] <= r['ts'] and x[2] == r['chip']][-3:]
        after = [x for x in others if x[0] >= r['ts'] and x[2] == r['chip']][:3]
        def fmt(xs):
            return [('t=%.3f' % ((x[0] - T0) / 1000.0), 'L%d' % x[1], 'chip%d' % x[2],
                     '0x%04x' % x[3], hx(x[4])) for x in xs]
        print('  L%d ts %d chip %2d state{%s}: before %s' % (r['line'], r['ts'], r['chip'], c['body'][0], fmt(before)))
        print('      after %s' % (fmt(after),))

def keyed(recs, key):
    rows = []
    for r in recs:
        c = cfg(r)
        if c and c['key'] == key:
            rows.append((r, c, classify(r)))
    return rows

def sec_keys(recs, keys=(0x0000, 0x0065, 0x0069, 0x00F7, 0x0124, 0x0127,
                          0x0052, 0x0005, 0x00D8, 0x011E, 0x0078, 0x0079,
                          0x003C, 0x000B, 0x006F, 0x00EC, 0x02BD, 0x02C2)):
    print('== keyed records (all classes, complete config geometry) ==')
    for key in keys:
        rows = keyed(recs, key)
        print('-- key 0x%04X: %d record(s)' % (key, len(rows)))
        for r, c, kind in rows:
            b = c['body']
            disp = hx(b) if c['dlen'] <= 48 else hx(b[:48]) + '...(%d B)' % c['dlen']
            print('   line %4d ts %6d chip %2d grp %d kind %-5s dlen %3d body %s' % (
                r['line'], r['ts'], r['chip'], r['group'], kind, c['dlen'], disp))

def sec_country(recs):
    print('== key 0x00F7 body detail ==')
    for r, c, kind in keyed(recs, 0x00F7):
        b = c['body']
        print('line %d ts %d chip %d grp %d kind %s dlen %d wiretotal %d' % (
            r['line'], r['ts'], r['chip'], r['group'], kind, c['dlen'], r['total']))
        print('  body[0:9] %s  nrecs %d  tail %s' % (
            hx(b[:9]), (c['dlen'] - 9) // 16, hx(b[9 + ((c['dlen'] - 9) // 16) * 16:])))
        for i in range((c['dlen'] - 9) // 16):
            off = 9 + i * 16
            print('   rec%d %s' % (i, hx(b[off:off + 16])))

def sec_runtime(recs, T0):
    print('== runtime stream after t > 16 s (ts > %d) ==' % (T0 + 16000))
    rt = [r for r in recs if r['ts'] > T0 + 16000 and classify(r) == 'valid']
    print('valid n', len(rt))
    print('families', dict(sorted(collections.Counter(fam(r) for r in rt).items())))
    keys = collections.Counter()
    for r in rt:
        if r['group'] == 0 and r['id'] == 1:
            c = cfg(r)
            keys[('0x%04x' % c['key']) if c else 'UNPARSED'] += 1
    print('keys', dict(sorted(keys.items())))
    stray = []
    for r in rt:
        if r['group'] == 0 and r['id'] == 29:
            continue
        if r['group'] == 0 and r['id'] == 1:
            c = cfg(r)
            if c and c['key'] in (0x00D8, 0x0127):
                continue
        stray.append(r)
    print('stray (not EDCA / not 0x00d8 / not 0x0127):', len(stray))
    for r in stray:
        c = cfg(r)
        print('   line %d ts %d chip %d %s key %s total %d' % (
            r['line'], r['ts'], r['chip'], fam(r),
            ('0x%04x' % c['key']) if c else '-', r['total']))

def sec_tornkeys(recs):
    print('== torn records with a complete g0-id1 config geometry ==')
    n = 0
    keys = collections.Counter()
    for r in recs:
        if classify(r) == 'valid':
            continue
        c = cfg(r)
        if c:
            n += 1
            keys[c['key']] += 1
    print('complete-geometry torn config records:', n)
    print('keys:', dict(('0x%04x' % k, v) for k, v in sorted(keys.items())))
    valid_keys = set()
    for r in recs:
        if classify(r) == 'valid':
            c = cfg(r)
            if c:
                valid_keys.add(c['key'])
    print('torn-only keys:', ['0x%04x' % k for k in sorted(keys) if k not in valid_keys])

def sec_edca(recs):
    print('== valid g0 id29 EDCA payload census ==')
    rows = [r for r in recs if classify(r) == 'valid' and r['group'] == 0 and r['id'] == 29]
    pats = collections.Counter()
    frag = 0
    for r in rows:
        pl = r['data'][12:]
        if len(pl) != 60:
            pats['badlen%d' % len(pl)] += 1
            continue
        if b'\x01\x80\xc2\x00\x00\x13' in pl:
            frag += 1
            pats['1905-fragment'] += 1
        elif pl[:20] == b'\x00' * 20 and pl[20:] == b'\xff' * 40:
            pats['zero20+ff40'] += 1
        else:
            pats['other'] += 1
    print('n', len(rows), 'patterns', dict(pats), 'fragment', frag)
    if frag:
        ex = next(r for r in rows if b'\x01\x80\xc2\x00\x00\x13' in r['data'][12:])
        print('example line %d ts %d chip %d payload %s' % (
            ex['line'], ex['ts'], ex['chip'], hx(ex['data'][12:])))

def sec_timeline(recs, chips, T0):
    print('== per-chip decoded config timeline ==')
    for chip in chips:
        print('-- chip %d --' % chip)
        rows = []
        for r in recs:
            if r['chip'] != chip:
                continue
            c = cfg(r)
            if c:
                rows.append((r['ts'], r['line'], 'key0x%04x' % c['key'],
                             hx(c['body'])[:56], classify(r)))
            elif r['group'] != 0 or r['id'] != 1:
                rows.append((r['ts'], r['line'], fam(r),
                             hx(r['data'][12:12 + 24]), classify(r)))
        rows.sort()
        for ts, line, what, body, kind in rows:
            print('   t=%8.3f L%-4d %-12s %-4s %s' % (
                (ts - T0) / 1000.0, line, what, kind, body))

def main():
    global LOG
    args = sys.argv[1:]
    if '--log' in args:
        i = args.index('--log')
        LOG = args[i + 1]
        del args[i:i + 2]
    header, recs = parse(LOG)
    T0 = min(r['ts'] for r in recs)
    secs = args or ['header', 'validity', 'families', 'keys', 'aliases', 'states',
                    'runtime', 'tornkeys', 'edca', 'timeline']
    for s in secs:
        if s == 'header':
            sec_header(header, recs, LOG)
        elif s == 'validity':
            sec_validity(recs)
        elif s == 'families':
            sec_families(recs)
        elif s == 'keys':
            sec_keys(recs)
        elif s == 'aliases':
            sec_aliases(recs)
        elif s == 'states':
            sec_states(recs, T0)
        elif s == 'runtime':
            sec_runtime(recs, T0)
        elif s == 'tornkeys':
            sec_tornkeys(recs)
        elif s == 'edca':
            sec_edca(recs)
        elif s == 'timeline':
            sec_timeline(recs, (7, 8, 9, 10, 11), T0)
        else:
            print('unknown section', s)

if __name__ == '__main__':
    main()
