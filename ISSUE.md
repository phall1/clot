# `blood lint`: an opt-in limit on cyclomatic complexity

`blood map` counts branches as McCabe did in 1976. It skips `?`, `??`, `let else` and guards, which are one
in seven of the choices in this repository, and counts each `while` twice.

[clot](https://github.com/phall1/clot) counts them all, and shows the token behind each one:

```console
$ clot verify_op_types
blood.prove.verify_op_types scores 932: 1, plus 482 `?`, 187 match arms, 165 `&&`, ..
```

- [Compared with your checker's control-flow graphs](https://github.com/phall1/clot/blob/main/FINDINGS.md#how-the-count-was-checked):
  152,418 definitions, 4 differ, each explained. 3,630 functions were not compared.
- It ranks the functions your fixes touched better than McCabe does, and no better than length does.
  [The data](https://github.com/phall1/clot/blob/main/FINDINGS.md) shows both.
- Scoring the whole repository takes about 0.7–1.0 s on 32 cores with the files already in memory.

[The patch](https://github.com/phall1/clot/blob/main/patch/high-complexity.patch), on `25aacbd1` (upstream `dev`, 2026-12-25), adds `high_complexity` to `blood lint`,
off until `blood-lint.json` says `{"complexity": 50}`. 1 in 74 functions there is above that. The count is one pure file on
`blood.Surface`, and has tests (`blood test compiler/lint/high_complexity_tests.blood` passes on toolchain 0.0.23).

It is MIT. Take it, or take the parts you like.
