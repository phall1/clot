#!/usr/bin/env python3
"""Checks guarded matches on random programs that Blood accepts. `guards.py CLOT COUNT SEED`

Writes COUNT functions with a guarded `match` or `catch` over typed values, and keeps those `blood check`
accepts. For each it works out the true score by running every value of the type through the arms, and compares
clot and `oracle.py`. Patterns are read as written, so clot may differ from the truth where only the
types can tell; it may not differ from the oracle.
"""
import collections, itertools, json, os, random, re, subprocess, sys, tempfile

import oracle

HEAD = """namespace g
enum E { A, B, C(u64), D { a: u64, b: bool }, P(u64, u64) }
struct R { a: u64, b: bool }
struct Io { code: u64 }
enum Net { Down, Slow { ms: u64 } }
const MAX: u64 = 10
fn f(x: u64) -> u64 fails { Io, Net } { if x == 1 { fail Io { code: x } }; if x == 2 { fail Net.Down }; x }
"""
# Each type: its shapes, as the ways to write their name and their fields.
NUMBERS = ("0", "1", "2", "10", "99")
TYPES = {
    "bool": [(("true",), []), (("false",), [])],
    "E": [((".A", "E.A"), []), ((".B", "g.E.B"), []), ((".C", "E.C"), [(None, "u64")]), ((".D", "E.D"), [("a", "u64"), ("b", "bool")]), ((".P", "E.P"), [(None, "u64"), (None, "u64")])],
    "R": [(("R", "g.R"), [("a", "u64"), ("b", "bool")])],
    "Option<u64>": [((".None", "Option.None"), []), ((".Some", "Option.Some"), [(None, "u64")])],
    "Option<E>": [((".None", "Option.None"), []), ((".Some", "Option.Some"), [(None, "E")])],
    "(u64, bool)": [(("",), [(None, "u64"), (None, "bool")])],
    "(E, Option<u64>)": [(("",), [(None, "E"), (None, "Option<u64>")])],
    "(R, bool)": [(("",), [(None, "R"), (None, "bool")])],
    "errors": [(("Io", "g.Io"), [("code", "u64")]), (("Net.Down", "g.Net.Down"), []), (("Net.Slow",), [("ms", "u64")])],
}


def values(kind):
    if kind == "u64":
        return list(NUMBERS)
    return [(i, v) for i, (_, fields) in enumerate(TYPES[kind]) for v in itertools.product(*(values(t) for _, t in fields))]


def pattern(r, kind, depth=2, top=True):
    """The text of a random pattern and a test for the values it matches."""
    dice = r.random()
    if dice < (0.1 if top else 0.4):
        return "_", lambda v: True
    if dice < 0.5 and depth:
        alts = [pattern(r, kind, depth - 1, top) for _ in range(r.choice((2, 2, 3)))]
        text = " | ".join(t for t, _ in alts)
        return text if top else f"({text})", lambda v: any(m(v) for _, m in alts)
    if kind == "u64":
        text = r.choice(("0", "1", "2", "1", "2", "10", "MAX"))
        return text, lambda v: v == ("10" if text == "MAX" else text)
    i, (names, fields) = r.choice(list(enumerate(TYPES[kind])))
    parts = [(name, *pattern(r, t, depth - 1, False)) for name, t in fields]
    if not fields:
        text = r.choice(names)
    elif names[0] == ".Some" and r.random() < 0.5:
        text = f"{r.choice(names)} {{ value: {parts[0][1]} }}"
    elif fields[0][0]:
        text = f"{r.choice(names)} {{ {', '.join(f'{name}: {t}' for name, t, _ in parts)} }}"
    elif names[0] == ".P" and parts[1][1] == "_":
        text = f"{r.choice(names)}({parts[0][1]})"
    else:
        text = f"{r.choice(names)}({', '.join(t for _, t, _ in parts)})"
    return text, lambda v: v[0] == i and all(m(x) for (_, _, m), x in zip(parts, v[1]))


def function(r, name):
    """The text of a function and its true score: the cyclomatic number of the graph its values take."""
    kind = r.choice(["u64", *TYPES, "errors"])
    everything = values(kind)
    left, arms = set(range(len(everything))), []
    while left:
        text, matches = pattern(r, kind) if len(arms) < 7 else ("_", lambda v: True)
        took = {i for i in left if matches(everything[i])}
        guard = len(arms) < 7 and r.random() < 0.5
        if took:
            arms.append((text, {i for i, v in enumerate(everything) if matches(v)}, guard))
            left -= set() if guard else took
    edges = set()
    for i in range(len(everything)):
        at = "top"
        for k, (_, took, guard) in enumerate(arms):
            if i in took:
                edges.add((at, k))
                at = k
                if not guard:
                    break
    fails = kind == "errors"
    score = 1 + fails + len(edges) - len({at for at, _ in edges}) + sum(guard for _, _, guard in arms)
    body = "\n".join(f"    {text}{' if g' if guard else ''} => {k}" for k, (text, _, guard) in enumerate(arms))
    head = f"fn {name}({'n: u64' if fails else f'v: {kind}'}, g: bool) -> u64 {{ {'f(n) catch' if fails else 'match v'} {{"
    return f"{head}\n{body}\n}} }}", score, any(guard for _, _, guard in arms)


def main():
    clot, count, r = sys.argv[1], int(sys.argv[2]), random.Random(int(sys.argv[3]))
    texts, truth = [], {}
    while len(texts) < count:
        text, score, guarded = function(r, f"t{len(texts)}")
        if guarded:
            truth[f"g.t{len(texts)}"] = score
            texts.append(text)
    with tempfile.TemporaryDirectory() as root:
        os.mkdir(f"{root}/src")
        open(f"{root}/package.blood", "w").write('Package { name: "g", src: "src" }\n')
        open(f"{root}/src/g.blood", "w").write(HEAD + "\n".join(texts) + "\n")
        said = subprocess.run(["blood", "check", "--all-errors", "--json"], cwd=root, capture_output=True, text=True).stdout
        refused = [re.search(r"\((?:g:)?(g\.t\d+)", d) for d in json.loads(said)["diagnostics"]]
        assert all(refused), said
        refused = {m[1] for m in refused}
        functions = json.loads(subprocess.run([clot, "--json", root], capture_output=True, text=True, check=True).stdout)["functions"]
        accepted = [f for f in functions if f["name"] in truth and f["name"] not in refused]
        differ = oracle.recount((f"{root}/src/g.blood", accepted))
    print("\n".join(differ + [f"{len(accepted)} of {count} accepted by blood, {len(differ)} disagreements with the oracle"]))
    for gap, n in sorted(collections.Counter(f["complexity"] - truth[f["name"]] for f in accepted).items()):
        print(f"{gap:+} from the truth: {n}")
    return bool(differ)


if __name__ == "__main__":
    sys.exit(main())
