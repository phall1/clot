#!/usr/bin/env python3
"""Checks clot against the control-flow graphs the Blood checker builds. `cfg.py REPORT.json DUMP.. N`

Each DUMP comes from a compiler with `cfg-dump.patch` applied: one line per checked definition, holding
every graph the checker made for it. Its cyclomatic number is 1 plus, for each decision, its ways
out beyond the first. Clot must give the same number for each of five kinds of choice, which `CLOT_CLASS`
lists, and not only in sum. The checker's graph is not one-to-one with the source, so these steps
undo what it adds. None looks at the source or at what clot said.

1. `a || b` and `x is P` put a constant in a temporary and branch on it again. That edge goes
   straight to the side the constant picks. When the value is kept, writing 1 and writing 0 are one
   way out: `x is P` chooses no more than `x == y` does.
2. Blocks that test one source expression, such as the tree one `match` compiles to, are one
   decision with as many ways out as the blocks it hands control to. When the checker copies an arm
   or a guard, for each part of `A | B` or each error type, the copies lead to one place in the source.
   Testing a value again after a guard failed is another decision.
3. An empty block that stops the program is not a way out: it is where an `assert` fails, or a case
   the checker proved cannot happen. `let assert` is an assertion too.
4. Cleanup that the checker copies onto every exit is written once, so it counts once.
5. A call works or fails. Which error it was is the `catch`'s to ask, so a `try` has as many ways out
   as there are arms its failures reach.
6. Branches nobody wrote are not counted: those of a contract, of cleanup, of waiting at the end of a
   `scope`, inside an inlined callee, and of the loop behind `[..$parts]` in a quote. A `provide` that
   can fail to start is counted apart.
"""
import collections, json, re, sys

BLOCK = re.compile(r"(\w)(\d*)\(([\d ]*);([^#]*)#(\d+);(\d*);([\d ]*);([^)]*)\)")


TRUTHS = {"logic", "is", "cmp"}  # `&&`, `||`, `is` and `<` on text: a value that is true or false, built by branching

# No choice of the body's: an assertion stops the program, a contract speaks about the call, and
# `provide`, `let` and a block branch only to clean up, and `[..$parts]` in a quote is a loop nobody
# wrote. `catches` answers for `try`.
NO_CHOICE = {"scope", "fork", "letassert", "contract", "try", "provide", "spread"}
GIVES_VALUE = {"match", "for", "dflt", "try", "provide", "if"}
# What a choice is, by the expression it is made at; anything else that branches is a "test".
CLASS = {"match": "arm", "try": "arm", "for": "for", "letelse": "else", "q": "failure", "dflt": "failure", "try1": "failure"}
CLOT_CLASS = {
    **dict.fromkeys(("Arm", "Catch"), "arm"), "For": "for", "LetElse": "else",
    **dict.fromkeys(("Propagate", "Try", "Default", "Caught"), "failure"),
    **dict.fromkeys(("If", "While", "Filter", "Guard", "And", "Or"), "test"),
}
# Each of these expands to scheduler calls the compiler writes, which no source rule speaks for.
RUNTIME = ("all", "race", "timeout")


class Block:
    def __init__(self, kinds, kind, site, _params, facts, real, cond, targets, _):
        self.kind, self.site, self.real, self.cond = kind, site, int(real), cond
        self.targets = [int(t) for t in targets.split()]
        self.facts = [f.split("=") for f in facts.split(",") if f]
        self.source = kinds.get(site)
        self.forwards = kind == "g" and self.real == 0
        self.binds = self.forwards and all(name[0] != "T" for name, _ in self.facts)
        given = dict(self.facts)
        self.copies = {name for name, fact in self.facts if name[0] == "T" and given.get(fact.rstrip("t"), "")[:1] == "T"}
        tested = given.get(cond, "")
        tested = given.get(tested[1:], "") if tested[:1] == "!" else tested
        self.literal = any(name == cond and fact.isdigit() for name, fact in self.facts)  # `while true`
        self.tests_value = self.source in GIVES_VALUE and tested[:1] == "T"
        self.stops = kind in "tu" and self.real == 0 and not self.facts

    def run(self, known):
        """The constants held after this block, by temporary, given those before it."""
        known = dict(known)
        for name, fact in self.facts:
            if name[0] in "LP" or fact[0] in "LP" or name in self.copies:
                # A place the source wrote and tests again, or a value one arm of several gives, is
                # tested by a second decision.
                known[name] = None
            elif fact.startswith("!"):
                known[name] = {"0": "1", "1": "0"}.get(known.get(fact[1:]))
            else:
                known[name] = fact if fact.isdigit() else known.get(fact.rstrip("t"))
        return known


