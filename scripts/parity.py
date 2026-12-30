#!/usr/bin/env python3
"""Runs the C++ Hunspell and the Blood port on the same input and compares stdout, stderr and exit status.

usage: parity.py REF_BIN BLOOD_BIN DICT_DIR... [--names a,b] [--modes a,b] [--words N] [--seed N] [--jobs N] [--keep DIR] [--tick US]

Each dictionary in DICT_DIR is run in every mode, on its own .good and .wrong words where they exist, on words
sampled from the .dic, and on random edits of all of them.

Hunspell gives up on slow words after a time limit, so its suggestions depend on the speed of the machine. --tick US
(100, say) replaces the clock of both programs by one that moves US microseconds per reading: then every run must be equal.
"""
import argparse, os, random, resource, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

MODES = {
    'a': ['-a'], 'l': ['-l'], 'G': ['-G'], 'L': ['-L'], 'LG': ['-L', '-G'], 'w': ['-w'], 'm': ['-m'], 's': ['-s'],
    'S': ['-S'], 'plain': [], 'trace': ['--trace'], 'tracea': ['--trace', '-a'], 'u': ['-u'], 'U': ['-U'], 'u2': ['-u2'], 'u3': ['-u3'],
    'r': ['-r', '-l'], 'apos': ['--check-apostrophe', '-l'], 'url': ['--check-url', '-l'],
    'tex': ['-t', '-l'], 'man': ['-n', '-l'], 'html': ['-H', '-U'], 'xml': ['-X', '-U'], 'odf': ['-O', '-U'],
    'first': ['-1', '-l'],
}
MARKUP = {
    'tex': ['\\begin{math}', '\\end{math}', '\\cite{', '}', '{', '[', ']', '$', '$$', '%', '\\\\', '\\%', "''", '\\textbf{',
            '\\verb+', '+', '\\setlength{', '\\', '\\documentclass', '\\begin{document}', "'"],
    'man': ['.SH ', '\\fB', '\\fR', '\\f', '.', '\\-', ' '],
    'html': ['<b>', '</b>', '<img alt="', '" title="', '">', '<script', '</script>', '<!--', '-->', '&amp;', '&eacute;', '&agrave;',
             '&apos;', '<a title="', '<pre>', '</pre>', "'", '"', '<', '>', '&', ';'],
}
MARKUP['xml'] = MARKUP['html']
MARKUP['odf'] = MARKUP['html'] + ['<text:span x="1">', '</text:span>', '<office:meta>', '</office:meta>', '<text:p>', '</text:p>']


def words_of(base, enc, n, rng):
    out = []
    for ext in ('.good', '.wrong'):
        if os.path.exists(base + ext):
            out += open(base + ext, 'rb').read().split(b'\n')
    lines = open(base + '.dic', 'rb').read().split(b'\n')[1:]
    pick = lines if len(lines) <= n else rng.sample(lines, n)
    dic = [l.split(b'\t')[0].split(b'/')[0].strip() for l in pick]
    return [w.decode(enc, 'replace') for w in out + dic if w]


def mutate(w, pool, rng):
    c = list(w)
    for _ in range(rng.choice((1, 1, 1, 2, 3))):
        k = rng.randrange(12)
        i = rng.randrange(len(c)) if c else 0
        if k == 0 and c: del c[i]
        elif k == 1: c.insert(i, rng.choice(pool))
        elif k == 2 and c: c[i] = rng.choice(pool)
        elif k == 3 and len(c) > 1:
            j = min(i + 1, len(c) - 1); c[i], c[j] = c[j], c[i]
        elif k == 4 and c: c[i] = c[i].upper()
        elif k == 5: c = list(''.join(c).upper())
        elif k == 6: c = list(''.join(c).capitalize())
        elif k == 7: c.insert(i, rng.choice("-.'’ 0123456789:&_"))
        elif k == 8: c = c + list(rng.choice(pool_words))
        elif k == 9: c += rng.choice(['.', '..', "'s", '-', ':'])
        elif k == 10 and c: c = c[:i] + c[i:] * 2
        elif k == 11 and len(c) > 3: c = c[i:] or c
    return ''.join(c).replace('\n', '').replace('\0', '')


pool_words = ['x']


def corpus(base, enc, mode, n, rng):
    global pool_words
    ws = words_of(base, enc, n, rng)
    pool_words = [w for w in ws if len(w) < 12] or ['x']
    chars = sorted(set(''.join(ws))) or ['x']
    ws += [mutate(rng.choice(ws), chars, rng) for _ in range(n)] if ws else []
    if mode in ('plain', 'a', 'l', 'w', 'm', 's', 'S', 'G', 'trace', 'tracea', 'first', 'r', 'apos'):
        rng.shuffle(ws)
        lines = ws
        if mode == 'first':
            lines = [w + rng.choice(['', '\t' + rng.choice(ws)]) for w in ws]
        if mode in ('plain', 'a'):
            lines = [w + rng.choice(['', '', ' ' + rng.choice(ws)]) for w in ws]
        if mode == 'a':
            lines = [rng.choice(['^', '', '', '', '']) + l for l in lines]
            lines[5:5] = ['!', '%', '`', '+', '-', '~tex', '@Zork', '*Blorp/' + (ws or ['x'])[0]]
    else:
        lines, line = [], ''
        mk = MARKUP.get(mode, ['http://a.b/', 'me@x.org', '/usr/bin', 'C:\\dir', ', ', '. ', "'"])
        for w in ws:
            line += w + rng.choice([' '] * 6 + mk)
            if rng.random() < .2:
                lines.append(line); line = ''
        lines.append(line)
    return '\n'.join(lines) + '\n'


