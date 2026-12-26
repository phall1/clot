# Complexity in Blood's own code

What `clot` found in the Blood repository at commit `25aacbd1` (upstream `dev`, 2026-12-25): 6,024
files, 4,290,428 lines and 172,989 functions, 97,105 of them outside tests. The snapshot below is
that tree. The study of which functions get fixed was measured at v0.0.22 and is unchanged; its
numbers are labeled as such. One file, `releases/migrations/to-0.0.24.blood`, is data for a future
release and the parser refuses it. Everything in the snapshot is about those 97,105.

## In short

- Half of Blood's functions score 3 or less, 90% score 16 or less, and 1 in 74 scores over 50.
- Functions with a higher score get fixed more often. `clot` ranks them better than textbook
  McCabe does, by a small margin that held in both periods measured. Between functions of the same
  length, it held in only one.
- **Counting tokens does as well as `clot`.** Long functions have many choices, and most of what
  any complexity score knows about fixes is how long the function is.
- So treat the score as what it is: 1 plus the choices in a function, which is the number of
  independent paths through its graph. That many tests are always enough to go every way once at
  every choice, and fewer often do. It is not a measure of quality.

## What the code looks like

| Share of functions | Score at most |
|---|---|
| 50% | 3 |
| 75% | 8 |
| 90% | 16 |
| 95% | 25 |
| 99% | 59 |
| 99.9% | 151 |

What makes up the scores, out of 605,307 choices:

| Choice | Share | | Choice | Share |
|---|---|---|---|---|
| `if` | 43.2% | | `while` | 2.4% |
| `&&` | 13.0% | | `let else` | 2.1% |
| `?` | 10.9% | | `??` | 1.1% |
| match arm | 10.7% | | `try f()` | 0.6% |
| `\|\|` | 9.2% | | guard 0.3%, catch arm 0.2% |
| `for` | 6.3% | | everything else | 0.1% |

One choice in seven (`?`, `??`, `let else`, `try f()`, guards) is one that textbook McCabe does not
see.

Large scores gather where the work is translating or checking one instruction at a time. In
`compiler/prove` 3.8% of functions are over 50, in `apps/bawk2` 4.1% and in `pkg/grammar` 4.8%. In
`std` it is 0.4%.

## The highest scores

| Score | Lines | Function | Mostly |
|---|---|---|---|
| 932 | 919 | `blood.prove.verify_op_types` | 482 `?`, 187 match arms |
| 609 | 806 | `blood.prove.verify_bir_own_cfg_stats` | 286 `if`, 163 `&&` |
| 497 | 1,052 | `binsec_harness.main` | 430 `&&` |
| 481 | 1,172 | `blood.drive.qv2_run_in_resident_body` | 195 `if`, 180 `&&` |
| 480 | 1,002 | `bawk2.opt_nl_try_extract_one` | 207 `if`, 91 `\|\|` |
| 476 | 834 | `bdev.kz_strip_slice` | 240 `if`, 171 `&&` |
| 467 | 922 | `grammar.compile_schema_node_inner` | 192 `if`, 95 `\|\|` |
| 439 | 1,197 | `compiler.fl_layout_run_with` | 156 `if`, 96 `for` |
| 395 | 861 | `bawk2.vm_exec_loop` | 198 `if`, 119 `&&` |
| 361 | 710 | `blood.drive.parse_verb_operands` | 144 `if`, 59 `\|\|` |

These are not ten of the same thing.

`verify_op_types` is one `match` over every instruction, and each arm is a short list of rules, each
ending in `?`. You can read any arm without the others. It needs a lot of tests, since each rule is
a way to be refused, but it is much easier to read than a 932 suggests.

`binsec_harness.main` is one long run of checks in a straight line. Its 430 `&&` join results.

`opt_nl_try_extract_one` is the kind the number is for. It finds a loop, proves that it can be moved
and moves it, in one body whose variables live for a thousand lines. `fl_layout_run_with` and
`verify_bir_own_cfg_stats` are built the same way: several passes in a row, each with its own loops,
that could each be a function.

