#!/usr/bin/env python3
"""
Compute mean/variance of terminal states by running the patched C++ aleae executable and parsing its output.

Usage:
  python3 hw1b_meanvar.py --exe ./aleae_steps --state hw1b.in --rxn hw1b.r --trials 200000 --steps 7

Requires:
  - Your C++ executable must print per-trial terminal state lines in the format:
      terminal [a, b, c, ...]
    (enabled by verbosity bit PRINT_TERMINAL == 2).
"""
from __future__ import annotations
import argparse, subprocess, re, sys, math
from typing import List

TERM_RE = re.compile(r'^terminal\s+\[(.*)\]\s*$')

def parse_terminal(line: str) -> List[float]:
    m = TERM_RE.match(line.strip())
    if not m:
        raise ValueError("Not a terminal line")
    inside = m.group(1).strip()
    if not inside:
        return []
    return [float(x.strip()) for x in inside.split(",")]

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--rxn", required=True)
    ap.add_argument("--trials", type=int, required=True)
    ap.add_argument("--steps", type=int, required=True)
    ap.add_argument("--seed", type=int, default=None, help="Optional: if you add seeding in C++ later.")
    args = ap.parse_args()

    # time=-1 => ignore time; steps limits events
    cmd = [args.exe, args.state, args.rxn, str(args.trials), "-1", "2", str(args.steps)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)

    n = 0
    mean = None
    m2 = None  # sum of squares of differences (Welford)
    for line in proc.stdout:  # type: ignore
        if line.startswith("terminal ["):
            x = parse_terminal(line)
            if mean is None:
                mean = [0.0]*len(x)
                m2 = [0.0]*len(x)
            n += 1
            for i,xi in enumerate(x):
                delta = xi - mean[i]
                mean[i] += delta / n
                m2[i] += delta * (xi - mean[i])

    out, err = proc.communicate()
    if proc.returncode != 0:
        sys.stderr.write(err)
        return proc.returncode

    if n == 0 or mean is None or m2 is None:
        print("No terminal lines parsed. Did you compile the patched version and run with verbosity=2?")
        return 2

    var = [m2[i]/(n-1) if n>1 else float("nan") for i in range(len(mean))]
    print(f"Parsed trials: {n}")
    print("mean:", ", ".join(f"{v:.6f}" for v in mean))
    print("var :", ", ".join(f"{v:.6f}" for v in var))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
