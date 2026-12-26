# clot

How many choices does a Blood function make? `clot` counts them, and shows you each one.

```console
$ clot blood_files
clot.blood_files scores 12: 1, plus 2 match arms, 2 `if`, 2 `for`, 2 guards, 1 `while`, 1 `??`, 1 caught call
 --> clot/scan.blood:37:9
      |
   40 |     while dirs.len() > 0 {
      |     ^~~~~ +1
   41 |         let dir = dirs.pop() ?? break
      |                              ^~ +1
   42 |         let listing = std.sys.Fs.list_lossless(dir) catch { std.sys.IoError { .. } => { files.push(dir); continue } }
      |                       ^~~~~~~~~~~~~~~~~~~~~~~~~~~~~ +1
   43 |         for name in listing.invalid {
      |         ^~~ +1
   45 |             if is_module(shown) { files.push(std.path.join(dir, shown)) }
      |             ^~ +1
   47 |         for entry in listing.entries {
      |         ^~~ +1
   48 |             let path = if dir == "." { entry.name.clone() } else { std.path.join(dir, entry.name) }
      |                        ^~ +1
   50 |                 .Dir if !entry.name.starts_with(".") => dirs.push(path)
      |                 ^~~~ ^~ +2
   51 |                 .File | .Symlink if is_module(entry.name) => files.push(path)
      |                 ^~~~~~~~~~~~~~~~ ^~ +2
```

The number is McCabe's cyclomatic complexity, counted for the language Blood is: `?`, `??`, `let
else`, guards and `catch` choose where control goes, so they count. One plus the choices is also the
number of independent paths through the function's control-flow graph. `clot` was compared with the
graphs Blood's own checker builds for 152,418 definitions, and [4
differ](FINDINGS.md#how-the-count-was-checked). It is an unofficial tool, not part of Blood.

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
`25aacbd1` (upstream `dev`, 2026-12-25). Only its `package.blood` is changed, to leave out the rest of
the compiler. The workspace pins toolchain 0.0.23, the latest release, which is what builds this
snapshot.

## Read

- [SPEC.md](SPEC.md): the exact definition.
- [FINDINGS.md](FINDINGS.md): what it says about Blood's own code, whether the number is any use, and
  how it was checked.
- [patch/](patch): the same count as a `blood lint` rule, off until a repository sets a limit.
- [ISSUE.md](ISSUE.md): the short pitch.

`clot/complexity.blood` is the whole analysis: it takes a parsed file and gives back the functions and
what each one's score is made of. It reads nothing and prints nothing. The lint rule uses it as it is.

Scoring the Blood repository at `25aacbd1` (4,290,428 lines) took 0.71–1.01 s on 32 cores, about 6.9 s
of processor time, with the files already in memory. The same measurement at v0.0.22 was 0.39 s on 32
cores and 0.92 s on 16, and 2 to 4 ms for one file.
[evidence/bench.sh](evidence/bench.sh) and [its output](evidence/bench.txt) show how that earlier run
was measured.