None of this says these functions are wrong. Of the ten highest at v0.0.22, only two were touched by
a small fix before the head of `dev` fetched for that study (`qv2_run_in_resident_body` and
`vb_transfer_bin`). `vb_transfer_bin` has since left this list; `parse_verb_operands` has entered it.

## Does it find the functions that get fixed?

A complexity score is worth having if it points at functions that go wrong. So: score every function
at one version, then see which ones a later commit named `fix…` changed. Only small fixes count, those
that touch at most 15 functions, because larger ones are sweeps. A function that was renamed or moved
in between loses its fixes, whatever it scored. Two periods were used. The first
(v0.0.19 to v0.0.22) is where the choice between metrics was made. The second (v0.0.22 to `dev`) is
where it was tested. The test and its claims were committed before the second period was looked at.

"Overall" is the chance that a function that was fixed scores higher than one that was not. 0.5 is a
coin toss. "Same size" asks the same, but only against functions of the same file within 20% as many
tokens. That takes length out.

| | Overall, 1st | Overall, 2nd | Same size, 1st | Same size, 2nd |
|---|---|---|---|---|
| **clot** | **.758** | **.764** | **.533** | **.516** |
| textbook McCabe | .735 | .747 | .492 | .496 |
| what `blood map` counts | .734 | .746 | .490 | .500 |
| cognitive complexity, roughly | .730 | .751 | .490 | .503 |
| deepest nesting | .695 | .720 | .490 | .483 |
| tokens | .756 | .763 | .524 | .539 |
| lines | .759 | .763 | .534 | .575 |

The first period has 1,633 fixed functions out of 88,428, and the second 736 out of 93,439.

**Claim 1: `clot` beats textbook McCabe. Yes overall, in both periods.** The 95% intervals of the
difference are +.017 to +.030 and +.009 to +.026. Among functions of the same size it is ahead in the
first period (+.024 to +.057). In the second the difference could be chance (-.006 to +.044).

**Claim 2: nothing tried beats `clot` both overall and at the same size. Not quite.** In the first
period, counting each `?` twice did, by a little (+.003 to +.008 and +.001 to +.024). In the second
nothing did, but counting lines beat `clot` at the same size (+.015 to +.103) and tied with it
overall. No one should pick `clot` over `wc -l` because it predicts bugs better. It does not.

Rates of fixing, beside what length alone would predict:

| Score | Fixed, 1st | By length | Fixed, 2nd | By length |
|---|---|---|---|---|
| 1-5 | 0.8% | 0.9% | 0.3% | 0.4% |
| 6-10 | 2.3% | 2.2% | 0.9% | 0.9% |
| 11-15 | 2.9% | 3.2% | 1.5% | 1.4% |
| 16-20 | 4.2% | 4.2% | 1.9% | 2.0% |
| 21-30 | 5.7% | 5.5% | 2.6% | 2.5% |
| 31-50 | 8.6% | 7.6% | 3.8% | 3.3% |
| 51-100 | 12.9% | 11.5% | 4.7% | 4.6% |
| 101 and up | 19.8% | 14.5% | 8.2% | 5.7% |

There is no step in this table where code turns bad, so there is no natural limit to pick. Above 100
there may be something that length does not explain: 48 functions were fixed where length predicts 35,
and 22 where it predicts 15. With numbers that small, take it as a hint.

**Why 50 is a reasonable limit.** It is a choice of how much to report. At v0.0.22 the 1,288 functions above 50 were
1.4% of all functions, and took 10.4% of the small fixes in the first period and 9.5% in the second.
Length alone would have given them 8.8% and 8.5%.

## Is it harder to read?

We had no people to ask, so a language model compared 700 pairs of functions of the same length, each
pair in both orders. In 512 it leaned clearly one way once both orders were averaged, and only those
count. The model was the one built into the tool this was written with, which does not say which it is, so
the answers are saved but cannot be asked for again. This is weak evidence, and it does not flatter `clot`.

