# clot

How many choices does a Blood function make? `clot` counts them, and shows you each one.

```console
$ clot blood_files
clot.blood_files scores 11: 1, plus 2 match arms, 2 `for`, 2 guards, 1 `if`, 1 `while`, 1 `??`, 1 caught call
 --> clot/scan.blood:38:9
      |
   41 |     while dirs.len() > 0 {
      |     ^~~~~ +1
   42 |         let dir = dirs.pop() ?? break
      |                              ^~ +1
   43 |         let listing = std.sys.Fs.list_lossless(dir) catch { std.sys.IoError { .. } => { files.push(dir); continue } }
      |                       ^~~~~~~~~~~~~~~~~~~~~~~~~~~~~ +1
   44 |         for name in listing.invalid { unread.push(File { path: std.path.join(dir, std.text.from_utf8_lossy(name)), problem: .Some("its name is not UTF-8") }) }
      |         ^~~ +1
   45 |         for entry in listing.entries {
      |         ^~~ +1
   46 |             let path = if dir == "." { entry.name.clone() } else { std.path.join(dir, entry.name) }
      |                        ^~ +1
   48 |                 .Dir if !entry.name.starts_with(".") => dirs.push(path)
      |                 ^~~~ ^~ +2
   49 |                 .File | .Symlink if is_module(entry.name) => files.push(path)
      |                 ^~~~~~~~~~~~~~~~ ^~ +2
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
