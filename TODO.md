# State and open work

Checkpoint of 30 December 2026. The port is complete for the command line programs. Under a ticking clock
no output differs from C++ 1.7.6, and Blood is faster in all 80 benchmark cases (0.60 of `-O3` on average).

## Open

Features
- [ ] No C or C++ library: nothing like `libhunspell` for LibreOffice, Firefox and others to load. Blood can
      build a `cdylib`; it would need upstream's C interface (`hunspell.h`) on top of `src/hunspell`.
- [ ] Tried on 64-bit Linux only.
- [ ] No automatic tests on GitHub yet. `scripts/upstream_tests.sh` needs only the built programs; the
      parity scripts also need upstream 1.7.6 built.

Speed
- [ ] Hungarian stemming is only level with C++ (0.99). The time goes to `morphgen_to` and `morphcmp` in
      `affcheck.blood`. Idea: when the base already has a `ds:` field that does not match the target, no suffix
      can change that, so the whole loop can be skipped.
- [ ] Danish spelling and suggestions gain only 8%. Probably both programs run into the time limits; not checked.
- [ ] Profile-guided builds (`--pgo`) are untried: they need `llvm-profdata` of LLVM 21. Give C++ the same.

Memory
- [ ] Korean dictionary: 63 MB against 54 for C++. Not looked into.
- [ ] `hzip` reads its input whole: 12 MB against 5. Text files to check are read whole too (`Lines.of_file`).

Checks
- [ ] With the real clock the `timelimit` test dictionary can differ (1 of 8,800 runs) and 5 of its runs print
      too much to compare. Expected: it exists to hit the limits, and it is equal under the ticking clock.
- [ ] `parity_formats.py` compares only line counts in pipe mode, where suggestions depend on time.

## To set up again

Not in the repository: the compiler (`.toolchain/`, Blood 0.0.28), the built programs (`bin/`), upstream 1.7.6
and the LibreOffice dictionaries (ar bg cs da de el es he hu it ko lt nb nl pl pt ru tr).

- `scripts/parity.py ... --tick` compiles `ticking_clock.c`, so `cc` must be on `PATH`.
- `scripts/parity_screen.py` is meant for builds with raised time limits, such as those of `bench/build.sh`.
- Run the benchmark alone on the machine; it takes a few minutes.
- `std.bytes.of_str` copies its string on every call: never use it in a loop over characters.
