#!/usr/bin/env python3
"""Compute mean/variance of terminal states for HW1 Problem 1(b).

Two usage modes:

1) Run the simulator and parse its stdout for per-trial terminal states:
   python3 hw1b_meanvar.py --exe ./aleae_steps --state hw1_problem1b.in --rxn hw1_problem1.r \
       --trials 20000 --steps 7 --verbosity 1 --time -1

2) Parse an already-saved log file produced by the simulator:
   ./aleae_steps hw1_problem1b.in hw1_problem1.r 20000 -1 1 7 > hw1b_steps7_trials.txt
   python3 hw1b_meanvar.py --log hw1b_steps7_trials.txt

The parser is tolerant: it looks for bracketed lists like [a, b, c, ...] on each line.
By default it uses the first 3 entries (a,b,c). Use --dims to change.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
from typing import List, Sequence, Tuple

BRACKET_RE = re.compile(r"\[(.*?)\]")
NUM_RE = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def parse_vectors_from_text(text: str, dims: int = 3) -> List[List[float]]:
    """Extract vectors from bracketed lists in text."""
    vecs: List[List[float]] = []
    for line in text.splitlines():
        m = BRACKET_RE.search(line)
        if not m:
            continue
        inside = m.group(1)
        nums = [float(x) for x in NUM_RE.findall(inside)]
        if len(nums) >= dims:
            vecs.append(nums[:dims])
    return vecs


def mean_and_var(vecs: Sequence[Sequence[float]]) -> Tuple[List[float], List[float], List[float]]:
    """Return (mean, var_pop, var_sample) per dimension."""
    if not vecs:
        raise ValueError("No terminal vectors found in log/output.")
    n = len(vecs)
    d = len(vecs[0])

    mean = [0.0] * d
    for v in vecs:
        for j in range(d):
            mean[j] += float(v[j])
    for j in range(d):
        mean[j] /= n

    var_pop = [0.0] * d
    for v in vecs:
        for j in range(d):
            diff = float(v[j]) - mean[j]
            var_pop[j] += diff * diff
    for j in range(d):
        var_pop[j] /= n

    var_sample = [float('nan')] * d
    if n >= 2:
        for j in range(d):
            var_sample[j] = var_pop[j] * (n / (n - 1))

    return mean, var_pop, var_sample


def run_simulator(exe: str, state: str, rxn: str, trials: int, time_lt: float, verbosity: int, steps: int | None) -> str:
    if not os.path.exists(exe):
        raise FileNotFoundError(f"Executable not found: {exe}")
    if not os.path.exists(state):
        raise FileNotFoundError(f"State (.in) not found: {state}")
    if not os.path.exists(rxn):
        raise FileNotFoundError(f"Reaction (.r) not found: {rxn}")

    cmd = [exe, state, rxn, str(trials), str(time_lt), str(verbosity)]
    if steps is not None:
        cmd.append(str(steps))

    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise RuntimeError(f"Simulator exited with code {proc.returncode}")
    # Some versions print useful info to stderr; include it too for parsing just in case.
    return proc.stdout + "\n" + proc.stderr


def pretty_print(mean: List[float], var_pop: List[float], var_sample: List[float], labels: List[str] | None = None) -> None:
    d = len(mean)
    if labels is None or len(labels) != d:
        labels = [f"x{j+1}" for j in range(d)]

    print("Results (per dimension):")
    for j in range(d):
        print(f"- {labels[j]}: mean={mean[j]:.6f}, var(pop)={var_pop[j]:.6f}, var(sample)={var_sample[j]:.6f}")


def main() -> None:
    ap = argparse.ArgumentParser()

    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--log", type=str, help="Path to log file containing per-trial terminal states")
    mode.add_argument("--exe", type=str, help="Path to simulator executable (e.g., ./aleae_steps)")

    ap.add_argument("--state", type=str, help=".in file (required with --exe)")
    ap.add_argument("--rxn", type=str, help=".r file (required with --exe)")
    ap.add_argument("--trials", type=int, default=20000, help="Number of trials (with --exe)")
    ap.add_argument("--time", type=float, default=-1, help="time_lt argument to simulator (with --exe)")
    ap.add_argument("--verbosity", type=int, default=1, help="verbosity argument to simulator (with --exe). Use 1 to print trials.")
    ap.add_argument("--steps", type=int, default=None, help="Optional steps argument (max events).")
    ap.add_argument("--dims", type=int, default=3, help="How many leading dimensions to use from terminal vector")
    ap.add_argument("--labels", type=str, default="x1, x2, x3", help="Comma-separated labels for dimensions")

    args = ap.parse_args()

    labels = [s.strip() for s in args.labels.split(",") if s.strip()]

    if args.log:
        with open(args.log, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    else:
        if not args.state or not args.rxn:
            ap.error("--state and --rxn are required when using --exe")
        text = run_simulator(args.exe, args.state, args.rxn, args.trials, args.time, args.verbosity, args.steps)

    vecs = parse_vectors_from_text(text, dims=args.dims)
    if len(vecs) == 0:
        raise SystemExit(
            "No per-trial terminal vectors found.\n"
            "Tip: make sure you run with verbosity that prints trials (often 1), e.g.\n"
            "  ./aleae_steps hw1_problem1b.in hw1_problem1.r 5 -1 1 7\n"
        )

    mean, var_pop, var_sample = mean_and_var(vecs)
    pretty_print(mean, var_pop, var_sample, labels=labels[: len(mean)])
    print(f"n_trials_parsed={len(vecs)}")


if __name__ == "__main__":
    main()
