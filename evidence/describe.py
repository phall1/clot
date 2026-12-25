#!/usr/bin/env python3
"""The numbers in FINDINGS.md that describe Blood's code. `describe.py REPORT.json BLOOD_REPO`"""
import collections, json, sys

from study import is_code


def share(rows, wanted):
    return f"{sum(map(wanted, rows)) / len(rows):.1%}"


def main():
    functions = json.load(open(sys.argv[1]))["functions"]
    code = [f for f in functions if is_code(f)]
    scores = sorted(f["complexity"] for f in code)
    print(f"{len(functions)} functions, {len(code)} outside tests\n")
    for q in (0.5, 0.75, 0.9, 0.95, 0.99, 0.999):
        print(f"{q:.1%} score at most {scores[int(q * len(scores))]}")
    for one_in in (1000, 100, 50, 20, 10):
        least = next(s for s in range(1, scores[-1]) if sum(x >= s for x in scores) * one_in <= len(scores))
        print(f"1 in {one_in} scores {least} or more")
    over = sum(s > 50 for s in scores)
    print(f"{over} score over 50, 1 in {len(scores) / over:.1f}")

    kinds = collections.Counter(d["choice"].split(".")[1] for f in code for d in f["decisions"])
    print(f"\n{kinds.total()} choices")
    for kind, n in kinds.most_common():
        print(f"{kind:10} {n:>7} {n / kinds.total():.1%}")
    unseen = sum(kinds[k] for k in ("Propagate", "Default", "LetElse", "Guard", "Caught", "Try"))
    print(f"{unseen / kinds.total():.1%} are ones textbook McCabe skips")

    print("\nover 50, by directory")
    homes = collections.defaultdict(list)
    for f in code:
        parts = f["file"].split("/")
        homes["/".join(parts[: 1 + (parts[0] in ("apps", "compiler", "pkg"))])].append(f["complexity"])
    for home, rows in sorted(homes.items(), key=lambda h: -sum(s > 50 for s in h[1]))[:16]:
        print(f"{home:20} {len(rows):>6} functions {sum(s > 50 for s in rows):>4} {share(rows, lambda s: s > 50)}")

    print("\nhighest")
    for f in sorted(code, key=lambda f: -f["complexity"])[:20]:
        src = open(f"{sys.argv[2]}/{f['file']}", "rb").read()
        lines = src.count(b"\n", *f["body"]) + 1
        most = collections.Counter(d["choice"].split(".")[1] for d in f["decisions"]).most_common(3)
        print(f"{f['complexity']:>4} {lines:>5} lines  {f['name']}  {', '.join(f'{n} {k}' for k, n in most)}")

    flat = [f for f in code if f["complexity"] > 50 and sum(d["choice"] == "Choice.Arm" for d in f["decisions"]) > 0.9 * (f["complexity"] - 1)]
    print(f"\n{len(flat)} over 50 are nearly all match arms:", *(f"{f['name']} {f['complexity']}" for f in sorted(flat, key=lambda f: -f["complexity"])))


if __name__ == "__main__":
    main()
