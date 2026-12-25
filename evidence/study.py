#!/usr/bin/env python3
"""Does a metric find the functions that get fixed? `study.py BLOOD_REPO CLOT FROM TO`

Scores every non-test function at FROM, then asks which ones a later small `fix` commit up to TO
touched. A fix is small when it touches at most 15 functions; larger ones are sweeps.

Written and committed before its second period was looked at. The first period (v0.0.19..v0.0.22)
chose between metrics; the second (v0.0.22..dev) tests the choice, with these claims:

  H1  clot ranks fixed functions better than textbook McCabe, which skips `?`, `??`, `let else`,
      guards and the implicit failure of `f() catch`.
  H2  nothing here beats clot both overall and against functions of the same size in the same file.

Each claim is judged by a 95% interval of the difference, resampling whole files.
"""
import bisect, collections, io, json, multiprocessing, os, re, subprocess, sys, tarfile, tempfile

import numpy as np

from oracle import lex, walk

TEXTBOOK = ("If", "While", "For", "Filter", "Arm", "And", "Or", "Catch")
STRUCTURES = ("if", "while", "for", "match", "catch")


def git(repo, *args, binary=False):
    out = subprocess.run(["git", "-C", repo, *args], capture_output=True, check=True).stdout
    return out if binary else out.decode(errors="replace")


def score(clot, root):
    """Every function under `root`, as clot reports it."""
    out = subprocess.run([clot, "--json"], cwd=root, capture_output=True).stdout
    return json.loads(out)["functions"]


def is_code(f):
    path = f["file"]
    test = " " in f["name"] and "_for_" not in f["name"]
    return not test and not path.endswith("tests.blood") and "/tests/" not in path and "/vendor/" not in path


def metrics(job):
    """The candidate metrics for each function of one file."""
    path, functions = job
    src = open(path, "rb").read()
    rows = []
    for f in functions:
        lo, hi = f["body"]
        tokens = []
        lex(src, lo, tokens, end=hi)
        texts = [t for t, _ in tokens]
        kinds = collections.Counter(d["choice"].split(".")[1] for d in f["decisions"])
        steps = list(walk(texts))
        cognitive = sum(1 + depth if k in STRUCTURES else k in ("elif", "block", "&&", "||") for k, _, depth, *_ in steps)
        whiles, loops = kinds["While"], texts.count(b"loop")
        rows.append({
            "tokens": len(texts),
            "lines": src.count(b"\n", lo, hi) + 1,
            "textbook": 1 + sum(kinds[k] for k in TEXTBOOK),
            "blood map": 1 + sum(kinds[k] for k in TEXTBOOK if k != "Filter") + whiles + loops,
            "clot": f["complexity"],
            "one per match": f["complexity"] - kinds["Arm"] + texts.count(b"match"),
            "cognitive": cognitive,
            "nesting": max((depth for _, _, depth, *_ in steps), default=0),
            "`?` only": kinds["Propagate"],
            "clot, `?` twice": f["complexity"] + kinds["Propagate"],
            "clot + calls": f["complexity"] + sum(t == b"(" and re.match(rb"\w", p) is not None for p, t in zip(texts, texts[1:])),
        })
    return rows


def touched(repo, clot, start, end):
    """(path, name) of each function a small fix commit in start..end changed, as named before it."""
    changes = collections.defaultdict(list)
    for commit in git(repo, "log", "--no-merges", "--format=%H", "--grep=^fix", f"{start}..{end}").split():
        old = blob = None
        for line in git(repo, "diff", "-M", "-U0", "--full-index", f"{commit}^", commit, "--", "*.blood").splitlines():
            if line.startswith("index "):
                blob = line.split()[1].split("..")[0]
            elif line.startswith("--- "):
                old = line[6:]
            elif line.startswith("@@") and int(blob, 16):
                at, n = re.match(r"@@ -(\d+)(?:,(\d+))?", line).groups()
                changes[commit].append((blob, old, int(at), int(n or 1)))
    with tempfile.TemporaryDirectory() as root:
        for blob in {c[0] for cs in changes.values() for c in cs}:
            open(f"{root}/{blob}.blood", "wb").write(git(repo, "cat-file", "blob", blob, binary=True))
        spans = collections.defaultdict(list)
        starts = {}
        for f in score(clot, root):
            if f["file"] not in starts:
                src = open(f"{root}/{f['file']}", "rb").read()
                starts[f["file"]] = [i for i, b in enumerate(src) if b == 10]
            last = bisect.bisect_left(starts[f["file"]], f["body"][1]) + 1
            spans[f["file"][:-6]].append((f["line"], last, f["name"]))
    fixes = collections.Counter()
    for commit, hunks in changes.items():
        # A pure insertion (n == 0) lands after line `at`; it touches a function only from inside.
        hit = {(old, name) for blob, old, at, n in hunks for lo, hi, name in spans[blob]
               if lo <= at + max(n, 1) - 1 and at < hi + (n > 0)}
        if len(hit) <= 15:
            fixes.update(hit)
    return fixes


