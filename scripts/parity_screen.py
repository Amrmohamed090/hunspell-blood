#!/usr/bin/env python3
"""Drives the interactive screen of both programs through a terminal with the same keys.

usage: parity_screen.py REF_BIN BLOOD_BIN
Compares the bytes sent to the terminal, the file written back and the personal dictionary.
"""
import os, pty, random, select, shutil, struct, sys, tempfile, time, fcntl, termios, zipfile

TEXT = """This is a tset of the emergancy brodcast system.
\tTabs\tand wrold and wrold agian
A long line with a mispelled wrd that goes on and on and on, well past the eightieth column, until teh end of it.
Zürich café naïve wrnog’s don't dont O'Riely

runing the last lien xyzzy
"""
CASES = {
    'space': b' ' * 40, 'numbers': b'0' * 6 + b'1' * 4 + b' ' * 30, 'two digits': b'010911' + b' ' * 30,
    'replace': b'Rtest\r' + b'rwords here\r' + b'R\r' + b' ' * 30, 'accept': b'a' * 8 + b'A' * 30, 'insert': b'iIuU' + b'i' * 30,
    'exit': b' 0x', 'quit clean': b'q', 'quit no yes': b'0qn qy', 'help': b'?z  ' + b' ' * 30,
    'stem': b'swrold\rworld\r' + b'sfoo\rnosuchword\r ' + b's\r' + b'sfoo\r\r' + b' ' * 30,
    'redraw': b'\x0c\x0c zZ9' + b' ' * 30, 'escape': b'1\x1b1\x7f0\x08' + b' ' * 30,
}
KEYS = b'0123456789 aiurxqsn?\x0c\r\x1bzRAIUS'


def drive(exe, keys, size, args, name, loc, files):
    d = tempfile.mkdtemp()
    os.makedirs(d + '/home')
    for f, data in files.items():
        open(f'{d}/{f}', 'wb').write(data)
    pid, fd = pty.fork()
    if pid == 0:
        time.sleep(0.05)
        os.chdir(d)
        env = {'PATH': os.environ['PATH'], 'HOME': d + '/home', 'LC_ALL': loc, 'TERM': 'xterm', 'LD_LIBRARY_PATH': os.environ.get('LD_LIBRARY_PATH', '')}
        os.execve(exe, ['hunspell', '-d', 'en_US'] + args + name, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', *size, 0, 0))
    out = b''; status = None
    keys = list(keys)

    def drain(quiet):
        nonlocal out
        while select.select([fd], [], [], quiet)[0]:
            try: b = os.read(fd, 65536)
            except OSError: return False
            if not b: return False
            out += b
        return True
    alive = drain(0.6)
    while alive and keys:
        try: os.write(fd, bytes([keys.pop(0)]))
        except OSError: break
        alive = drain(0.12)
    if alive:
        # out of keys: leave
        for k in b'\r xqy':
            try: os.write(fd, bytes([k]))
            except OSError: break
            if not drain(0.2): break
    for _ in range(50):
        p, st = os.waitpid(pid, os.WNOHANG)
        if p: status = st; break
        time.sleep(0.02)
    else:
        os.kill(pid, 9); os.waitpid(pid, 0); status = 'killed'
    os.close(fd)
    got = {}
    for root, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(root, f)
            got[os.path.relpath(p, d)] = zipfile.ZipFile(p).read('content.xml') if f.endswith('.odt') else open(p, 'rb').read()
    shutil.rmtree(d)
    return out.replace(d.encode(), b'DIR'), got, status


def main():
    ref, blood = (os.path.abspath(p) + '/hunspell' for p in sys.argv[1:3])
    text = TEXT.encode()
    odt = tempfile.mktemp()
    with zipfile.ZipFile(odt, 'w') as z:
        z.writestr('content.xml', '<office:text><text:p>helo wrold</text:p><text:p>teh end</text:p></office:text>')
    odt = open(odt, 'rb').read()
    runs = [(k, v, (24, 80), [], ['t.txt'], 'C.utf8', {'t.txt': text}) for k, v in CASES.items()]
    runs += [('narrow', b' 0 0' + b' ' * 30, (20, 30), [], ['t.txt'], 'C.utf8', {'t.txt': text}),
             ('C locale', b' 0 0' + b' ' * 30, (24, 80), ['-i', 'utf-8'], ['t.txt'], 'C', {'t.txt': text}),
             ('apostrophe', b'0' * 6 + b"Rit's\r" + b' ' * 30, (24, 80), ['--check-apostrophe'], ['t.txt'], 'C.utf8', {'t.txt': text}),
             ('html', b'0' * 9, (24, 80), [], ['x.html'], 'C.utf8', {'x.html': b'<b>wrold</b> helo &amp; "teh"\n'}),
             ('odt', b'0' * 9, (24, 80), [], ['x.odt'], 'C.utf8', {'x.odt': odt}),
             ('two files', b'0x 0' + b' ' * 30, (24, 80), [], ['t.txt', 'u.txt'], 'C.utf8', {'t.txt': text, 'u.txt': b'teh wrold\n'}),
             ('missing second', b'0x', (24, 80), [], ['t.txt', 'nofile'], 'C.utf8', {'t.txt': text})]
    rng = random.Random(5)
    for i in range(12):
        runs.append((f'random {i}', bytes(rng.choice(KEYS) for _ in range(45)), (24, 80), [], ['t.txt'], 'C.utf8', {'t.txt': text}))
    from concurrent.futures import ThreadPoolExecutor
    bad = 0
    with ThreadPoolExecutor(6) as ex:
        jobs = [(r[0], ex.submit(drive, ref, *r[1:]), ex.submit(drive, blood, *r[1:])) for r in runs]
        for name, a, b in jobs:
            a, b = a.result(), b.result()
            what = [w for w, x, y in zip(('screen', 'files', 'status'), a, b) if x != y]
            if what:
                bad += 1
                print(f'DIFF {name}: {", ".join(what)}; status {a[2]}/{b[2]}')
                if os.environ.get('SHOW'):
                    k = next((i for i in range(min(len(a[0]), len(b[0]))) if a[0][i] != b[0][i]), -1)
                    print('  ref  ', a[0][max(0, k - 80):k + 160], '\n  blood', b[0][max(0, k - 80):k + 160])
                    for f in sorted(set(a[1]) | set(b[1])):
                        if a[1].get(f) != b[1].get(f): print('  file', f, a[1].get(f), b[1].get(f))
    print(f'{len(runs)} sessions, {bad} differ')
    sys.exit(bad > 0)


main()
