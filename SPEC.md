# Complexity of a Blood function

This document defines the number `clot` prints, precisely enough to write another tool that prints
the same one. It speaks about the parser at commit `25aacbd1` (upstream `dev`, 2026-12-25). The
rules are the same ones checked against Blood v0.0.22; that commit is the language this tool parses.

## The definition

The complexity of a function is **1, plus one for each way control can go besides the first, at
every point where the body chooses**.

That is McCabe's cyclomatic number. In a control-flow graph with `E` edges, `N` nodes and one exit
that every node reaches, the number is `E - N + 2`. Every node but the exit has at least one way
out, so `E - N + 1` is the sum of (ways out - 1) over those nodes, and the number is 1 plus that sum.
Only nodes that choose add to it, so it can be read off the source, one choice at a time. Here "ways
out" is counted at the exit from each choice the source writes, not at each jump the compiler emits.

Three things are not ways out:

- **Stopping the program.** A failed `assert`, a failed `requires`, an index out of range, an
  overflow or a broken `type Percent = u64 where self <= 100` ends the program. No caller sees it
  and no test can go past it.
- **Cleanup.** A `defer` or a drop runs on every exit. The compiler copies it; the source has it once.
- **Which error it was.** A call with `fails { A, B }` either works or fails. The `catch` asks which.

## What counts

"The first" is the way that is left when every other has been turned down: the last arm, the code
after an `if`, the value of a call that worked.

Everything written in the body counts, even where control never gets: after a `return` or an `assert
false`, or under `if false`.

