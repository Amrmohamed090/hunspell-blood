# Hunspell in Blood

A port of [Hunspell](https://github.com/hunspell/hunspell) 1.7.6 from C++ to
[Blood](https://github.com/anomalyco/blood) (compiler 0.0.28). It reads the same dictionaries,
takes the same options and prints the same output as the C++ programs, upstream's oddities included.

## Build and run

    scripts/build.sh            # every program, into bin/
    bin/hunspell -d en_US file.txt
    echo "helo wrold" | bin/hunspell -d en_US -a

The compiler is looked for in `.toolchain/` first, then on `PATH`. The programs link to ncurses.
They are built for x86-64-v3 processors (from about 2013 on); set `BLOOD_CPU=generic` for older ones.

| Folder | Content |
| --- | --- |
| `src/hunspell` | the library: dictionaries, affixes, compounds, suggestions, analysis |
| `src/parsers` | text, HTML, LaTeX, man, XML and OpenDocument readers |
| `src/cli` | the `hunspell` program and its interactive screen |
| `src/tools` | analyze, chmorph, munch, unmunch, hzip, hunzip, example, apitest |
| `scripts/dict` | upstream's script tools, copied unchanged |
| `tests/upstream` | upstream's test suite |
| `bench` | the benchmark and its results |

## How it was compared with the C++ version

The reference is upstream 1.7.6 built with g++ 15. Output, messages and exit status must be equal byte by byte.

| Check | Result |
| --- | --- |
| Upstream's test suite | 179 pass, 1 does not apply (it inspects the C++ shared library) |
| All 25 modes, upstream's test dictionaries, generated input, ticking clock | 17,600 runs with two clocks, 0 differ |
| All 25 modes, real dictionaries: 18 languages from LibreOffice and the system's en_US, ticking clock | 475 runs, 0 differ |
| The same modes and test dictionaries with the real clock | 8,800 runs: 1 differed and 5 were too large to compare, all with the `timelimit` dictionary, which is made to hit the time limits |
| Damaged dictionaries (fuzzing), 5 seeds | 15,000 runs, 0 differ |
| Good, encrypted, cut and damaged `hzip` files | 600 runs, 0 differ |
| Other tools and command line options | 181 comparisons, 0 differ |
| Interactive screen, driven through a terminal | 32 sessions, 0 differ (time limits raised) |

Hunspell gives up on slow words after 50, 100 and 250 ms, so its output can depend on the speed of the
computer. The ticking clock removes that: `parity.py --tick N` gives both programs a clock that moves on by N
microseconds at each reading. The limits stay as they are, and both programs must read the clock equally often
and stop at the same point to print the same text. They do.

To repeat a comparison, build upstream 1.7.6 and pass the folder with its programs as `REF_BIN`:

    scripts/upstream_tests.sh bin
    scripts/parity.py REF_BIN bin tests/upstream --tick 100
    scripts/parity.py REF_BIN bin tests/upstream
    scripts/fuzz.py REF_BIN bin tests/upstream
    scripts/parity_tools.sh REF_BIN bin
    scripts/parity_screen.py REF_BIN bin
    scripts/parity_hzip.py REF_BIN bin LARGE_FILE.dic
    scripts/parity_formats.py REF_BIN bin

What is left to do is in `TODO.md`.

## Where it is not the same

- **Suggestions for slow words depend on the clock, in both versions.** With large compounding dictionaries
  the C++ program too can print different suggestions from one run to the next. Blood is faster, so it
  sometimes gets further before a limit and offers a suggestion that C++ had no time for.
- **No C or C++ library interface.** There is no `libhunspell` to link to: applications such as
  LibreOffice and Firefox can't load this port. Blood programs can use the `hunspell` namespace.
- `affixcompress`, `makealias`, `wordforms`, `ispellaff2myspell` and `wordlist2hunspell` are
  upstream's own shell, awk and Perl scripts, not ports.
- Tried on 64-bit Linux only.

## Speed

Blood's processor time divided by that of C++; below 1.00 Blood is faster. Each group is the geometric mean of
its cases, and each case the median of 7 rounds on an idle Intel i5-1235U, with the ratio taken within each round.
All programs printed the same output in all 80 cases. Times of one program moved by up to 50% between rounds.

| Task | Cases | Blood / C++ `-O2` | Blood / C++ `-O3`, v3, LTO | Range against `-O3` |
| --- | --- | --- | --- | --- |
| load a dictionary, check one word | 19 | 0.60 | 0.62 | 0.33–0.81 |
| spell check | 19 | 0.61 | 0.64 | 0.42–0.92 |
| suggest | 19 | 0.46 | 0.50 | 0.35–0.92 |
| analyse (`-m`) | 6 | 0.59 | 0.62 | 0.51–0.69 |
| stem (`-s`) | 6 | 0.63 | 0.67 | 0.49–0.99 |
| HTML, XML, TeX, nroff, OpenDocument, pipe mode | 6 | 0.62 | 0.67 | 0.49–0.80 |
| munch, unmunch, hzip, hunzip, analyze | 5 | 0.56 | 0.63 | 0.39–0.84 |
| **all** | 80 | **0.57** | **0.60** | |

Some of the cases:

| Case | C++ `-O2` | C++ `-O3` | Blood | Blood / `-O3` | Memory, MB (C++ `-O2` / Blood) |
| --- | --- | --- | --- | --- | --- |
| load en_US | 0.013 s | 0.012 s | 0.008 s | 0.68 | 9 / 8 |
| load ko | 0.273 s | 0.262 s | 0.104 s | 0.40 | 54 / 63 |
| load tr | 0.355 s | 0.349 s | 0.116 s | 0.33 | 35 / 27 |
| spell da, 2000 words | 0.714 s | 0.707 s | 0.651 s | 0.92 | 17 / 15 |
| spell de, 6411 words | 0.122 s | 0.117 s | 0.073 s | 0.63 | 20 / 18 |
| spell en_US, 77238 words | 0.136 s | 0.121 s | 0.091 s | 0.76 | 9 / 7 |
| spell hu, 5166 words | 0.195 s | 0.188 s | 0.110 s | 0.59 | 19 / 18 |
| suggest da, 3 words | 2.952 s | 2.897 s | 2.663 s | 0.92 | 17 / 15 |
| suggest en_US, 7 words | 0.140 s | 0.122 s | 0.058 s | 0.48 | 10 / 8 |
| suggest ru, 3 words | 0.143 s | 0.124 s | 0.056 s | 0.45 | 15 / 14 |
| analyse de, 8000 words | 0.149 s | 0.144 s | 0.090 s | 0.63 | 21 / 18 |
| stem hu, 1000 words | 0.242 s | 0.241 s | 0.237 s | 0.99 | 19 / 18 |
| format HTML, 60000 words | 0.127 s | 0.117 s | 0.080 s | 0.69 | 9 / 8 |
| tool hunzip de.dic | 0.061 s | 0.057 s | 0.022 s | 0.39 | 5 / 5 |

Blood uses more memory in two places: the Korean dictionary (63 MB against 54) and `hzip`, which reads its
input whole (12 MB against 5 for `de.dic`). The full list is in `bench/results.txt`. The 19 dictionaries are those of the table above. Suggestions use builds of
all programs with 40 times longer time limits, so that they do equal work. "`-O3`, v3, LTO" is
`-O3 -march=x86-64-v3 -flto`, the processor level that Blood targets too.

    bench/build.sh UPSTREAM_SOURCE OUT && python3 bench/run.py OUT DICT_DIR

## Licence

A derivative of Hunspell, under the same terms: MPL 1.1, GPL 2.0 or LGPL 2.1. See `LICENSE`,
`license.myspell` and the `COPYING` files. Hunspell is by László Németh and contributors, and is
based on MySpell by Kevin Hendricks.