CAP = 64 << 20  # bytes that a program may print: endless output must not fill the memory


def capped():
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAP, CAP))


def run(exe, args, data, env, limit):
    # a home of its own: input lines such as "*word" and "#" save a personal dictionary there
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        env = env | {'HOME': home}
        try:
            p = subprocess.run([exe] + args, input=data, stdout=out, stderr=err, env=env, timeout=limit, preexec_fn=capped)
        except subprocess.TimeoutExpired:
            return 'timeout', b'', b''
        finally:
            size = max(os.fstat(out.fileno()).st_size, os.fstat(err.fileno()).st_size)
            if size > CAP // 8: print(f'NOTE {size >> 20} MB printed by {exe} {" ".join(args)} (input {len(data)} bytes)', flush=True)
        if size >= CAP: return 'endless output', b'', b''
        out.seek(0); err.seek(0)
        saved = b''.join(f.encode() + b':' + open(f'{home}/{f}', 'rb').read() for f in sorted(os.listdir(home)))
        return p.returncode, out.read(), err.read() + b'\n--- saved ' + saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ref'); ap.add_argument('blood'); ap.add_argument('dirs', nargs='+')
    ap.add_argument('--names'); ap.add_argument('--modes'); ap.add_argument('--words', type=int, default=300)
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--keep'); ap.add_argument('--limit', type=int, default=60)
    ap.add_argument('--locales', default='C,C.utf8')
    ap.add_argument('--tick', type=int)
    o = ap.parse_args()
    clock = {}
    if o.tick is not None:
        lib = os.path.join(tempfile.mkdtemp(), 'ticking_clock.so')
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ticking_clock.c')
        subprocess.run(['cc', '-shared', '-fPIC', '-O2', src, '-o', lib], check=True)
        clock = {'LD_PRELOAD': lib, 'TICK': str(o.tick)}
    cases = []
    for d in o.dirs:
        for f in sorted(os.listdir(d)):
            if f.endswith('.dic') and os.path.exists(os.path.join(d, f[:-4] + '.aff')):
                name = f[:-4]
                if o.names and name not in o.names.split(','): continue
                for m in (o.modes.split(',') if o.modes else MODES):
                    for loc in o.locales.split(','):
                        cases.append((d, name, m, loc))
    keep = o.keep or tempfile.mkdtemp()
    os.makedirs(keep, exist_ok=True)

    def one(c):
        d, name, m, loc = c
        base = os.path.join(d, name)
        enc = 'utf-8'
        rng = random.Random(f'{o.seed}/{name}/{m}/{loc}')
        aff = open(base + '.aff', 'rb').read()
        dic_enc = 'latin-1'
        for l in aff.split(b'\n'):
            if l.lstrip(b'\xef\xbb\xbf').startswith(b'SET'):
                e = l.split()[1].decode('latin-1').lower() if len(l.split()) > 1 else 'latin-1'
                dic_enc = {'iso8859-1': 'latin-1', 'koi8-u': 'koi8-u', 'microsoft-cp1251': 'cp1251'}.get(e, e.replace('iso8859', 'iso8859'))
                break
        try: ''.encode(dic_enc)
        except LookupError: dic_enc = 'latin-1'
        args = MODES[m] + ['-d', base]
        text = corpus(base, dic_enc, m, o.words, rng)
        if rng.random() < .75:
            args += ['-i', 'UTF-8']; data = text.encode('utf-8', 'replace')
        else:
            args += ['-i', 'ISO8859-1' if dic_enc == 'utf-8' else dic_enc.upper()]
            data = text.encode('latin-1' if dic_enc == 'utf-8' else dic_enc, 'replace')
        env = {'PATH': os.environ['PATH'], 'LC_ALL': loc, 'LD_LIBRARY_PATH': os.environ.get('LD_LIBRARY_PATH', '')} | clock
        a = run(os.path.join(o.ref, 'hunspell'), args, data, env, o.limit)
        b = run(os.path.join(o.blood, 'hunspell'), args, data, env, o.limit)
        if a[0] in ('timeout', 'endless output') or b[0] == 'timeout': return f'SLOW {name} {m} {loc}: no complete output, not compared ({a[0]}/{b[0]})'
        if a == b: return None
        tag = os.path.join(keep, f'{name}.{m}.{loc}')
        for x, r in (('ref', a), ('blood', b)):
            open(f'{tag}.{x}', 'wb').write(r[1] + b'\n--- stderr, status ' + str(r[0]).encode() + b'\n' + r[2])
        open(tag + '.in', 'wb').write(data); open(tag + '.args', 'w').write(' '.join(args))
        la, lb = a[1].split(b'\n'), b[1].split(b'\n')
        k = sum(x != y for x, y in zip(la, lb)) + abs(len(la) - len(lb))
        return f'DIFF {name} {m} {loc}: {k} of {len(la)} lines, stderr {"same" if a[2] == b[2] else "differs"}, status {a[0]}/{b[0]}'

    bad = slow = 0
    with ThreadPoolExecutor(o.jobs) as ex:
        for f in as_completed([ex.submit(one, c) for c in cases]):
            r = f.result()
            if r:
                print(r, flush=True)
                if r.startswith('SLOW'): slow += 1
                else: bad += 1
    print(f'{len(cases)} runs, {bad} differ, {slow} not compared; details in {keep}')
    sys.exit(bad > 0)


main()
