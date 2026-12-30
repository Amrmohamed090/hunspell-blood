#!/bin/bash
# Compares the other programs and the command line options with the C++ ones.
# Usage: scripts/parity_tools.sh REF_BIN BLOOD_BIN [DICT_DIR]
ref=$(cd "$1" && pwd); blood=$(cd "$2" && pwd); here=$(cd "$(dirname "$0")/.." && pwd)
dicts=${3:+$(cd "$3" && pwd)}
w=$(mktemp -d) && trap 'rm -rf "$w"' EXIT
mkdir -p "$w/home" "$w/in"; cp "$here"/tests/upstream/*.{aff,dic,good,wrong,txt,html} "$w/in/" 2>/dev/null
cp /usr/share/hunspell/en_US.* "$w/in/" 2>/dev/null
export HOME=$w/home LC_ALL=C.utf8
n=0; bad=0
# same NAME COMMAND: runs COMMAND in a fresh copy of the inputs, with $B as the program folder
same() {
    name=$1; shift
    for x in ref blood; do
        rm -rf "$w/run"; cp -r "$w/in" "$w/run"; rm -rf "$w/home"; mkdir "$w/home"
        (cd "$w/run" && B=${!x} timeout 60 bash -c "$*" >"$w/$x.out" 2>"$w/$x.err" <"${stdin:-/dev/null}"; echo "status $?" >>"$w/$x.out"
         find . "$w/home" -newer "$w/in" -type f | sort | xargs -r md5sum) >"$w/$x.files" 2>&1
        [ "$x" = ref ] || true
    done
    n=$((n + 1))
    # bash names the program's folder in its own messages
    sed -i "s#$ref#BIN#g" "$w"/ref.{out,err}; sed -i "s#$blood#BIN#g" "$w"/blood.{out,err}
    for k in out err files; do
        if ! cmp -s "$w/ref.$k" "$w/blood.$k"; then
            bad=$((bad + 1)); echo "DIFF $name ($k)"; diff -a "$w/ref.$k" "$w/blood.$k" | head -${SHOW:-6} | cut -c1-200
        fi
    done
}
touch -d '1 minute ago' "$w/in"
cd "$w/in" || exit 1
printf 'hello wrold\nteh cat.\n' >t.txt; printf 'drinks a car\ndrink eats\n' >m.txt
printf 'xyzzy\nplugh/work\n*cat\n' >pers
printf 'a\n' >'-dash.txt'; printf '<p>helo <b>wrold</b></p>' >x.html
mkdir z && printf '<office:text><text:p>helo wor<text:span text:style-name="T1">l</text:span>d</text:p><text:p>teh</text:p></office:text>' >z/content.xml
(cd z && zip -q ../doc.odt content.xml); cp doc.odt 'bad;name.odt'; cp z/content.xml doc.fodt; rm -r z
printf '5\ncreate\ncreated\ncreates\nrecreate\nrecreated\n' >w.lst
for d in base affixes alias morph; do [ -f $d.aff ] && same "unmunch $d" "\$B/unmunch $d.dic $d.aff"; done
same "unmunch en_US" '$B/unmunch en_US.dic en_US.aff'
same "munch small" '$B/munch w.lst affixes.aff'
same "munch base" '$B/munch w.lst base.aff'
head -4000 en_US.dic | sed 's#/.*##' | sort -u >r; (wc -l <r; cat r; sed 's/$/s/' r | head -2000; sed 's/$/ed/' r | tail -1500) >w2.lst
same "munch en_US" '$B/munch w2.lst en_US.aff'
same "munch errors" '$B/munch; $B/munch a; $B/munch nofile nofile; $B/munch nofile base.aff; echo x >e; $B/munch e base.aff'
same "unmunch errors" '$B/unmunch; $B/unmunch a; $B/unmunch nofile nofile; $B/unmunch nofile base.aff'
same "hzip" '$B/hzip en_US.dic en_US.aff base.dic t.txt'
same "hzip key" '$B/hzip -P secret en_US.dic base.aff'
same "hzip odd" ': >empty; printf x >one; head -c 300000 /dev/zero | tr "\0" a >long; seq 1 60000 >nums; tr -d "\n" <nums >nonl; $B/hzip empty one long nums nonl'
same "hzip errors" '$B/hzip; $B/hzip -h; $B/hzip -q; $B/hzip -P; $B/hzip nofile'
same "hunzip" '$B/hzip en_US.dic en_US.aff base.dic; for f in *.hz; do $B/hunzip $f; done'
same "hunzip key" '$B/hzip -P secret en_US.dic; $B/hunzip en_US.dic.hz secret; $B/hunzip en_US.dic.hz wrong; $B/hunzip en_US.dic.hz'
same "hunzip errors" '$B/hunzip; $B/hunzip -h; $B/hunzip nofile; $B/hunzip t.txt'
same "spell from hz" '$B/hzip en_US.dic en_US.aff; rm en_US.dic en_US.aff; $B/hunspell -d en_US -l t.txt'
same "spell from hz key" '$B/hzip -P k en_US.dic; rm en_US.dic; $B/hunspell -d ./en_US -P k -l t.txt; $B/hunspell -d ./en_US -P j -l t.txt'
for d in *.good; do d=${d%.good}; same "analyze $d" "\$B/analyze $d.aff $d.dic $d.good; [ -f $d.wrong ] && \$B/analyze $d.aff $d.dic $d.wrong"; done
same "analyze gen" '$B/analyze morph.aff morph.dic m.txt; $B/analyze en_US.aff en_US.dic m.txt; $B/analyze en_US.aff en_US.dic t.txt'
same "analyze errors" '$B/analyze; $B/analyze a; $B/analyze a b nofile'
same "chmorph" '$B/chmorph morph.aff morph.dic m.txt is:sg_3 is:past_1; $B/chmorph morph.aff morph.dic morph.good is:plur is:sg; $B/chmorph a b nofile c d; $B/chmorph a'
same "example" '$B/example en_US.aff en_US.dic t.txt; $B/example a; $B/example en_US.aff en_US.dic base.dic nofile'
same "help" '$B/hunspell -h; $B/hunspell --help; $B/hunspell -v; $B/hunspell --version; $B/hunspell -vv'
same "missing" '$B/hunspell -d nodict; $B/hunspell -d en_US nofile; $B/hunspell -l -d en_US t.txt nofile; $B/hunspell -d en_US,nodict -l t.txt'
same "files" '$B/hunspell -d en_US -l t.txt x.html; $B/hunspell -d en_US -a t.txt; $B/hunspell -d en_US -u3 t.txt x.html; $B/hunspell -d en_US -L t.txt'
same "dash" '$B/hunspell -d en_US -l -- -dash.txt t.txt; $B/hunspell -d en_US -l --; $B/hunspell -d en_US -l - "" -q'
same "several dictionaries" '$B/hunspell -d base,en_US -a t.txt m.txt; $B/hunspell -d en_US,base,affixes -l t.txt; $B/hunspell -d en_US,en_US,en_US,en_US,en_US,en_US,base,base,base,base,base,base -l t.txt'
same "dictionary only" 'mkdir x; printf "1\nwrold\n" >x/extra.dic; $B/hunspell -d en_US,x/extra -a t.txt'
same "personal" '$B/hunspell -d en_US -p pers -a pers; cp pers $HOME/.hunspell_en_US; $B/hunspell -d en_US -l pers; $B/hunspell -d en_US --no-default-personal -l pers; WORDLIST=pers $B/hunspell -d en_US -l pers'
same "personal save" 'printf "*xyzzy\n*wrold/cat\n@tmpword\n#\n&\n*later\n#\nxyzzy wrold tmpword later\n" | $B/hunspell -d en_US -a; cat $HOME/.hunspell_*'
same "personal save -p" 'printf "*xyzzy\n#\n" | $B/hunspell -d en_US -a -p pers; cat pers; printf "*xyzzy\n#\n" | $B/hunspell -d en_US -a -p new; cat $HOME/new; printf "*x\n#\nx\n" | env -u HOME $B/hunspell -d en_US -a'
same "personal encoding" 'printf "caf\303\251x\n" >u; $B/hunspell -d base -p u -l u; LC_ALL=C $B/hunspell -d en_US -p u -l u'
same "odf" '$B/hunspell -d en_US -l doc.odt doc.fodt; $B/hunspell -d en_US -O -l doc.fodt; $B/hunspell -d en_US -U doc.odt; $B/hunspell -d en_US -l "bad;name.odt"'
same "odf broken" 'cp t.txt b.odt; $B/hunspell -d en_US -l b.odt 2>&1 | sed s,/tmp/hunspell......,TMP,'
same "directory" 'mkdir q; $B/hunspell -d en_US -l q; $B/hunspell -d q -l t.txt; mkdir q.aff q.dic; $B/hunspell -d q -l t.txt'
same "locale names" 'for l in en_US.UTF-8 C POSIX en_US@euro xx_YY ""; do echo $l; LC_ALL=$l DICPATH=. $B/hunspell -a t.txt; done; DICTIONARY=base $B/hunspell -a t.txt; DICTIONARY= $B/hunspell -a t.txt'
same "search path" 'mkdir -p "$HOME/.local/share/hunspell" d2/hunspell; cp base.* "$HOME/.local/share/hunspell"; cp affixes.* d2/hunspell; rm base.* affixes.*; for v in A=1 XDG_DATA_HOME=$PWD/d2 XDG_DATA_HOME=d2 XDG_DATA_DIRS=$PWD/d2:rel DICPATH=::d2/hunspell:; do env $v $B/hunspell -d base -l t.txt; env $v $B/hunspell -d affixes -l t.txt; done'
same "-D" 'DICPATH=. $B/hunspell -D 2>&1 | grep -v "/share/\(hun\|my\)spell" ; DICPATH=. $B/hunspell -D -d base -l t.txt 2>&1 | grep -v /share/'
same "mode order" '$B/hunspell -d en_US -a -m t.txt; $B/hunspell -d en_US -m -a t.txt; $B/hunspell -d en_US -l -a t.txt; $B/hunspell -d en_US -a -l t.txt; $B/hunspell -d en_US -G t.txt; $B/hunspell -d en_US --trace t.txt; $B/hunspell -d'
same "encodings" 'printf "caf\351 na\357ve\n" >l1; for e in ISO8859-1 ISO-8859-2 utf-8 utf8 UTF8 KOI8-R nonsense TIS620-2533 UTF-16 EUC-JP; do for d in en_US base base_utf; do for m in -a -l -m; do echo $e $d $m; $B/hunspell -d $d -i $e $m l1 t.txt; done; done; done'
same "input" 'printf "one\0two wrold\nlast" >i; $B/hunspell -d en_US -a i; $B/hunspell -d en_US -l i; printf "a\r\nwrold\r\n\r\n" | $B/hunspell -d en_US -a; printf "" | $B/hunspell -d en_US -a; printf "\n\n" | $B/hunspell -d en_US'
same "long line" 'head -c 40000 /dev/zero | tr "\0" x >i; $B/hunspell -d en_US -a i; $B/hunspell -d en_US -l i; $B/hunspell -d en_US -m i'
same "spellml" 'printf "%s\n" "<?xml?><query type=\"analyze\"><word>cats</word></query>" >i; $B/example en_US.aff en_US.dic i
printf "%s\n" "<?xml?><query type=\"stem\"><word>cats</word></query>" "<?xml?><query type=\"generate\"><word>cat</word><word>dogs</word></query>" "<?xml?><query type=\"generate\"><word>cat</word><code><a>is:pl</a></code></query>" "<?xml?><query type=\"add\"><word>zork</word></query>" "zork" "<?xml?><query>" "<?xml?>" "<?xml?><query type=\"stem\"><word>" >i; $B/example en_US.aff en_US.dic i; $B/example morph.aff morph.dic i'
echo "$n comparisons, $bad differ"
[ $bad = 0 ]
