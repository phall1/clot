#!/usr/bin/env python3
"""A second count of Blood's decisions that shares nothing with clot: no parser, no tree, no Blood.

It lexes a function's bytes, matches brackets, and counts tokens. `oracle.py REPORT.json ROOT`
recounts every function in a `clot --json` report and prints each disagreement.
"""
import collections, itertools, json, multiprocessing, re, sys

WORD = re.compile(rb"r#[A-Za-z_]\w*|[A-Za-z_]\w*")
RAW = re.compile(rb'r(#*)"')
NUMBER = re.compile(rb"\d\w*(?:\.\d\w*)?(?:(?<=[eE])[+-]\d\w*)?")
MARKS = (b"&&", b"||", b"??", b"=>", b"->", b"..", b"==", b"!=", b"<=", b">=")
OPEN = {b"(": b")", b"[": b"]", b"{": b"}"}


def quoted(src, i, out):
    """Skip the string at `i`, lexing every `${..}` hole into `out`. Returns the byte after it."""
    fence = b'"""' if src.startswith(b'"""', i) else src[i : i + 1]
    i += len(fence)
    while not src.startswith(fence, i):
        if src[i] == 0x5C:
            i += 2
        elif src.startswith(b"$$", i):
            i += 2
        elif src.startswith(b"${", i) and fence != b"'":
            out.append((b"(", i))
            i = lex(src, i + 2, out, hole=True)
            out.append((b")", i))
            i += 1
        else:
            i += 1
    return i + len(fence)


def lex(src, i, out, hole=False, end=None):
    """Append (token, offset) from `i` to `end`, or to the `}` that closes a string hole."""
    depth = 0
    end = len(src) if end is None else end
    while i < end:
        c = src[i : i + 1]
        if c.isspace():
            i += 1
        elif src.startswith(b"//", i):
            i = src.index(b"\n", i) if b"\n" in src[i:end] else end
        elif c in b"\"'":
            out.append((b'"', i))
            i = quoted(src, i, out)
        elif c in b"bc" and src[i + 1 : i + 2] == b'"':
            out.append((b'"', i))
            i += 2
            while src[i] != 0x22:
                i += 2 if src[i] == 0x5C else 1
            i += 1
        elif RAW.match(src, i):
            m = RAW.match(src, i)
            out.append((b'"', i))
            i = src.index(b'"' + m[1], m.end()) + 1 + len(m[1])
        elif WORD.match(src, i):
            m = WORD.match(src, i)
            out.append((m[0], i))
            i = m.end()
        elif NUMBER.match(src, i) and c.isdigit():
            m = NUMBER.match(src, i)
            out.append((b"0", i))
            i = m.end()
        else:
            t = next((m for m in MARKS if src.startswith(m, i)), c)
            if hole and t == b"}" and depth == 0:
                return i
            depth += (t in (b"{", b"(", b"[")) - (t in (b"}", b")", b"]"))
            out.append((t, i))
            i += len(t)
    return i


def is_operand_end(t):
    """Whether a value can end at `t`, so what follows is an operator and not a prefix."""
    if t in (b")", b"]", b"}", b'"', b"0", b"?"):
        return True
    return bool(WORD.fullmatch(t)) and t not in KEYWORDS


def is_prefix(t):
    """Whether a value can start at `t`, so the word before it is an operator and not a name."""
    return t == b"(" or t in (b'"', b"0", b".") or bool(WORD.fullmatch(t)) and t not in (b"is",)


BLOCKS = {b"if", b"else", b"while", b"for", b"match", b"catch"}
KEYWORDS = {b"if", b"while", b"match", b"return", b"break", b"in", b"else", b"fail", b"assert", b"move", b"mut", b"let", b"is"}


def count(tokens, src=b""):
    """Decisions by kind, from bracket structure alone."""
    n = collections.Counter()
    texts = [t for t, _ in tokens]
    arms = collections.defaultdict(list)  # each `=>`, by the `{` its match opens
    for kind, weight, _, i, home in walk(texts):
        n[kind] += weight
        if kind == "=>" and weight:
            arms[home].append(i)
    for home, found in arms.items():
        n["=>"] -= free_arms(texts, [at for _, at in tokens], src, found, home[0] == b"catch")
    return n