def auc(y, x, w):
    """Weighted chance that a fixed function outranks an unfixed one, ties counting half."""
    order = np.argsort(x, kind="stable")
    x, y, w = x[order], y[order], w[order]
    first = np.r_[True, x[1:] != x[:-1]]
    group = np.cumsum(first) - 1
    pos = np.bincount(group, w * y)
    neg = np.bincount(group, w * ~y)
    return ((np.cumsum(neg) - neg / 2) * pos).sum() / (pos.sum() * neg.sum())


def matched(y, x, size, file, tolerance):
    """Per file: summed chance that a fixed function outranks its size-matched file mates, and count."""
    wins, tries = np.zeros(file.max() + 1), np.zeros(file.max() + 1)
    order = np.argsort(file, kind="stable")
    for rows in np.split(order, np.flatnonzero(np.diff(file[order])) + 1):
        fixed, others = rows[y[rows]], rows[~y[rows]]
        for i in fixed:
            mates = others[np.abs(np.log(size[others] / size[i])) < tolerance]
            if len(mates):
                wins[file[i]] += np.mean((x[i] > x[mates]) + 0.5 * (x[i] == x[mates]))
                tries[file[i]] += 1
    return wins, tries


def main():
    repo, clot, start, end = sys.argv[1:]
    clot = os.path.abspath(clot)
    with tempfile.TemporaryDirectory() as root:
        tarfile.open(fileobj=io.BytesIO(git(repo, "archive", start, binary=True))).extractall(root, filter="data")
        files = collections.defaultdict(list)
        for f in filter(is_code, score(clot, root)):
            files[f"{root}/{f['file']}"].append(f)
        with multiprocessing.Pool() as pool:
            rows = [r for rs in pool.imap(metrics, files.items()) for r in rs]
    functions = [f for fs in files.values() for f in fs]
    fixes = touched(repo, clot, start, end)
    y = np.array([fixes[f["file"], f["name"]] > 0 for f in functions])
    ids = {}
    file = np.array([ids.setdefault(f["file"], len(ids)) for f in functions])
    table = {k: np.array([r[k] for r in rows], float) for k in rows[0]}
    print(f"{start}..{git(repo, 'rev-parse', '--short', end).strip()}: {len(y)} functions, {y.sum()} fixed by a small fix, in {len(set(file[y]))} files")

    rng = np.random.default_rng(1976)
    draws = [np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids)) for _ in range(2000)]
    unit = np.ones(len(ids), int)
    results = {}
    for name, x in table.items():
        wins, tries = matched(y, x, table["tokens"], file, 0.2)
        overall = [auc(y, x, w[file].astype(float)) for w in [unit] + draws]
        same = [(wins @ w) / (tries @ w) for w in [unit] + draws]
        top = np.argsort(-x, kind="stable")[:1000]
        results[name] = np.array(overall), np.array(same), y[top].mean()
    print(f"\n{'metric':17} {'overall':>7} {'vs clot, 95%':>18} {'same size':>10} {'vs clot, 95%':>18} {'top 1000':>9}")
    base = results["clot"]
    for name, (overall, same, top) in results.items():
        cells = []
        for a, b in ((overall, base[0]), (same, base[1])):
            lo, hi = np.percentile((a - b)[1:], [2.5, 97.5])
            cells += [f"{a[0]:.3f}", f"{lo:+.3f} to {hi:+.3f}"]
        print(f"{name:17} {cells[0]:>7} {cells[1]:>18} {cells[2]:>10} {cells[3]:>18} {top:>9.1%}")

    print(f"\n{'complexity':12} {'functions':>9} {'fixed':>7} {'as size predicts':>17}")
    by_size = np.argsort(np.argsort(table["tokens"], kind="stable")) * 100 // len(y)
    predicted = (np.bincount(by_size, y, 100) / np.bincount(by_size, minlength=100))[by_size]
    for lo, hi in ((1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 50), (51, 100), (101, 9999)):
        band = (table["clot"] >= lo) & (table["clot"] <= hi)
        print(f"{f'{lo}-{hi}' if hi < 9999 else f'{lo}+':12} {band.sum():>9} {y[band].mean():>7.1%} {predicted[band].mean():>17.1%}")

    highest = [i for i in np.argsort(-table["clot"], kind="stable")[:10] if y[i]]
    print(f"\n{(y & (table['clot'] <= 3)).sum()} fixed functions score 3 or less, and {(y & (table['clot'] > 50)).sum()} of {(table['clot'] > 50).sum()} above 50 were fixed, where size predicts {predicted[table['clot'] > 50].sum():.0f}")
    print(f"fixed among the ten highest: {', '.join(functions[i]['name'] for i in highest) or 'none'}")


if __name__ == "__main__":
    main()