| Source | Adds | Token | Name in JSON |
|---|---|---|---|
| `if`, and each `else if` | 1 | `if` | `Choice.If` |
| `while` | 1 | `while` | `Choice.While` |
| `for`, as a statement or in `[x for x in xs]` | 1 | `for` | `Choice.For` |
| the `if` of a comprehension | 1 | `if` | `Choice.Filter` |
| `match` | 1 for each arm before the last, or [as guards allow](#arms-behind-a-guard) | the arm's pattern | `Choice.Arm` |
| a guard, `pattern if condition =>`, in `match` or `catch` | 1 | `if` | `Choice.Guard` |
| `let pattern = value else { .. }` | 1 | `else` | `Choice.LetElse` |
| `a && b` | 1 | `&&` | `Choice.And` |
| `a \|\| b` | 1 | `\|\|` | `Choice.Or` |
| `a ?? b` | 1 | `??` | `Choice.Default` |
| `f()?` | 1 | `?` | `Choice.Propagate` |
| `f() catch { .. }`, with no `?` | 1 for the call, then its arms | the call | `Choice.Caught` |
| `try f()`, on anything but a block | 1 | `try` | `Choice.Try` |
| `try { .. } catch { .. }` | as for `match`. A last `_ => ?` is an arm | the arm's pattern | `Choice.Catch` |
| `with_timeout(d) { .. }` | 1 | `with_timeout` | `Choice.Timeout` |
| `race { a, b, .. }`, `race_ok { .. }` | 1 for each arm after the first | the arm | `Choice.Racer` |

`f()? catch { .. }` is the same program as `f() catch { .. }`: its `?` is the call's 1.

## What does not count

| Source | Why |
|---|---|
| `loop { .. }` | It has one way in and no test. The `if` that breaks out of it counts. |
| `break`, `continue`, `return`, `fail` | They go one way. The choice was made before them. |
| the `else` of `if` or `for` | It is the first way, or a way already counted. |
| `x is P` | It is a comparison, like `x == y`. Its `if` counts. |
| `A \| B =>` | Two patterns, one way out. |
| `assert c`, `let assert P = v` | Stops the program. An `&&` inside `c` still counts. |
| `requires`, `ensures`, default values | They belong to the signature. |
| `try { .. }` with no `catch` | Each `?` inside it already counts. |
| `defer`, `errdefer` | Cleanup. A choice written inside one counts, once. |
| `scope`, `fork`, `all`, `provide` | Everything in them runs. |
| `quote { .. }` | Code the function returns, not code it runs. |

A generator spliced into a quote, `$(..)`, does run, and its choices count. A quote inside that
generator again does not, and so on: code counts when it sits in as many generators as quotes.
A choice inside a string's `${..}` counts.

A closure belongs to the function that writes it. Its choices are added there, and it has no score
of its own.

## Arms behind a guard

```blood
match n {
    x if x > 9 => 1
    x if x > 5 => 2
    _ => 0
}
```

There are three ways through this, so it scores 3: one more for each guard. The patterns add nothing,
because each of them matches every `n`. A guard that fails also passes on what its arm already knows:

```blood
match a {
    .Some(x) if x > 9 => 1
    .Some(_) => 2
    .None => 0
}
```

Here the second arm adds nothing. Everything that gets that far is either a `.Some`, which it must
match, or a `.None`, which it cannot.

So draw it as a graph. Control looks for an arm at the top of the `match`, and looks again below
each guard that fails. **Each of these places adds one less than the number of arms it can lead
to.** An arm's own share is the number of places that can lead to it and also to some later arm. A
guard adds its own 1 besides.

With no guards there is one place, the top, which can lead to every arm. That is 1 for each arm
before the last. With a guard, find out what a place can lead to by running values through the arms.

**The values.** Take one value for every combination of patterns in the `match` that some value
could match at once, and one that matches none of them. `A | B` stands for two patterns, at any
depth: `.Some(A | B)` is `.Some(A)` and `.Some(B)`. Combinations of three are enough, because what
matters is the arm control comes from, the arm it goes to and one without a guard. If writing out
the `|`s of one arm gives more than 1,024 patterns, which Blood's checker refuses, count the arms of
that `match` as if none had a guard. (`clot` also gives up like this on a `match` with more than
50,000 values to run. That limit is its own and no part of this definition. Nothing in Blood's code
comes near it.)

**Running one.** Start at the top and go through the arms in order. The first arm that matches the
value is one that this place can lead to. If the arm has a guard, go on from below it, which is a
new place. If it has none, stop. A value that gets past the last arm does not exist, since a `match`
leaves nothing out, so forget what it did. After a last `_ => ?`, which matches everything, there is
no such value.

**What matches.** Patterns are compared as they are written, with no knowledge of types. This says
what to do with a `match` that Blood accepts, and nothing about others:

- `_` and `()` match everything. So does a plain name: one with no dot, and no capital first letter.
- A tuple matches when each of its items does. If one pattern in a place is a tuple, every value there is.
- A variant or struct matches a value of the same name when each field written does. Where one
  pattern gives the field by position and another by name, as in `.Some(x)` and `.Some { value: x
  }`, the variant has just one field and they mean the same. Two names are the same when they are
  equal or one ends with the other at a dot, so `None`, `.None` and `Option.None` are the same, but
  `E.Io` and `F.Io` are not. A value goes by the names of all the patterns it was made from, and a pattern
  must have the same name as each.
- A tuple, or a struct with braces, whose parts all match everything matches everything itself,
  whatever the struct is called. A name that starts with a dot is always a variant. Any other name
  with braces is a struct if it has no other dot, or if the word before the last dot does not start
  with a capital, as in `os.Errno { code }`. The exception is a struct at the top of a `catch` arm:
  there it is one error among several.
- A literal matches a value of the same spelling.
- `A | B` matches when either does.

**What this misses.** The score is that of the graph that can be drawn from the text. Someone who knows the
types can sometimes draw a smaller one, or in rare cases a larger one:

- The arms above can have named every variant, so that `_` or `.Some(_)` matches less than it seems
  to. In `.Some(x) if x > 3 => 2, .None => 1, _ => 0` only a `.Some` gets to the `_`, and only past
  the guard, but there is still taken to be a way there from the top. The checker's own graph has
  that edge too. Without guards, Blood refuses an arm that nothing can reach.
- One value can be spelled two ways, such as `10` and `0xA`, or a constant and its value.
- One type can have two names, such as `Self` and its own, and one name can stand for two types,
  such as `Io` and `h.Io`. A struct can also look like something else: `S.Routes { .. }` like a
  variant, or `Late`, written without braces, like a constant.

[FINDINGS.md](FINDINGS.md#how-the-count-was-checked) says how often each happens.

## Which functions

Every `fn` with a body, every `test`, and every method with a body in a `trait`, `service`, `layer`
or `impl` gets a score. A `const` and a `type` do not: no caller takes a path through them.

A `prop` counts as a test. Its `where` belongs to its signature. The `let` lines of a `layer` are not
in any function, so a choice in one is not counted.

A function is named as the checker names it: the namespace, a dot and the name. A test's name is its
title. A method is `namespace.Owner.method`, and a method of an `impl` is
`namespace.Trait_for_Type.method`, with both types as the source spells them. With no `namespace`
line, the name stands alone, because the package's own name is in another file. A name with a dot in
it, `fn a.f`, is already complete, unless its first part starts with a capital or is a type declared
in the same file. Then it gets the file's namespace: `fn Foo.bar` is `namespace.Foo.bar`. Its line
is that of its name.

Files are those that end in `.blood`, except `package.blood` and `workspace.blood`, which hold data.
Directories whose names start with a dot are skipped, and so are links to directories. All of these are
read when named outright.

## Two ways out that no score shows

A tool that reads one file cannot know which definitions can fail, and there are two places where
Blood does not make the body say so:

- `provide { Open(path) } { .. }` fails if the layer fails to start. The `fails` is on the layer's
  declaration.
- `f(g())?` has one `?` for two calls, and `g` may be one that fails. Written `f(g()?)?` it counts 2.

Neither is counted. [FINDINGS.md](FINDINGS.md#how-the-count-was-checked) says how often they occur.

## Reading the parser's tree

Every rule above is one node of `blood.Surface`, with these facts to know:

- `f()?` and `f() catch { .. }` both parse to `Propagate`. The first ends one byte or more after its
  operand; the second ends where its operand does.
- `let assert P = v` parses to a `LetPat` whose `otherwise` is an `Assert`.
- `catch { _ => ? }` is not an arm in the tree. It sets `pass_on`.
- The parser pushes a node after its children and drops none, so a body is the run of `tree.exprs`
  that ends at its root and starts where spans still lie inside it. No walk is needed.

## JSON

`clot --json` prints one object. Its shape changes only when `version` does.

```json
{"version":1,"functions":[
{"file":"a.blood","name":"a.f","line":3,"complexity":2,"body":[20,41],"decisions":[{"choice":"Choice.If","lo":22,"hi":24,"line":3,"column":15}]}
],"problems":[{"file":"b.blood","message":"byte 9: expected `:`, found `for`"}]}
```

`lo`, `hi` and `body` are byte offsets, the end excluded. `line` and `column` start at 1, and columns
count bytes. `complexity` is always `decisions.length + 1`.

Functions come in path order, then source order, and decisions by `lo`. Two decisions can start at
one place: an arm can add more than 1, and one race arm can start with a choice of its own. A file
or directory that cannot be read, a file that cannot be parsed, anything whose name is not UTF-8, and
a name or path that was asked for and not found are in `problems`, and the exit code is 2. With
`--max N`, only functions above `N` are printed, and the exit code is 1 if there is one.

## Thresholds

There is no built-in limit, in `clot` or in the `blood lint` rule: a repository that wants one picks
it. **50** is a reasonable first pick. At commit `25aacbd1`, 1 in 74 functions outside tests is above
it, and those took 1 in 10 of the small fixes that followed. No score marks the point where code
turns bad: the share of functions that get fixed climbs steadily all the way up.
[FINDINGS.md](FINDINGS.md) has the data.
