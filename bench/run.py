#!/usr/bin/env python3
"""Compares the speed of the Blood and the C++ programs that bench/build.sh made.

usage: run.py BUILDS DICT_DIR [--rounds N] [--target SECONDS] [--only GROUP,...] [--cpu N] [--json FILE]
Every program is pinned to one processor core. The programs take turns, in an order that is
shuffled every round. Reported: median processor time, median of the rounds' ratios, peak memory and
the largest half-range of a program's times. Outputs must be identical.
"""
import argparse, hashlib, json, os, random, statistics, subprocess, sys, tempfile, zipfile

ap = argparse.ArgumentParser()
ap.add_argument('builds'); ap.add_argument('dicts')
ap.add_argument('--rounds', type=int, default=7); ap.add_argument('--target', type=float, default=.12); ap.add_argument('--only'); ap.add_argument('--cpu', type=int, default=2); ap.add_argument('--json')
o = ap.parse_args()
WHO = ['cxx-O2', 'cxx-O3v3', 'blood']
os.sched_setaffinity(0, {o.cpu})
tmp = tempfile.mkdtemp()
rng = random.Random(7)
ENV = {'PATH': os.environ['PATH'], 'HOME': tmp, 'LC_ALL': 'C.utf8', 'LD_LIBRARY_PATH': os.environ.get('LD_LIBRARY_PATH', '')}


def words(path):
    aff = open(path + '.aff', 'rb').read()
    enc = next((l.split()[1].decode() for l in aff.split(b'\n') if l.startswith(b'SET')), 'latin-1')
    enc = {'microsoft-cp1251': 'cp1251'}.get(enc.lower(), enc)
    w = [l.split('/')[0].split('\t')[0].strip() for l in open(path + '.dic', 'rb').read().decode(enc, 'replace').split('\n')[1:]]
    return [x for x in w if x and ' ' not in x and '\ufffd' not in x]


def text(name, ws, n, damaged):
    """n words: dictionary words, some with an ending added; or all damaged by one letter."""
    out = []
    while len(out) < n:
        w = rng.choice(ws)
        if damaged:
            if not (5 <= len(w) <= 11 and w.isalpha()): continue
            i = rng.randrange(1, len(w) - 1)
            w = rng.choice((w[:i] + w[i + 1:], w[:i] + w[i + 1] + w[i] + w[i + 2:], w[:i] + w[i] + w[i:], w[:i] + rng.choice(ws)[0].lower() + w[i + 1:]))
        elif rng.random() < .4: w += rng.choice(('s', 'e', 'en', 'a', 'ed', 'ing'))
        out.append(w)
    p = f'{tmp}/{name}'
    open(p, 'w').write('\n'.join(' '.join(out[i:i + 10]) for i in range(0, n, 10)) + '\n')
    return p


def run(exe, args, inp):
    out = open(tmp + '/out', 'wb')
    p = subprocess.Popen([exe] + args + ([inp] if inp else []), stdout=out, stderr=subprocess.DEVNULL, env=ENV)
    _, st, ru = os.wait4(p.pid, 0); p.returncode = st
    if st: sys.exit(f'{exe} failed with status {st}')
    return ru.ru_utime + ru.ru_stime, hashlib.md5(open(tmp + '/out', 'rb').read()).hexdigest()