def free_arms(texts, at, src, arrows, catch):
    """How many fewer choices the arms make than one for each before the last. Runs every value the
    patterns can tell apart from the top, and from below each guard, to the next arm that matches it."""
    arms = []
    for arrow in arrows:
        start, guard = arrow, None
        while True:  # back to the `{`, `,` or new line the arm begins after
            start -= 1
            if texts[start] in (b")", b"]", b"}"):
                depth = 1
                while depth:
                    start -= 1
                    depth += (texts[start] in (b")", b"]", b"}")) - (texts[start] in OPEN)
            if texts[start] == b"if":
                guard = start
            joins = (b"|", b"||", b"&&", b"if", b"(")
            fresh = b"\n" in src[at[start - 1] : at[start]] and texts[start - 1] not in joins and texts[start] not in joins[:4]
            if fresh or texts[start - 1] in (b",", b"{"):
                break
        words = [src[at[k] : at[k + 1]].strip() if texts[k] in (b'"', b"0") else texts[k] for k in range(start, guard or arrow)]
        alts, _ = pattern(words, 0)
        arms.append((alts, guard))
    # In a `catch`, a struct names one error among several. Every value has an arm without a guard.
    ways = collections.defaultdict(set)
    for v in values([a for alts, _ in arms for a in alts], catch):
        takers = [i for i, (alts, _) in enumerate(arms) if fits(alts, v, catch)]
        sure = next((n for n, i in enumerate(takers) if not arms[i][1]), None)
        if sure is not None:
            for before, i in zip([None, *takers], takers[: sure + 1]):
                ways[before].add(i)
    return len(arms) - 1 - sum(len(w) - 1 for w in ways.values())


SOLE = "the only field"  # of a variant that one pattern gives a position in and another a name


def pattern(t, i):
    """The alternatives at `t[i:]`: ("any",), ("is", word) or (word, {field: alternatives})."""
    alts = []
    while True:
        head = b""
        while i < len(t) and t[i] not in (b"(", b"{", b"|", b",", b")", b"}"):
            head += t[i]
            i += 1
        name = re.fullmatch(rb"[a-z_]\w*", head)
        if i < len(t) and t[i] in (b"(", b"{"):
            close, fields, n = OPEN[t[i]], {}, 0
            i += 1
            while t[i] != close:
                if t[i] == b",":
                    i += 1
                elif t[i : i + 2] == [b"..", close]:
                    i += 1
                elif close == b"}" and t[i + 1] == b":":
                    key = t[i]
                    fields[key], i = pattern(t, i + 2)
                elif close == b"}":
                    fields[t[i]], i = [("any",)], i + 1
                else:
                    fields[n], i = pattern(t, i)
                    n += 1
            i += 1
            if head == b"" and len(fields) == 1 and t[i - 2] != b",":
                alts += fields[0]  # `(A | B)` is no tuple
            else:
                alts.append((head, fields or {b"": [("any",)]}))  # `Late {}` names a struct, `LATE` a constant
        elif name and head not in (b"true", b"false"):
            alts.append(("any",))
        else:
            alts.append((head, {}))
        if i < len(t) and t[i] == b"|":
            i += 1
        else:
            return alts, i


def is_struct(alt):
    """Whether every value has the shape of `alt`: a tuple, or `Name { .. }` that is no variant by its spelling."""
    head, fields = alt
    owner = head.rpartition(b".")[0].rpartition(b".")[2]
    return head == b"" or bool(fields) and 0 not in fields and (b"." not in head or owner[:1].islower())


def one_name(x, y):
    """Whether two heads are one word, or `.Io` and `E.Io`."""
    return x == y or x[:1] != b'"' and any(p.endswith(b"." + q.removeprefix(b".")) for p, q in ((x, y), (y, x)))


def values(alts, others=False):
    """A value for every way to match or fail each part of `alts`; `None` is one that fits no shape among them."""
    shapes = []
    for alt in alts:
        if alt != ("any",) and (others or not is_total(alt)):
            like = next((s for s in shapes if one_name(s[0][0], alt[0])), None)
            shapes.remove(like) if like else None
            shapes.append([*(like or []), alt])
    out = [None] if others or not any(is_struct(alt) for s in shapes for alt in s) else []
    for shape in shapes:
        keys = sorted({k for _, fields in shape for k in fields}, key=str)
        if len({type(k) for k in keys}) == 2:
            keys = [SOLE]
        parts = [values([a for _, fields in shape for f, inner in fields.items() if k in (SOLE, f) for a in inner]) for k in keys]
        out += [(shape[0][0], dict(zip(keys, chosen))) for chosen in itertools.product(*parts)]
    return out


def is_total(alt):
    """Whether `alt` matches every value: `_`, or the one shape there is with nothing asked of its parts."""
    return alt == ("any",) or is_struct(alt) and all(any(map(is_total, inner)) for inner in alt[1].values())


def fits(alts, value, others=False):
    return any(
        alt == ("any",)
        or not others
        and is_total(alt)
        or value is not None
        and one_name(alt[0], value[0])
        and all(fits(inner, value[1][SOLE if SOLE in value[1] else k]) for k, inner in alt[1].items())
        for alt in alts
    )


