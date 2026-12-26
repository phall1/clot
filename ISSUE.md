# `blood lint`: an opt-in limit on cyclomatic complexity

`blood map` counts branches as McCabe did in 1976. It skips `?`, `??`, `let else` and guards, and counts each `while` twice.

[clot](https://github.com/phall1/clot) counts them, and shows the token behind each one:

```console
$ clot verify_op_types
blood.prove.verify_op_types scores 932: 1, plus 482 `?`, 187 match arms, 165 `&&`, ..
```

[The patch](https://github.com/phall1/clot/blob/main/patch/high-complexity.patch), on `3c88b80e` (upstream `dev`, 2026-12-25), adds `high_complexity` to `blood lint`, off until `blood-lint.json` says `{"complexity": 50}`. The count is one file on `blood.Surface`. Apply it and run:

```sh
blood test compiler/lint/high_complexity_tests.blood compiler/lint/complexity_tests.blood
```

It is MIT. Take it, or take the parts you like.
