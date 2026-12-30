#!/bin/bash
# Builds the programs that bench/run.py compares.
# Usage: bench/build.sh UPSTREAM_SOURCE OUT
#   UPSTREAM_SOURCE: a configured Hunspell 1.7.6 source tree (one that has config.h)
#   OUT gets {cxx-O2,cxx-O3v3,blood} and the same with "-long": their time limits are
#   40 times longer, so that all of them do the same work on suggestions.
#   OUT/tools/{cxx-O2,cxx-O3v3,blood} gets munch, unmunch, hzip, hunzip and analyze.
set -e
here=$(cd "$(dirname "$0")/.." && pwd); up=$(cd "$1" && pwd); mkdir -p "$2"; out=$(cd "$2" && pwd)
[ -f "$here/.toolchain/env.sh" ] && . "$here/.toolchain/env.sh"
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
for k in normal long; do
    mkdir "$w/$k" "$w/$k/blood"; cp -r "$up/src" "$up/config.h" "$w/$k/"; cp -r "$here/src" "$here/package.blood" "$w/$k/blood/"
done
sed -i 's/milliseconds(250)/milliseconds(10000)/;s/milliseconds(100)/milliseconds(4000)/;s/milliseconds(50)/milliseconds(2000)/' "$w/long/src/hunspell/atypes.hxx"
sed -i 's/_NS: i64 = 50000000$/_NS: i64 = 2000000000/;s/_NS: i64 = 100000000$/_NS: i64 = 4000000000/;s/_NS: i64 = 250000000$/_NS: i64 = 10000000000/' "$w"/long/blood/src/hunspell/*.blood
[ "$(grep -c 'milliseconds([0-9]*000)' "$w/long/src/hunspell/atypes.hxx")" = 3 ] || { echo "C++ time limits not found" >&2; exit 1; }
[ "$(cat "$w"/long/blood/src/hunspell/*.blood | grep -cE '_NS: i64 = (2|4|10)000000000$')" = 3 ] || { echo "Blood time limits not found" >&2; exit 1; }
cxx() { # KIND NAME FLAGS
    cd "$w/$1"; mkdir "$2"
    ls src/hunspell/*.cxx src/parsers/{text,html,latex,man,first,xml,odf}parser.cxx src/tools/hunspell.cxx | xargs -P 4 -I{} sh -c '
        g++ -std=c++14 -w $1 -DHAVE_CONFIG_H -DHUNSPELL_STATIC -DHUNSPELL_DATADIR=\"/usr/local/share\" -I. -Isrc/hunspell -Isrc/parsers \
            -c {} -o "$0/$(basename {} .cxx)_$(basename $(dirname {})).o"' "$2" "$3"
    g++ $3 "$2"/*.o -o "$out/$2$4" -lncursesw -ltinfo
}
tools() { # NAME FLAGS
    cd "$w/normal"; mkdir -p "$out/tools/$1"
    for t in munch unmunch hzip hunzip analyze; do
        g++ -std=c++14 -w $2 -DHAVE_CONFIG_H -DHUNSPELL_STATIC -I. -Isrc/hunspell -Isrc/parsers src/tools/$t.cxx "$1"/*_hunspell.o -o "$out/tools/$1/$t"
    done
}
blood_() { cd "$w/$1/blood"; blood build hunspell.cli.main -o "$out/blood$2" --opt 3 --lto thin >/dev/null; }
cxx normal cxx-O2 -O2; cxx normal cxx-O3v3 "-O3 -march=x86-64-v3 -flto=auto"
cxx long cxx-O2 -O2 -long; cxx long cxx-O3v3 "-O3 -march=x86-64-v3 -flto=auto" -long
tools cxx-O2 -O2; tools cxx-O3v3 "-O3 -march=x86-64-v3 -flto=auto"
"$here/scripts/build.sh" "$w/bt" >/dev/null; mkdir -p "$out/tools/blood"
for t in munch unmunch hzip hunzip analyze; do cp "$w/bt/$t" "$out/tools/blood/"; done
blood_ normal & a=$!; blood_ long -long & b=$!; wait $a; wait $b
ls -l "$out"
