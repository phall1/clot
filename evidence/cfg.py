#!/usr/bin/env python3
"""Checks clot against the control-flow graphs the Blood checker builds. `cfg.py REPORT.json DUMP`

DUMP comes from a compiler with `cfg-dump.patch` applied: one line per checked definition, holding
every graph the checker made for it. A graph's cyclomatic number is 1 plus, for each decision, its
ways out beyond the first. Reading decisions off the checker's blocks takes three steps, none of
which looks at the source:

1. A block that only forwards a constant into a branch on it (how `a || b` reaches an `if`) goes
   straight to the side that constant picks, so no test is counted twice.
2. Blocks that test one source expression, such as the tree one `match` compiles to, are one
   decision with as many ways out as the blocks it hands control to.
3. A way out that only traps is not a path: nothing in the program can follow it.
"""
import collections, json, re, sys

BLOCK = re.compile(r"(\w)(\d*)\(([\d ]*);([^#]*)#(\d+);(\d*);([\d ]*);([^)]*)\)")


class Block:
    def __init__(self, kind, site, _params, facts, real, cond, targets, _):
        self.kind, self.site, self.real, self.cond = kind, site, int(real), cond
        self.targets = [int(t) for t in targets.split()]
        self.facts = [f.split("=") for f in facts.split(",") if f]

    def run(self, known):
        """The constants held after this block, by temp, given those before it."""
        known = dict(known)
        for name, fact in self.facts:
            if name[0] == "L" or fact[0] == "L":
                known[name] = None  # a variable the source wrote and tests again is two decisions
            elif fact.startswith("!"):
                known[name] = {"0": "1", "1": "0"}.get(known.get(fact[1:]))
            else:
                known[name] = fact if fact.isdigit() else known.get(fact.rstrip("t"))
        return known


def thread(blocks, source, edge):
    """Where an edge ends up once branches on constants its source set are taken."""
    known = blocks[source].run({})
    at = first = blocks[source].targets[edge]
    seen = set()
    while at not in seen:
        seen.add(at)
        b = blocks[at]
        known = b.run(known)
        if b.kind == "b" and known.get(b.cond) is not None:
            first = at = b.targets[known[b.cond] == "0"]
        elif b.kind == "g" and b.real == 0:
            at = b.targets[0]  # it may forward a constant; if none is ever tested, stay at `first`
        else:
            break
    return first


def settle(blocks, at):
    """What a way out amounts to: itself, or the constant one expression settles on. `a && b` kept
    as a value branches on `b` only to write down 1 or 0; both writes are the `&&`'s."""
    first = at
    while blocks[at].kind == "g" and blocks[at].real == 0 and not blocks[at].facts:
        at = blocks[at].targets[0]
        if at == first:
            return first
    b = blocks[at]
    writes = b.kind == "g" and b.real == 0 and any(name[0] == "T" for name, _ in b.facts)
    return ("value", b.site, b.targets[0]) if writes else first


def decisions(blocks):
    """Ways out beyond the first of each source expression, by expression id."""
    ways_from = [list(dict.fromkeys(thread(blocks, i, e) for e in range(len(b.targets)))) for i, b in enumerate(blocks)]
    live, todo = set(), [0]
    while todo:
        b = todo.pop()
        if b not in live:
            live.add(b)
            todo += ways_from[b]
    out = collections.Counter()
    inner = set()
    for b in sorted(live):
        if len(ways_from[b]) < 2 or b in inner:
            continue
        ways, seen, todo = set(), {b}, list(ways_from[b])
        while todo:
            at = todo.pop()
            if at in seen:
                continue
            seen.add(at)
            here = blocks[at]
            if here.kind in "tu":
                continue
            if here.site == blocks[b].site and here.targets and (len(here.targets) > 1 or here.real == 0):
                inner.add(at)
                todo += ways_from[at]
            else:
                ways.add(settle(blocks, at))
        # Cleanup the checker copies onto each exit repeats its decisions; the source has them once.
        out[blocks[b].site] = max(out[blocks[b].site], len(ways) - 1)
    return out


def graphs(text):
    for body in re.findall(r"G\[(.*?)\]", text):
        yield [Block(*m) for m in BLOCK.findall(body)]


def main():
    functions = collections.defaultdict(list)
    for f in json.load(open(sys.argv[1]))["functions"]:
        functions[f["file"], f["name"].split('"')[1] if '"' in f["name"] else f["name"]].append(f)
    seen = set()
    results = collections.defaultdict(list)
    for line in open(sys.argv[2], errors="replace"):
        at = line.find("CXD\t")
        if at < 0:
            continue
        _, path, label, nodes, text = line[at:].rstrip("\n").split("\t", 4)
        if (path, label) in seen:
            continue
        seen.add((path, label))
        hits = functions.get((path, label), [])
        if len(hits) != 1:
            results["unmatched"].append((path, label))
            continue
        found = [decisions(g) for g in graphs(text)]
        got = 1 + sum(sum(d.values()) for d in found)
        results[got - hits[0]["complexity"]].append((path, label, hits[0]["complexity"], got, nodes, [dict(d) for d in found], text))
    print(", ".join(f"{k}: {len(v)}" for k, v in sorted(results.items(), key=lambda kv: -len(kv[1]))))
    for k, rows in results.items():
        if k != 0:
            for row in sorted(rows, key=lambda r: len(r[-1]))[: int(sys.argv[3]) if len(sys.argv) > 3 else 5]:
                print(k, *row, sep="\t")


if __name__ == "__main__":
    main()
