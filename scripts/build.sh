#!/bin/sh
# Builds every program into DIR (default: ./bin). Usage: scripts/build.sh [DIR]
set -e
cd "$(dirname "$0")/.."
[ -f .toolchain/env.sh ] && . ./.toolchain/env.sh
out=${1:-bin}
mkdir -p "$out"
# a few at a time: each build is one process that uses about a core
printf '%s\n' cli.main:hunspell tools.analyze.main:analyze tools.chmorph.main:chmorph tools.munch.main:munch \
    tools.unmunch.main:unmunch tools.hzip.main:hzip tools.hunzip.main:hunzip tools.example.main:example tools.apitest.main:apitest |
    xargs -P 4 -I{} sh -c 'p={}; blood build "hunspell.${p%:*}" -o "$0/${p#*:}" --opt 3 --lto thin' "$out"
