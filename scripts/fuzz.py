#!/usr/bin/env python3
"""Damages dictionary files at random and compares both programs on them.

usage: fuzz.py REF_BIN BLOOD_BIN DICT_DIR [--runs N] [--seed N] [--jobs N] [--keep DIR]
A crash of the C++ program (a signal) is counted apart: there is no answer to compare with.
"""
import argparse, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('blood'); ap.add_argument('dir')
ap.add_argument('--runs', type=int, default=2000); ap.add_argument('--seed', type=int, default=1)
ap.add_argument('--jobs', type=int, default=8); ap.add_argument('--keep')
o = ap.parse_args()
names = sorted(f[:-4] for f in os.listdir(o.dir) if f.endswith('.dic') and os.path.exists(f'{o.dir}/{f[:-4]}.aff')
               and os.path.getsize(f'{o.dir}/{f}') < 20000 and 'timelimit' not in f)
affs = [l for n in names for l in open(f'{o.dir}/{n}.aff', 'rb').read().split(b'\n') if l and not l.startswith(b'#')]
keep = o.keep or tempfile.mkdtemp(); os.makedirs(keep, exist_ok=True)
BITS = [b'0', b'-1', b'65535', b'99999999999', b'1', b'2', b'', b'.', b'[', b']', b'[^', b'*', b'/', b',', b'A', b'AB', b'\xff', b'\xc3\xa9',
        b'\xc3', b'\xf0\x9f\x98\x80', b'?', b'(', b')', b' ', b'\t', b'\\/', b'#', b'\r', b'_', b'>', b'<', b'|', b'\xef\xbb\xbf', b'1,2']


def damage(t, rng):
    ls = t.split(b'\n')
    for _ in range(rng.choice((1, 1, 2, 3, 5))):
        k = rng.randrange(9); i = rng.randrange(len(ls)); l = ls[i]
        if k == 0: del ls[i]
        elif k == 1: ls.insert(i, l)
        elif k == 2: ls.insert(i, rng.choice(affs))
        elif k in (3, 4):
            w = l.split(b' ')
            j = rng.randrange(len(w)); w[j] = rng.choice(BITS); ls[i] = b' '.join(w)
        elif k == 5 and l:
            j = rng.randrange(len(l)); ls[i] = l[:j] + rng.choice(BITS) + l[j + rng.randrange(2):]
        elif k == 6: ls[i] = l[:rng.randrange(len(l) + 1)]
        elif k == 7:
            j = rng.randrange(len(ls)); ls[i], ls[j] = ls[j], ls[i]
        elif k == 8: ls[i] = l * rng.choice((2, 40))
        if not ls: ls = [b'']
    return b'\n'.join(ls)


def one(n):
    rng = random.Random(f'{o.seed}/{n}')
    name = rng.choice(names)
    aff, dic = (open(f'{o.dir}/{name}.{e}', 'rb').read() for e in ('aff', 'dic'))
    if rng.random() < .8: aff = damage(aff, rng)
    if rng.random() < .4: dic = damage(dic, rng)
    words = []
    for e in ('good', 'wrong'):
        if os.path.exists(f'{o.dir}/{name}.{e}'): words += open(f'{o.dir}/{name}.{e}', 'rb').read().split(b'\n')
    words += [l.split(b'/')[0] for l in dic.split(b'\n')[1:60]]
    rng.shuffle(words); words = words[:80]
    for i in range(len(words)):
        if rng.random() < .3 and words[i]:
            j = rng.randrange(len(words[i])); words[i] = words[i][:j] + rng.choice(BITS) + words[i][j + rng.randrange(2):]
    base = f'{keep}/{n}'
    open(base + '.aff', 'wb').write(aff); open(base + '.dic', 'wb').write(dic); data = b'\n'.join(words) + b'\n'
    args = rng.choice((['-a'], ['-m'], ['-s'], ['--trace'], ['-S'], ['-a'], [])) + rng.choice((['-i', 'UTF-8'], ['-i', 'ISO8859-1'], []))
    loc = rng.choice(('C', 'C.utf8'))
    def run(exe):
        # a home of its own: input lines such as "*word" and "#" save a personal dictionary there
        with tempfile.TemporaryDirectory() as home:
            env = {'PATH': os.environ['PATH'], 'HOME': home, 'LC_ALL': loc, 'LD_LIBRARY_PATH': os.environ.get('LD_LIBRARY_PATH', '')}
            try: p = subprocess.run([exe + '/hunspell', '-d', base] + args, input=data, capture_output=True, env=env, timeout=20)
            except subprocess.TimeoutExpired: return 'timeout', b'', b''
            saved = b''.join(f.encode() + b':' + open(f'{home}/{f}', 'rb').read() for f in sorted(os.listdir(home)))
            return p.returncode, p.stdout, p.stderr + b'\n--- saved ' + saved
    r = a, b = run(o.ref), run(o.blood)
    if a == b and a[0] != 'timeout':
        os.remove(base + '.aff'); os.remove(base + '.dic'); return None
    open(base + '.in', 'wb').write(data); open(base + '.args', 'w').write(' '.join(args) + f'\nLC_ALL={loc}\n')
    for x, q in zip(('ref', 'blood'), r): open(f'{base}.{x}', 'wb').write(q[1] + b'\n--- stderr\n' + q[2])
    kind = 'REFCRASH' if isinstance(a[0], int) and a[0] < 0 else 'SLOW' if a[0] == 'timeout' else 'TRAP' if b[0] not in (0, 1) or b'trap' in b[2] else 'DIFF'
    return f'{kind} {n} {name} {" ".join(args)}: status {a[0]}/{b[0]} ' + b[2].decode('utf-8', 'replace').strip()[-150:].replace('\n', ' | ') * (kind == 'TRAP')


count = {}
with ThreadPoolExecutor(o.jobs) as ex:
    for r in ex.map(one, range(o.runs)):
        k = r.split()[0] if r else 'same'
        count[k] = count.get(k, 0) + 1
        if r: print(r, flush=True)
print(count, keep)
sys.exit(bool(count.get('DIFF') or count.get('TRAP')))