def thread(blocks, source, edge):
    """Where an edge ends up once the branches a `&&` or `||` settles for it are taken."""
    at = first = blocks[source].targets[edge]
    known, logic, seen = {}, False, set()
    while at not in seen:
        seen.add(at)
        b = blocks[at]
        if b.source in TRUTHS and b.forwards and not b.binds:
            logic = True
        known = b.run(known)
        asserts = any(blocks[t].stops for t in b.targets)
        if logic and b.kind == "b" and not (b.tests_value or b.literal or asserts) and known.get(b.cond) is not None:
            first = at = b.targets[known[b.cond] == "0"]
        elif b.forwards:
            at = b.targets[0]
        else:
            break
    return first


def settle(blocks, at):
    """A way out of a `&&` or `||` kept as a value: both writes of its constant are its own."""
    b = blocks[at]
    while b.forwards and not b.facts and b.targets[0] != at:
        at, b = b.targets[0], blocks[b.targets[0]]
    return ("value", b.site, b.targets[0]) if b.source in TRUTHS and b.forwards and b.facts else None


def catches(blocks, live, under):
    """The arms each `try` can hand a failure to, less one, by where each arm's code begins. The
    checker knows some failures' types and sends them straight to their arm, or copies an arm for
    each type; written down, they all meet at the `catch`. `under` is the `try` around each call."""
    arms = collections.defaultdict(set)
    after_guard, todo = set(), [t for b in blocks if b.kind == "b" and (b.source != "try" or b.tests_value) for t in b.targets]
    while todo:
        b = todo.pop()
        if b not in after_guard:
            after_guard.add(b)
            todo += [t for t in blocks[b].targets if blocks[b].binds and blocks[t].binds and blocks[t].site == blocks[b].site]
    here = {blocks[b].site for b in live if blocks[b].source == "try"}
    for i in live - after_guard:
        b = blocks[i]
        if b.source == "try" and (b.kind == "s" or b.binds):
            arms[b.site] |= {blocks[t].site for t in b.targets if blocks[t].site != b.site}
        elif b.kind == "f" and under.get(b.site) in here:
            for t in b.targets[1:]:
                while blocks[t].binds and blocks[t].site != under[b.site]:
                    t = blocks[t].targets[0]
                if blocks[t].site not in (b.site, under[b.site]):
                    arms[under[b.site]].add(blocks[t].site)
        elif b.kind == "x" and b.site in here:  # `_ => ?`, wherever the cleanup before it leads
            arms[b.site].add("?")
    return {site: len(ways) - 1 for site, ways in arms.items()}


