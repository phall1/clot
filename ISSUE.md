# `blood lint`: report functions with many ways through them

`blood map` counts branches as McCabe did in 1976. It skips `?`, `??`, `let else` and guards, which are one
in seven of the choices in this repository, and counts each `while` twice.

[clot](https://github.com/phall1/clot) counts them all, and shows the token behind each one:

```console
$ clot verify_op_types
blood.prove.verify_op_types scores 921: 1, plus 474 `?`, 185 match arms, 166 `&&`, ..
```

- The score matches the control-flow graphs your checker builds:
  [152,418 definitions compared, 4 differ, each explained](https://github.com/phall1/clot/blob/main/FINDINGS.md#how-the-count-was-checked).
- It ranks the functions your fixes touched better than McCabe does. It ranks them no better than length does.
  [The data](https://github.com/phall1/clot/blob/main/FINDINGS.md) shows both.
- The whole repository takes 0.47 s on 32 cores.

[The patch](https://github.com/phall1/clot/blob/main/patch/high-complexity.patch) adds `high_complexity` to `blood lint`,
on v0.0.22: advice, above 50, which is 1 in 73 functions. The count is one pure file on `blood.Surface`. It adds
about 0.03% to a cold lint, and 22 tests.

It is MIT. Take it, or take the parts you like.
