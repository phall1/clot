# clot

How many choices does a Blood function make? `clot` counts them, and shows you each one.

```console
$ clot blood_files
clot.blood_files scores 3: 1, plus 1 `while`, 1 `??`
 --> clot/scan.blood:38:9
      |
   41 |     while dirs.len() > 0 {
      |     ^~~~~ +1
   42 |         let dir = dirs.pop() ?? break
      |                              ^~ +1
```

The number is McCabe's cyclomatic complexity, counted for the language Blood is: `?`, `??`, `let
else`, guards and `catch` choose where control goes, so they count. One plus the choices is also the
number of independent paths through the function's control-flow graph. It is an unofficial tool, not
part of Blood. The same count is a `blood lint` rule in [patch/](patch).

## Use

| | |
|---|---|
| `clot` | rank what is here, highest first |
| `clot compiler std/text.blood` | rank these |
| `clot parse_verb_operands` | explain one function |
| `clot --max 50` | list every function above 50, and exit 1 if there is one |
| `clot --json` | every function and every token that counts ([format](SPEC.md#json)) |

Exit code 2 means a file could not be read or parsed, or nothing has the name you gave.

## Install

With Blood 0.0.23 on your PATH:

```sh
curl -fsSL https://raw.githubusercontent.com/phall1/clot/main/install.sh | sh
```

This clones into `~/.local/share/clot` and builds `~/.local/bin/clot`.

## For agents

Give your coding agent this:

> Use `clot` to find and explain cyclomatic complexity in Blood code. Run `clot` in the project root to rank functions, highest first. Run `clot <function or path>` to see each decision and its source line. `clot --max 50` exits 1 if any function scores above 50. `clot --json` gives every function and every choice as JSON. Unlike `blood map`, it counts `?`, `??`, `let else`, guards and `catch`.

## Build

With Blood 0.0.23, from this directory:

```sh
blood build --release clot.main -o clot-bin
blood test clot
```

It needs no other package. `compiler/` is the part of Blood that holds the parser, copied from commit
`3c88b80e` (upstream `dev`, 2026-12-25). Only its `package.blood` is changed, to leave out the rest of
the compiler. The workspace pins toolchain 0.0.23, the latest release, which is what builds this
snapshot.

## Adopt

From a Blood checkout at `3c88b80e`:

```sh
git apply /path/to/clot/patch/high-complexity.patch
blood test compiler/lint/high_complexity_tests.blood compiler/lint/complexity_tests.blood
```

The rule is off until `blood-lint.json` says `{"complexity": 50}`. The count is
`compiler/lint/complexity.blood`, the same analysis as `clot/complexity.blood` with `namespace blood.lint`.

## Read

- [SPEC.md](SPEC.md): the exact definition.
- [ISSUE.md](ISSUE.md): the short pitch.

`clot/complexity.blood` takes a parsed file and gives back the functions and what each one's score is
made of. It reads nothing and prints nothing.