def decisions(blocks, under, guards, stubs):
    """Ways out beyond the first of each source expression, by expression id. `stubs` are where an
    inlined closure leaves to; the edges into them are the closure's."""
    ways_from = [list(dict.fromkeys(thread(blocks, i, e) for e in range(len(b.targets)))) for i, b in enumerate(blocks)]
    live, todo = set(), [0] + [s for s in stubs if s < len(blocks)]
    while todo:
        b = todo.pop()
        if b not in live:
            live.add(b)
            todo += ways_from[b]
    out = collections.Counter({("arm", site): n for site, n in catches(blocks, live, under).items()})
    inner, matches, tests, enters = set(), collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(list)
    for i, b in enumerate(blocks):
        for t in b.targets:
            enters[t].append(i)
    for b in sorted(live):
        if blocks[b].kind == "f":  # it worked or it failed; which failure it was is the catch's to ask
            out["failure", blocks[b].site] = int(blocks[b].source != "provide")  # `hidden` counts layers that fail to start
            continue
        cleans_up = blocks[b].source in NO_CHOICE and not blocks[b].tests_value
        if blocks[b].source == "provide" and any(blocks[t].site != blocks[b].site for t in ways_from[b]):
            cleans_up = False  # `if provide { L } { f() }` branches on what its body gives
        if len(ways_from[b]) < 2 or b in inner or cleans_up:
            continue
        ways, seen, todo = set(), {b}, list(ways_from[b])
        while todo:
            at = todo.pop()
            if at == b:
                ways.add(b)
            if at in seen:
                continue
            seen.add(at)
            here = blocks[at]
            if here.stops:
                continue
            picks = here.source == "match" and here.kind in "bsg"
            if here.site == blocks[b].site and (picks or (here.real == 0 or here.source == "cmp") and (here.kind in "bs" or here.binds)):
                if here.kind != "g":
                    inner.add(at)
                todo += ways_from[at]
            elif here.site == blocks[b].site and (here.source == "call" or here.kind == "x"):
                # Inside an `@inline` callee, whose choices are its own, or raising what a closure's
                # caller will ask for by type.
                ways.add("same place")
            else:
                ways.add(settle(blocks, at) or at)
        # `if match a { .. } { .. }` chooses twice at the `match`: which value, then what to do with it.
        # A two-way branch at a `?` or `??` is on the value it gives: `if f()? {`.
        on_value = blocks[b].tests_value or CLASS.get(blocks[b].source) == "failure" and blocks[b].kind == "b"
        site = ("test" if on_value else CLASS.get(blocks[b].source, "test"), blocks[b].site + "'" * blocks[b].tests_value)
        landed = {lands(blocks, w, blocks[b].site) for w in ways}
        matches[site].append(landed)
        if blocks[b].source == "match":
            tests[site].add((came_from(blocks, enters, guards, b), frozenset(landed)))
        if blocks[b].source != "match":  # the checker copies arms and guards; `joined` sees through it
            out[site] = max(out[site], len(ways) - 1)
    after_copies = {}
    for site, choices in matches.items():
        more = (sum(len(ways) - 1 for _, ways in tests[site]) if site in tests else joined(choices)) - out[site]
        if more > 0:
            # A guard copied for `A | B` fails to a different arm from each copy. That is one choice,
            # however many conditions the guard has.
            after_copies[("arm", str(set.union(*choices) - set.intersection(*choices))) if out[site] else site] = more
    out.update(after_copies)
    return out


def came_from(blocks, enters, guards, at):
    """The guards whose failure leads to the test at `at`. A `match` tests its value again after a
    guard fails, which is a choice of its own, but once for each copy of the guard."""
    home = blocks[at].site
    out, seen, todo = set(), {at}, [at]
    while todo:
        for b in enters[todo.pop()]:
            if (home, blocks[b].site) in guards:
                out.add(blocks[b].site)
            elif blocks[b].site == home and b not in seen:
                seen.add(b)
                todo.append(b)
    return frozenset(out)


def lands(blocks, way, site):
    """The source expression a way out leads to, past the blocks where the `match` at `site` binds names."""
    while isinstance(way, int) and blocks[way].kind == "g" and blocks[way].source == "match" and (blocks[way].binds or blocks[way].site == site):
        way = blocks[way].targets[0]
    if isinstance(way, int):
        return blocks[way].site
    # A `&&` kept as a value in cleanup is copied with it, and each copy goes on to its own block.
    return way if way == "same place" or blocks[way[2]].source == "match" else (*way[:2], blocks[way[2]].site)


def joined(choices):
    """How many choices a `match` makes. The checker may test its value again after a guard fails,
    and copies code for each part of `A | B`, so ways out are told apart by where they lead, and two
    tests that share one are parts of one choice."""
    groups = []
    for ways in choices:
        ways = set(ways)
        for g in [g for g in groups if g & ways]:
            groups.remove(g)
            ways |= g
        groups.append(ways)
    return sum(len(g) - 1 for g in groups)


def hidden(blocks):
    """The `provide`s with a layer that can fail to start: a way out that the body does not show."""
    return len({b.site for b in blocks if b.kind == "f" and b.source == "provide"})


def graphs(text, kinds):
    for stubs, body in re.findall(r"G<([\d ]*)>\[(.*?)\]", text):
        if body:
            yield [Block(kinds, *m) for m in BLOCK.findall(body)], [int(s) for s in stubs.split()]