| | Agrees with the model | 95% |
|---|---|---|
| tokens | .576 | .531 to .618 |
| `?` alone | .568 | .536 to .601 |
| deepest nesting | .514 | .478 to .550 |
| cognitive complexity | .461 | .419 to .502 |
| **clot** | **.450** | **.406 to .493** |
| textbook McCabe | .389 | .347 to .429 |
| lines | .474 | .433 to .514 |

Between two functions of the same length, the one with more choices was the *easier* one more often
than not. That makes sense: when much of a function is `if a { return b }`, less of it is something
else. Counting `?` is what lifts `clot` over McCabe here. The count of `?` alone does better than
chance, if only just: a function where many calls can fail takes more care to follow. A total of all
choices does not tell you which of two equally long functions is harder to read.

## Where the number is wrong

- **Flat tables.** `compiler.static_reg_name` scores 129 for `0 => "%r_0", 1 => "%r_1", ..`.
  `blood.intrinsics.id_of` scores 191 and is no harder. Of the 1,319 functions above 50, 14 are nearly
  all match arms. Counting a whole `match` as one choice ranks fixes no better or worse, so the exact
  count stays.
- **Rules in a list.** Each `check()?` is a way out that a test can take, but ten in a row are read as
  one list.
- **Straight code.** Of the 736 fixed functions 114 scored 3 or less. Code that makes no choices can
  still be wrong.
- **`provide` that fails.** When a layer can fail to start, the `provide` that uses it has a way out
  that its text does not show. See the next section.

## How the count was checked

Three ways, because each has let mistakes through that another caught.

**1. Against the checker's own graphs.** Blood's checker builds a control-flow graph for every body.
[cfg-dump.patch](evidence/cfg-dump.patch) makes a Blood compiler print them, and
[cfg.py](evidence/cfg.py) works out each cyclomatic number from the graph alone. The two must agree not
only on the total but on each of five kinds of choice, so that one mistake cannot hide another: match and
catch arms, `for`, `let else`, calls that may fail (with `??`), and everything that tests a condition.

Of 152,418 definitions compared, holding 1,043,000 choices, 152,414 agree and 4 differ
([cfg.txt](evidence/cfg.txt)). The checker takes an `impl` as one definition, so there are fewer of
them than functions. The four:

- Two hold a `try f()` behind an `assert false`. The checker knows that nothing gets there. `clot`
  counts what is written, as it does for `if false`.
- `vb_loop_refine` has a guard below a tuple pattern. After it fails, the checker tests again for a
  case that the pattern has already ruled out. `clot` is right to leave that out.