def memory(exe, args, inp):
    # through a small launcher: a child's peak starts at the size of the process that forked it
    p = subprocess.run(['/usr/bin/time', '-f', '%M', '-o', tmp + '/mem', exe] + args + ([inp] if inp else []), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
    return int(open(tmp + '/mem').read())


def find(name):
    for d in (o.dicts, '/usr/share/hunspell'):
        if os.path.exists(f'{d}/{name}.dic'): return f'{d}/{name}'


def small(path):
    """The first 3000 entries of a dictionary, for munch."""
    L = open(path + '.dic', 'rb').read().split(b'\n')[1:3001]
    return b'\n'.join(l.split(b'/')[0].strip() for l in L if l.strip())


def sized(make, args, suffix, start, most):
    """The input that keeps the -O2 program busy for about o.target seconds more than loading does."""
    base = min(run(f'{o.builds}/cxx-O2{suffix}', args, one)[0] for _ in range(2))
    n = start
    while True:
        p = make(n)
        t = run(f'{o.builds}/cxx-O2{suffix}', args, p)[0] - base
        if t >= o.target * .6 or n >= most: return n, p
        n = min(most, max(n + 1, int(n * min(8, 1.1 * o.target / max(t, .004)))))


ALL = [n for n in 'ar bg cs da de el en_US es he hu it ko lt nb nl pl pt ru tr'.split() if find(n)]
W = {n: words(find(n)) for n in ALL}
# (group, name, build suffix, arguments, input) or, for the tools, (group, name, None, [program, arguments], None)
CASES = []
one = tmp + '/one'; open(one, 'w').write('x\n')
for n in ALL:
    CASES.append(('load', n, '', ['-l', '-d', find(n)], one))
for n in ALL:
    k, p = sized(lambda k: text(f's{n}', W[n], k, False), ['-l', '-d', find(n)], '', 2000, 400000)
    CASES.append(('spell', f'{n}, {k} words', '', ['-l', '-d', find(n)], p))
for n in ALL:
    if sum(5 <= len(w) <= 11 and w.isalpha() for w in W[n][:5000]) < 50: continue
    k, p = sized(lambda k: text(f'g{n}', W[n], k, True), ['-a', '-d', find(n)], '-long', 1, 400)
    CASES.append(('suggest', f'{n}, {k} words', '-long', ['-a', '-d', find(n)], p))
for mode, group in (('-m', 'analyse'), ('-s', 'stem')):
    for n in ('en_US', 'de', 'hu', 'ru', 'pt', 'es'):
        if n not in ALL: continue
        k, p = sized(lambda k: text(f'm{mode[1]}{n}', W[n], k, False), [mode, '-d', find(n)], '', 1000, 200000)
        CASES.append((group, f'{n}, {k} words', '', [mode, '-d', find(n)], p))
if 'en_US' in ALL:
    body = open(text('plain', W['en_US'], 60000, False)).read().split('\n')
    for flag, name, wrap in (('-H', 'HTML', '<p class="x">%s <b>bold</b> &amp; http://example.org/a</p>'), ('-X', 'XML', '<p id="x">%s<b/></p>'),
                             ('-t', 'TeX', '\\section{%s} $a+b$ \\emph{word}'), ('-n', 'nroff', '.B x\n%s \\fBbold\\fP')):
        p = f'{tmp}/f{flag[1]}'; open(p, 'w').write('\n'.join(wrap % l for l in body) + '\n')
        CASES.append(('format', f'{name}, 60000 words', '', [flag, '-l', '-d', find('en_US')], p))
    odt = zipfile.ZipFile(tmp + '/f.odt', 'w', zipfile.ZIP_DEFLATED)
    odt.writestr('content.xml', '<office:text>\n' + '\n'.join(f'<text:p text:style-name="P">{l}</text:p>' for l in body) + '\n</office:text>\n'); odt.close()
    CASES.append(('format', 'OpenDocument, 60000 words', '', ['-O', '-l', '-d', find('en_US')], tmp + '/f.odt'))
    CASES.append(('format', 'pipe mode, 60000 words', '', ['-a', '-d', find('en_US')], f'{tmp}/known'))
    ok_words = [w for w in W['en_US'] if w.isascii() and w.isalpha()]
    open(f'{tmp}/known', 'w').write('\n'.join(' '.join(rng.choice(ok_words) for _ in range(10)) for _ in range(6000)) + '\n')
    if os.path.isdir(o.builds + '/tools'):
        en, de = find('en_US'), find('de')
        few = small(en)
        open(tmp + '/m', 'wb').write(b'%d\n%s\n' % (few.count(b'\n') + 1, few))
        open(tmp + '/a', 'w').write('\n'.join(open(text('an', W['en_US'], 4000, False)).read().split()) + '\n')
        open(tmp + '/z', 'wb').write(open(de + '.dic', 'rb').read())
        subprocess.run([o.builds + '/tools/cxx-O2/hzip', tmp + '/z'], check=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        CASES += [('tool', 'munch, 3000 words', None, ['munch', tmp + '/m', en + '.aff'], None),
                  ('tool', 'unmunch en_US', None, ['unmunch', en + '.dic', en + '.aff'], None),
                  ('tool', 'hzip de.dic', None, ['hzip', tmp + '/z'], None),
                  ('tool', 'hunzip de.dic', None, ['hunzip', tmp + '/z.hz'], None),
                  ('tool', 'analyze, 4000 words', None, ['analyze', en + '.aff', en + '.dic', tmp + '/a'], None)]
if o.only: CASES = [c for c in CASES if c[0] in o.only.split(',')]

def command(w, suffix, args):
    return (f'{o.builds}/{w}{suffix}', args) if suffix is not None else (f'{o.builds}/tools/{w}/{args[0]}', args[1:])


def output_of(args):
    """hzip writes a file instead of its standard output."""
    return hashlib.md5(open(args[1] + '.hz', 'rb').read()).hexdigest() if args[0] == 'hzip' else ''


res = []; ok = True
print(f'{"":36}' + ''.join(f'{w:>10}' for w in WHO) + '   blood/O2 blood/O3v3    memory (MB)', flush=True)
for group, name, suffix, args, inp in CASES:
    t = {w: [] for w in WHO}; h = {}
    for r in range(o.rounds):
        for w in rng.sample(WHO, len(WHO)):
            exe, a = command(w, suffix, args)
            s, h[w] = run(exe, a, inp)
            h[w] += output_of(args)
            if group != 'load' and args[0] != 'hzip' and not os.path.getsize(tmp + '/out'): sys.exit(f'{group} {name}: no output, so nothing was measured')
            t[w].append(s)
    m = {w: memory(*command(w, suffix, args), inp) for w in WHO}
    med = {w: statistics.median(v) for w, v in t.items()}
    # each round's own ratio, so that a change of the processor's speed between rounds cancels out
    ratio = {w: statistics.median(b / x for b, x in zip(t['blood'], t[w])) for w in WHO[:2]}
    same = len(set(h.values())) == 1; ok &= same
    res.append({'group': group, 'case': name, 'seconds': med, 'ratio': ratio, 'all': t, 'rss_kb': m, 'same_output': same})
    print(f'{group + " " + name:36}' + ''.join(f'{med[w]:9.3f}s' for w in WHO) + f'{ratio["cxx-O2"]:10.2f}{ratio["cxx-O3v3"]:11.2f}    '
          + ' / '.join(f'{m[w] / 1024:.1f}' for w in WHO) + f'   ±{100 * max((max(v) - min(v)) / 2 / med[w] for w, v in t.items()):.0f}%' + ('' if same else '   OUTPUT DIFFERS'), flush=True)
print()
for g in dict.fromkeys(r['group'] for r in res):
    rs = [r for r in res if r['group'] == g]
    gm = {w: statistics.geometric_mean(r['ratio'][w] for r in rs) for w in WHO[:2]}
    print(f'{g:10}{len(rs):4} cases, geometric mean {gm["cxx-O2"]:.2f} of -O2, {gm["cxx-O3v3"]:.2f} of -O3; range against -O3 {min(r["ratio"]["cxx-O3v3"] for r in rs):.2f}-{max(r["ratio"]["cxx-O3v3"] for r in rs):.2f}')
gm = {w: statistics.geometric_mean(r['ratio'][w] for r in res) for w in WHO[:2]}
print(f'{"all":10}{len(res):4} cases, geometric mean {gm["cxx-O2"]:.2f} of -O2, {gm["cxx-O3v3"]:.2f} of -O3')
if o.json: json.dump({'rounds': o.rounds, 'results': res}, open(o.json, 'w'), indent=1)
sys.exit(not ok)