def dumped(paths):
    """Each checked definition of the dumps once: its file, name, expression kinds and graphs."""
    seen = set()
    for line in (line for path in paths for line in open(path, errors="replace")):
        at = line.find("CXD\t")
        if at < 0 or line[at + 4] == "-" or line[-1] != "\n":  # a type or a constant has no body
            continue
        _, file, name, kinds, text = line[at:].split("\t", 4)
        if (file, name) not in seen:
            seen.add((file, name))
            yield file, name, kinds, text


def slugs(owner):
    """What the checker may call the `impl` clot calls `a.b.Trait_for_Type<T>`: the namespace ends at
    some dot, and the type arguments are spelled or left out."""
    trait, target = owner.split("_for_")
    for text in (target, re.sub(r"<.*>", "", target)):
        words = trait.split(".")
        for home in range(len(words)):
            parts = [["_".join(w for w in p.split(".") if w != "std") for p in re.findall(r"[\w.]+", side)] for side in (".".join(words[home:]), text)]
            yield ".".join([*words[:home], "_for_".join("_".join(p) for p in parts)])


def main():
    alone = {(file, name) for file, name, _, _ in dumped(sys.argv[2:-1])}
    functions = collections.defaultdict(list)
    for f in json.load(open(sys.argv[1]))["functions"]:
        name = f["name"]
        assert f["complexity"] == len(f["decisions"]) + 1, name
        if (f["file"], name) not in alone:  # the checker answers for a whole `impl` or `layer` at once
            name = name.rsplit(".", 1)[0]
            if "_for_" in name:
                name = next((n for n in slugs(name) if (f["file"], n) in alone), name)
        elif functions[f["file"], name] and (f["file"], name.rsplit(".", 1)[0]) in alone:
            # A layer's method and a function may share a name; the layer comes first.
            functions[f["file"], name.rsplit(".", 1)[0]].append(functions[f["file"], name].pop())
        functions[f["file"], name].append(f)
    skipped, layers, equal, compared = collections.defaultdict(list), 0, 0, 0
    differ = []
    for file, name, nodes, text in dumped(sys.argv[2:-1]):
        kinds, under, guards = {}, {}, set()
        for kind, site in (n.split("#") for n in nodes.split()):
            if kind.startswith("under"):
                under[site] = kind[5:]
            elif kind.startswith("guard"):
                guards.add((kind[5:], site))
            else:
                kinds[site] = kind
        hits = functions.pop((file, name), None)
        said = collections.Counter(d["choice"].split(".")[1] for f in hits or () for d in f["decisions"])
        why = "no function of that name in the source" if not hits else next((k for k in RUNTIME if k in kinds.values()), None)
        if why:
            skipped[why].append((sum(said.values()), file, name))
            continue
        found = [decisions(blocks, under, guards, stubs) for blocks, stubs in graphs(text, kinds)]
        layers += sum(hidden(blocks) for blocks, _ in graphs(text, kinds))
        # A closure in a `defer` is copied with it, whole graph and all.
        sites = {site: max(d[site] for d in found) for site in set().union(*found)}
        said, got = collections.Counter(), collections.Counter()
        for f in hits:
            for d in f["decisions"]:
                said[CLOT_CLASS.get(d["choice"].split(".")[1], "runtime")] += 1
        for (kind, _), n in sites.items():
            got[kind] += n
        if +said == +got:
            equal, compared = equal + 1, compared + sum(got.values())
        else:
            gap = {k: got[k] - said[k] for k in said | got if got[k] != said[k]}
            differ.append((len(text), file, name, gap))
    print(f"{equal} definitions with {compared} choices equal, {len(differ)} differ")
    print(f"{layers} `provide`s hold a layer that can fail to start, which no score shows")
    for why, rows in sorted(skipped.items()):
        print(f"{len(rows)} definitions with {sum(r[0] for r in rows)} choices skipped: {why}")
    unseen = [f for left in functions.values() for f in left]
    print(f"{len(unseen)} functions with {sum(len(f['decisions']) for f in unseen)} choices in the report and in no dump")
    for _, file, name, gap in sorted(differ, key=lambda r: r[0])[: int(sys.argv[-1])]:
        print(file, name, gap, sep="\t")


if __name__ == "__main__":
    main()
