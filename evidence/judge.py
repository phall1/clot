#!/usr/bin/env python3
"""Does a higher score mean harder to read? `judge.py BLOOD_REPO CLOT`, with BLOOD_REPO at v0.0.22.

`judged.tsv` holds 700 random pairs of functions of the same size. A language model saw each pair
in both orders and was asked: "Both are functions in the Blood language. For an experienced
engineer reading each one for the first time, with no other context, which function takes more
effort to understand correctly?" The last two columns are how likely it made the function shown
first the harder one. A model is not a person: read this as a weak second opinion.
"""
import os, sys

import numpy as np

from study import metrics, score


def main():
    pairs = [line.rstrip("\n").split("\t") for line in open(os.path.join(os.path.dirname(__file__), "judged.tsv"))]
    os.chdir(sys.argv[1])
    wanted = {(p[i], p[i + 1]) for p in pairs for i in (0, 2)}
    functions = {(f["file"], f["name"]): f for f in score(sys.argv[2], ".") if (f["file"], f["name"]) in wanted}
    measured = {key: metrics((key[0], [f]))[0] for key, f in functions.items()}
    harder = np.array([(float(p[4]) + 1 - float(p[5])) / 2 for p in pairs])
    sure = abs(harder - 0.5) > 0.2
    print(f"{len(pairs)} pairs; averaged over both orders, the model leaned clearly one way on {sure.sum()}\n")
    rng = np.random.default_rng(1)
    draws = rng.integers(0, sure.sum(), (2000, sure.sum()))
    for name in measured[pairs[0][0], pairs[0][1]]:
        gap = np.array([measured[p[0], p[1]][name] - measured[p[2], p[3]][name] for p in pairs])
        agree = np.where(gap == 0, 0.5, (gap > 0) == (harder > 0.5))[sure]
        low, high = np.percentile(agree[draws].mean(axis=1), [2.5, 97.5])
        print(f"{name:16} agrees {agree.mean():.3f}, 95% {low:.3f} to {high:.3f}")


if __name__ == "__main__":
    main()
