#!/bin/sh
# Times clot over a checkout with a warm disk cache: `bench.sh CLOT BLOOD_REPO`. Ten runs over the
# whole repo, then a hundred over one file as one line. On a machine busy with other work,
# `FIRST='sudo chrt -f 20'` gives clot the processors for the second it runs.
clot=$1
cd "$2" || exit
format='%es wall, %Us user, %Ss system'
"$clot" > /dev/null
find . -name '*.blood' -not -path '*/.*' -print0 | xargs -0 cat | wc -lc
for _ in 1 2 3 4 5 6 7 8 9 10; do
    $FIRST /usr/bin/time -f "$format" "$clot" > /dev/null
done
one=compiler/lint/types.blood
wc -lc $one
$FIRST /usr/bin/time -f "100 runs: $format" sh -c "for _ in \$(seq 100); do $clot $one; done" > /dev/null