def walk(texts):
    """Yield (kind, weight, blocks open around it, index, the bracket it sits in) for each token that bears on control flow."""
    stack = []  # (closer, owner, index): what opened each bracket still open
    pending = []  # (depth, word): block heads whose `{` has not come yet
    closed = b""  # owner of the bracket that closed last
    template = [0]  # quotes open here; a splice runs outside the template around it
    for i, t in enumerate(texts):
        prev = texts[i - 1] if i else b""
        after = texts[i + 1] if i + 1 < len(texts) else b""
        live = template[-1] == 0
        home = stack[-1][1:] if stack else (b"", -1)
        nesting = sum(owner in BLOCKS for _, owner, _ in stack)
        if t in OPEN:
            owner = b""
            if t == b"{" and pending and pending[-1][0] == len(stack):
                # `if P { a: 1 } is P { .. } && ok {`: a brace that more of the condition follows is a value.
                owner = pending[-1][1] if is_head_brace(texts, i, pending[-1][1]) else b""
                if owner:
                    pending.pop()
            if t == b"(" and prev == b"$" and template[-1]:
                owner = b"splice"
                template.append(0)
            if owner == b"quote":
                template.append(template[-1] + 1)
            stack.append((OPEN[t], owner, i))
        elif t in (b")", b"]", b"}"):
            want, closed, _ = stack.pop()
            assert want == t, (want, t, i)
            if closed in (b"splice", b"quote"):
                template.pop()
        elif prev == b"." and WORD.fullmatch(t):
            continue
        elif t in (b"if", b"while", b"for", b"match", b"quote", b"try", b"catch", b"else"):
            header = pending and pending[-1][0] == len(stack)
            if t == b"try" and after != b"{" and is_prefix(after):
                yield "try", live, nesting, i, home
            if t in (b"try", b"catch", b"quote") and after != b"{" or t == b"quote" and header:
                continue  # an ordinary name, as in `while b != quote {`
            guard = t == b"if" and stack and stack[-1][1] in (b"match", b"catch") and is_arm_guard(texts, i)
            comprehension = t in (b"if", b"for") and stack and stack[-1][0] == b"]" and is_operand_end(prev)
            if t == b"else":
                chained = prev == b"}" and closed in (b"if", b"for")
                yield ("block", 0, nesting, i, home) if chained else ("else", live, nesting, i, home)
                if after == b"if":
                    continue
            elif t in (b"if", b"while", b"for"):
                yield "elif" if prev == b"else" else t.decode(), live, nesting, i, home
            elif t == b"catch" and closed != b"try" and prev != b"?":
                yield "?", live, nesting, i, home  # `f() catch { .. }` fails without a `?`
            if t in (b"match", b"catch"):
                yield t.decode(), -live, nesting, i, home  # its last arm is free
            if not guard and not comprehension:
                pending.append((len(stack), t))
        elif t == b"with_timeout" and after == b"(":
            yield "timeout", live, nesting, i, home
        elif t in (b"race", b"race_ok") and after == b"{" and prev not in (b"match", b"if", b"while", b"in"):
            pending.append((len(stack), b"race"))
        elif t == b"," and stack and stack[-1][1] == b"race" and after != b"}":
            yield "race", live, nesting, i, home
        elif t == b"=>" and stack and stack[-1][1] in (b"match", b"catch"):
            yield "=>", live, nesting, i, home
        elif t in (b"&&", b"??"):
            yield t.decode(), live, nesting, i, home
        elif t == b"||" and is_operand_end(prev):
            yield "||", live, nesting, i, home
        elif t == b"?" and is_operand_end(prev):
            yield "?", live, nesting, i, home


def is_head_brace(texts, i, word):
    """Whether the `{` at `i` opens the block `word` waits for, not a value inside its header."""
    depth = 0
    arrow = False
    for j in range(i, len(texts)):
        t = texts[j]
        arrow |= depth == 1 and (t == b"=>" or t == b".." and texts[j + 1] == b"$")
        depth += (t in OPEN) - (t in (b")", b"]", b"}"))
        if depth == 0:
            break
    if word in (b"match", b"catch"):
        return arrow
    return word not in (b"if", b"while", b"for") or j + 1 == len(texts) or texts[j + 1] not in (b"is", b"{", b"&&", b"||", b"|")


def is_arm_guard(texts, i):
    """An `if` is a guard when a pattern, not `=>` or a separator, comes before it: scan back."""
    depth = 0
    for j in range(i - 1, -1, -1):
        t = texts[j]
        depth += (t in (b")", b"]", b"}")) - (t in OPEN)
        if depth < 0:
            return True
        if depth == 0 and t == b"=>":
            return False
        if depth == 0 and t == b",":
            return True
    return True


def recount(job):
    """Each function of one file whose count here differs from the report's."""
    path, functions = job
    src = open(path, "rb").read()
    out = []
    for f in functions:
        tokens = []
        lex(src, f["body"][0], tokens, end=f["body"][1])
        n = count(tokens, src)
        if sum(n.values()) + 1 != f["complexity"]:
            out.append(f"{f['file']}:{f['line']} {f['name']}: clot {f['complexity']}, oracle {sum(n.values()) + 1} {dict(collections.Counter(d['choice'][7:] for d in f['decisions']))} {dict(n)}")
    return out


def main():
    files = collections.defaultdict(list)
    functions = json.load(open(sys.argv[1]))["functions"]
    for f in functions:
        files[f"{sys.argv[2]}/{f['file']}"].append(f)
    with multiprocessing.Pool() as pool:
        bad = [line for lines in pool.imap(recount, files.items()) for line in lines]
    print("\n".join(bad + [f"{len(functions)} functions, {len(bad)} disagreements"]))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
