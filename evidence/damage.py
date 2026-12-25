#!/usr/bin/env python3
"""Runs clot over damaged files: it must not crash, and must agree with `oracle.py` on what still parses.
`damage.py CLOT BLOOD_REPO COUNT SEED`

Each file is one of the repo's own with one to four runs of bytes cut, copied elsewhere or swapped.
"""
import glob, json, os, random, subprocess, sys, tempfile

import oracle


def damage(r, text):
    for _ in range(r.randint(1, 4)):
        a, b = sorted(r.randrange(len(text) + 1) for _ in range(2))
        b = min(b, a + r.choice((1, 2, 10, 200)))
        at = r.randrange(len(text) + 1)
        text = r.choice((text[:a] + text[b:], text[:at] + text[a:b] + text[at:], text[:a] + text[a:b][::-1] + text[b:]))
    return text


def main():
    clot, repo, count, r = sys.argv[1], sys.argv[2], int(sys.argv[3]), random.Random(int(sys.argv[4]))
    paths = [p for p in sorted(glob.glob(f"{repo}/**/*.blood", recursive=True)) if os.path.getsize(p) < 60000 and "/.git/" not in p]
    with tempfile.TemporaryDirectory() as root:
        for i in range(count):
            open(f"{root}/{i}.blood", "wb").write(damage(r, open(r.choice(paths), "rb").read()))
        done = subprocess.run([clot, "--json", root], capture_output=True, text=True)
        assert done.returncode in (0, 2), done
        report = json.loads(done.stdout)
        files = {}
        for f in report["functions"]:
            files.setdefault(f["file"], []).append(f)
        differ = [line for job in files.items() for line in oracle.recount(job)]
    print("\n".join(differ + [f"{count} files, {len(report['problems'])} refused, {sum(map(len, files.values()))} functions in the rest, {len(differ)} disagreements"]))
    return bool(differ)


if __name__ == "__main__":
    sys.exit(main())
