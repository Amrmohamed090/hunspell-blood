#!/bin/bash
# Runs Hunspell's own test suite (tests/upstream) against the programs in DIR (default: ./bin).
# Usage: scripts/upstream_tests.sh [DIR]
cd "$(dirname "$0")/.." || exit 1
bin=$(cd "${1:-bin}" && pwd) || exit 1
w=$(mktemp -d) && trap 'rm -rf "$w"' EXIT
# the scripts expect upstream's build tree
mkdir -p "$w/src/tools" "$w/home"
cp -r tests/upstream "$w/tests"
cp scripts/dict/* "$bin"/* "$w/src/tools/"
printf '#!/bin/sh\nshift\nexec "$@"\n' >"$w/libtool"
for t in gh616_api gh1032 gh1055 gh1058 gh1155; do
    printf '#!/bin/sh\nexec "%s/apitest" %s "$@"\n' "$bin" "${t%_api}" >"$w/tests/$t"
done
chmod +x "$w/libtool" "$w"/tests/gh*[0-9i]
cd "$w/tests" || exit 1
export HOME=$w/home LC_ALL=C
one() {
    case $1 in
    *.dic) set -- "$1" ./test.sh "$1" ;;
    *) set -- "$1" bash "./$1" ;;
    esac
    n=$1; shift
    timeout 60 "$@" >"$n.out" 2>&1
    rc=$?
    # 77 is automake's code for a test that does not apply
    if [ $rc = 0 ]; then echo "PASS $n"; elif [ $rc = 77 ]; then echo "SKIP $n"; sed 's/^/    /' "$n.out"; else echo "FAIL $n"; sed 's/^/    /' "$n.out" | head -20; fi
}
export -f one
sed -n '/^TESTS/,/[^\\]$/p' Makefile.am | tr -d '\\\t' | tr ' ' '\n' | grep '\.\(dic\|test\|sh\)$' |
    xargs -P 8 -I{} bash -c 'one {}' >"$w/results"
grep -v '^PASS' "$w/results"
p=$(grep -c '^PASS' "$w/results"); f=$(grep -c '^FAIL' "$w/results")
echo "$p passed, $f failed, $(grep -c '^SKIP' "$w/results") skipped"
[ "$f" = 0 ] && [ "$p" -gt 0 ]
