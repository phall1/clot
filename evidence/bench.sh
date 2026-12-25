#!/bin/sh
# Times clot over a checkout: `bench.sh CLOT BLOOD_REPO`. Clot keeps nothing between runs, so every run
# parses everything. Ten runs over the whole repo; three with every file first dropped from the system's
# disk cache, beside a plain read of the same files; and a hundred over one file, timed as one. On a
# machine busy with other work, `FIRST='sudo chrt -f 20'` gives clot the processors for the second it runs.
clot=$1
cd "$2" || exit
format='%es wall, %Us user, %Ss system'
# It lists package.blood and workspace.blood too, which clot skips: 191 files with 2,562 lines.
files() { find . -name '*.blood' -not -path '*/.*' -print0; }
"$clot" > /dev/null
files | xargs -0 cat | wc -lc
for _ in 1 2 3 4 5 6 7 8 9 10; do
    $FIRST /usr/bin/time -f "$format" "$clot" > /dev/null
done
forget() {
    files | python3 -c '
import os, sys
os.sync()
for path in sys.stdin.read().split("\0")[:-1]:
    with open(path) as f:
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
'
}
for _ in 1 2 3; do
    forget
    $FIRST /usr/bin/time -f "files not in memory: $format" "$clot" > /dev/null
done
forget
files | /usr/bin/time -f "the same files, only read: $format" xargs -0 -P 16 -n 64 cat > /dev/null
one=compiler/lint/types.blood
wc -lc $one
$FIRST /usr/bin/time -f "100 runs: $format" sh -c "for _ in \$(seq 100); do $clot $one; done" > /dev/null
