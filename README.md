# clot

How many ways are there through a Blood function? `clot` counts them, and shows you each one.

```console
$ clot blood_files
clot.blood_files scores 10: 1, plus 2 match arms, 2 guards, 1 `if`, 1 `for`, 1 `while`, 1 `??`, 1 caught call
 --> clot/scan.blood:37:9
      |
   40 |     while dirs.len() > 0 {
      |     ^~~~~ +1
   41 |         let dir = dirs.pop() ?? break
      |                              ^~ +1
   42 |         let entries = std.sys.Fs.list(dir) catch { std.sys.IoError { .. } => { files.push(dir); continue } }
      |                       ^~~~~~~~~~~~~~~~~~~~ +1
   43 |         for entry in entries {
      |         ^~~ +1
   44 |             let path = if dir == "." { entry.name.clone() } else { std.path.join(dir, entry.name) }
      |                        ^~ +1
   46 |                 .Dir if !entry.name.starts_with(".") => dirs.push(path)
      |                 ^~~~ ^~ +2
   47 |                 .File | .Symlink if is_module(entry.name) => files.push(path)
      |                 ^~~~~~~~~~~~~~~~ ^~ +2
```

The number is McCabe's cyclomatic complexity, counted for the language Blood is: `?`, `??`,
`let else`, guards and `catch` choose where control goes, so they count. It equals what you get from
the control-flow graphs Blood's own checker builds. It is an unofficial tool, not part of Blood.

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

With Blood 0.0.22, from this directory:

```sh
blood build --release clot.main -o clot-bin
blood test clot
```

It needs no other package. `compiler/` is the part of Blood that holds the parser, copied from commit
`0d07ddcf`, the one Blood 0.0.22 was built from. Only its `package.blood` is changed, to leave out the
rest of the compiler.

## Read

- [SPEC.md](SPEC.md): the exact definition.
- [FINDINGS.md](FINDINGS.md): what it says about Blood's own code, whether the number is any use, and
  how it was checked.
- [patch/](patch): the same count as a `blood lint` rule.
- [ISSUE.md](ISSUE.md): the short pitch.

`clot/complexity.blood` is the whole analysis: it takes a parsed file and gives back the functions and
what each one's score is made of. It reads nothing and prints nothing. The lint rule uses it as it is.

It takes 0.47 s to read and score all 3,964,814 lines of the Blood repository on 32 cores, 0.92 s on
16, and 2 to 4 ms for one file.
[evidence/bench.sh](evidence/bench.sh) and [its output](evidence/bench.txt) show how that was measured.
