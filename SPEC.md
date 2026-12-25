# Complexity of a Blood function

This document defines the number `clot` prints, precisely enough to write another tool that prints
the same one. It speaks about Blood v0.0.22 (commit `0d07ddcf`).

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

"The first" is the way that needs no choice: the one you would keep if you deleted the construct.

| Source | Adds | Token | Name in JSON |
|---|---|---|---|
| `if`, and each `else if` | 1 | `if` | `Choice.If` |
| `while` | 1 | `while` | `Choice.While` |
| `for`, as a statement or in `[x for x in xs]` | 1 | `for` | `Choice.For` |
| the `if` of a comprehension | 1 | `if` | `Choice.Filter` |
| `match` | 1 for each arm after the first ([exception](#arms-behind-a-guard)) | the arm's pattern | `Choice.Arm` |
| a guard, `pattern if condition =>`, in `match` or `catch` | 1 | `if` | `Choice.Guard` |
| `let pattern = value else { .. }` | 1 | `else` | `Choice.LetElse` |
| `a && b` | 1 | `&&` | `Choice.And` |
| `a \|\| b` | 1 | `\|\|` | `Choice.Or` |
| `a ?? b` | 1 | `??` | `Choice.Default` |
| `f()?` | 1 | `?` | `Choice.Propagate` |
| `f() catch { .. }`, with no `?` | 1 for the call, then its arms | the call | `Choice.Caught` |
| `try f()`, on anything but a block | 1 | `try` | `Choice.Try` |
| `try { .. } catch { .. }` | 1 for each arm after the first; if an arm is `_ => ?`, 1 for each other arm | the arm's pattern | `Choice.Catch` |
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

There are three ways through this, so it scores 3: one for each `if`. The arms add nothing, because
the only way to the second arm is the first guard failing, and that guard is counted.

So an arm adds nothing when a guarded arm above it **covers** its pattern. An arm `A | B` is covered
when `A` and `B` each are, by one guarded arm or by two. Pattern `w` covers pattern `p` when:

- `w` is `_` or a plain name. A name with a dot, or one that starts with a capital letter, is a
  constant or a variant, and is not plain.
- `w` is `A | B`, and `A` or `B` covers `p`. If `p` is an alternation too, each of its parts must be covered.
- both are the same name, or the same literal as written;
- both are tuples, and each item of `w` covers the item of `p` in its place;
- both are the same variant or struct, by the last word of the path, and each field that `w` names
  covers that field of `p`. A field that `p` leaves out counts as `_`.

Nothing else covers, so an arm can count where the checker, which knows the types, sees no way of its
own. After `.Some(x) if a =>` and `.None if b =>`, only a failed guard reaches `_`, yet `_` counts,
because the source does not say that an `Option` has no third variant. `10` after `0xA if a` counts too.

## Which functions

Every `fn` with a body, every `test`, and every method with a body in a `trait`, `service`, `layer`
or `impl` gets a score. A `const` and a `type` do not: no caller takes a path through them.

A function is named as the checker names it: `namespace.name`, and a test by its title. A method is
`namespace.Owner.method`. A method of an `impl` is `namespace.Trait_for_Type.method`, with both
types as the source spells them.

Files are those that end in `.blood`, except `package.blood` and `workspace.blood`, which hold data.
Directories whose names start with a dot are skipped.

## One way out that no score shows

`provide { Open(path) } { .. }` fails if the layer fails to start, and nothing at the `provide` says
so: the `fails` is on the layer's declaration, which may be in another package. A tool that reads one
file cannot know, so this is not counted. The checker's graphs show how often it happens; see
[FINDINGS.md](FINDINGS.md#how-the-count-was-checked).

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
count bytes. `complexity` is always `decisions.length + 1`. Functions come in path order, then source
order, and decisions in source order. A file that cannot be read or parsed is in `problems`, and the exit code is 2. With
`--max N`, only functions above `N` are printed, and the exit code is 1 if there is one.

## Thresholds

There is no built-in limit. The `blood lint` rule reports above **50**: 1 in 73 functions of Blood
v0.0.22, and the point past which functions are fixed more often than others of their size.
[FINDINGS.md](FINDINGS.md) has the data.