- A test in `toolchain/manage_tests.blood` calls `f(g(x))?` where `g` can fail too. That is one `?` for two
  calls, and `clot` counts one. This is the only miscount left, and
  [no tool that reads one file can see it](SPEC.md#two-ways-out-that-no-score-shows).

This is the check that changed the rules, not just the code. It showed that `f() catch { .. }` hides a
failure no `?` marks, that `try f()` has a way out of its own, and that an arm below a guard often has
nothing left to choose.

The checker's graph is not one-to-one with the source. It copies cleanup onto every exit, copies a
guard for each part of `A | B`, and compiles one `match` to several tests. `cfg.py` has to undo
that. It never looks at the source, but its steps were worked out by looking at where the two
disagreed, and that is a risk: a rule could be fitted to `clot`'s mistakes. What speaks against it
is that most of the packages were compared only after the steps were settled, and that the two
checks below know nothing about graphs from a compiler. [zoo.blood](evidence/zoo/zoo.blood) has a
function for each construct, to run the same comparison on. `cfg.py` can also be wrong the other
way: on some guards below `A | B` it reports a difference where there is none. That does not happen
in Blood's own code.

Not covered: the 37 definitions that use `all`, `race` or `with_timeout`, because the compiler turns
those into calls to its scheduler. The rules for `race` and `with_timeout` stand on argument alone. They
decide 21 of the 586,930 choices.

Also not covered: 3,630 functions with 17,278 choices. Most are in tools, benchmarks and documents
outside the workspace, which I did not run the compiler on. The rest are methods of `impl`s for
tuples, arrays and slices, which `cfg.py` cannot match by name.

One way out was known beforehand not to be counted: 185 `provide`s in these definitions hold a layer
that can fail to start.

**2. Against a second count.** [oracle.py](evidence/oracle.py) is a separate program in another
language that never builds a tree. It works from brackets and keywords. On all 164,114 functions the
two give the same score. [damage.py](evidence/damage.py) cuts and shuffles 4,000 files at random.
None makes `clot` crash, and of the 19,264 functions that still parse, the two disagree on 2. In
both, the damage turned a pattern into one that matches everything, and Blood refuses the arms below
it. This checks that `clot` does what the rules say, not that the rules are right. It takes the list
of functions from `clot`.

A third count was written from [SPEC.md](SPEC.md) alone, by an AI agent that had not seen the code
of either. It agreed on every function in the repository, down to the place of each choice. Where it
and `clot` parted on random programs, it was sometimes the text that was wrong or silent, and
`SPEC.md` has been corrected since.

**3. Against random programs.** Guards are where the count is hard and where Blood's own code says
little, since 1 choice in 500 is a guard. [guards.py](evidence/guards.py) writes random guarded
matches over typed values, keeps the ones `blood check` accepts, and works out the true score by
running every value of the type through the arms. Of [50,314 such functions](evidence/guards.txt),
`clot` and the second count agree on all.

This kind of check, and AI agents told to break `clot`, found seven mistakes after everything above
had passed:

1. A failed guard was charged for values that an earlier arm had already taken.
2. `.Some(A | B)` was treated as neither A nor B.
3. `.Some(x)` and `.Some { value: x }` were taken for different fields.
4. `.P(1)` was taken to mean that the variant has just one field.
5. `Self { .. }` inside a tuple was taken for a different type than `R { .. }`.
6. `()` was not known to match everything.
7. After `Io` and `g.Io` had met in one value, `h.Io` matched it too.

The first and third had made three functions in Blood score too high. The second count had shared
some of these mistakes, so agreement between the two is weaker evidence than it looks: what found
them was working out the truth from values.

The same run shows what reading without types costs: in 18% of these functions the types allow a
smaller graph than the text does, and in 1 of 1,000 a larger one. These programs are written to be
nasty. In Blood's code it takes a last `_` that only a failed guard can reach, as in
`compiler/check/vals/call.blood` line 42, where guarded `.Some` and `.None` arms come before it. The
checker's graph has the extra way to it too.

Two tests in [complexity_tests.blood](clot/complexity_tests.blood) do the same inside Blood: they
write a program and the graph it means at the same time, and compare the score with `edges - nodes +
2`. They run a few seeds each time, and have passed 3,000 each (`blood test clot --seeds 0:3000`).

## What was tried and dropped

- **Cognitive complexity.** It ranked fixes worse than `clot` in both periods, and there is no graph to
  check it against.
- **Weighing nesting.** Nesting alone was the worst of all.
- **Counting `?` twice.** Slightly better in the first period (+.003 to +.008), no different in the
  second. Not worth a number that no longer means anything.
- **Adding calls, or counting a `match` as one.** No clear difference in either period.
- **Leaving guards alone.** Counting every arm would save 170 lines, but scores three arms, two of them
  with guards, as five ways through where the graph can have three.
- **Points for effects, refinement types or contracts.** `needs`, `requires`, `where` and `assert`
  offer a caller no way through that a test could take: they hold or the program stops. They make a
  function easier to trust, and a score that went up with them would punish that.
- **A built-in limit,** in `clot` or in the lint rule. The data shows no point to put it at.

## Speed

`clot` keeps nothing between runs, so every run is a cold one. At v0.0.22, reading, parsing and counting all of
Blood's repository, 5,803 files and 200 MB, takes 0.39 s on 32 cores and 0.92 s on 16. With the
files dropped from memory first it takes 0.6 s and 1.3 s, though one of the three such runs on 32
cores took 1.1 s. One file takes 2 to 4 ms. [bench.txt](evidence/bench.txt) has every run.

Both machines were busy with other work, so these runs were given priority over it. Without that, on
the 32 cores with about 100 other jobs waiting, it took 0.7 to 1.0 s. The processor time is the same
either way, about 7 s.

On 16 cores a cold disk is what keeps it above a second: a plain `cat` of the same files
does not make it either.

The later tree, commit `25aacbd1`, scored in 0.71–1.01 s on 32 cores with the files already in
memory, about 6.9 s of processor time. That is one machine, three warm runs, not the bench above.

## The lint rule

[patch/](patch) adds `high_complexity` to `blood lint`, regenerated against commit `25aacbd1`. It is
off until `blood-lint.json` says `{"complexity": 50}`, or another limit. Two things ask for that. The
data shows no limit that is right for everyone, and Blood's style guide keeps the default rules to
"real bugs and obvious waste only", which a high score is not. The same guide plans to retire advice
as a severity, so the rule may need another one then. `git apply --check` succeeds on that commit.
`blood test compiler/lint/high_complexity_tests.blood compiler/lint/complexity_tests.blood` passes on
toolchain 0.0.23 (24 tests), and so does the drive test that reads `{"complexity": N}` and reports at
the function's name. The seeded count inside that package also passed 200 seeds.

The count is the same file `clot` uses, with another namespace line. At v0.0.22 it cost too little to
measure. Four cold lints of `pkg/toml` and `compiler/syntax` took 192.6 s of processor time on average
without the rule and 192.1 s with it, and runs differ by up to 7 s. Counting the same files takes
`clot` 0.06 s, or 0.03% of that. That overhead was not measured again on `25aacbd1`.

Like its neighbours the rule leaves tests alone. On v0.0.22 it reported the same 17 functions there as
`clot --max 50` did outside tests, each at the function's name, and changed no other finding. The patch
carries the count's tests plus the rule's own. On the machine used for v0.0.22, 18 of the 475 tests of
`compiler/lint` failed without the patch, and the same 18 failed with it. [lint.txt](evidence/lint.txt)
has those runs. The full `compiler/lint` suite was not re-run on `25aacbd1`.

The house style says never to lint a function's length. This rule does not: a thousand lines with no
choices score 1. In practice, though, long functions are the ones it finds. It is advice in the
style tier, so it never fails a build. It cannot be silenced for one function, which a flat table
such as `static_reg_name` would want.

## Do it yourself

```sh
clot --json > all.json                                                # in a Blood checkout at 25aacbd1
python3 evidence/oracle.py all.json BLOOD_REPO                        # the second count
python3 evidence/damage.py CLOT BLOOD_REPO 4000 1                     # damaged files
python3 evidence/guards.py CLOT 60000 1976                            # guards, random and typed
python3 evidence/describe.py all.json BLOOD_REPO                      # what the code looks like
python3 evidence/study.py BLOOD_REPO CLOT v0.0.19 v0.0.22             # fixes, first period
python3 evidence/study.py BLOOD_REPO CLOT v0.0.22 6ac2b7e6             # fixes, second period
python3 evidence/judge.py BLOOD_REPO CLOT                             # the pairs, from saved answers
evidence/bench.sh CLOT BLOOD_REPO                                     # speed
```

`study.py`, `judge.py` and `describe.py` need `numpy`.

For the graphs, apply `evidence/cfg-dump.patch` to Blood, build it with `--dev`, run its `lint` over the
packages you want with the errors going to a file, and give that file to `cfg.py` with `all.json`.
