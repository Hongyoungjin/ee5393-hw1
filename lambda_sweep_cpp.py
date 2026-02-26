#!/usr/bin/env python3
"""
Run lambda MOI sweep using the provided C++ aleae executable (recommended for HW correctness).

Supports two modes:
  - time-limited (default): pass a finite time limit (e.g., 20000)
  - until-threshold: run with time=-1 and (optionally) a max step cap if using aleae_steps

It parses stdout lines like:
  cI2 >= 145: 123 (6.1500%)
  Cro2 >= 55: 1800 (90.0000%)

and produces a CSV summary.

Examples:
  # Time-limited (robust)
  python3 lambda_sweep_cpp.py --exe ./aleae --infile lambda.in --rfile lambda.r --mode time --time 20000 --trials 2000 --moi 1 10

  # Until-threshold (can be slow). If you have aleae_steps (with [steps] arg), cap steps:
  python3 lambda_sweep_cpp.py --exe ./aleae_steps --infile lambda.in --rfile lambda.r --mode until --steps 2000000 --trials 500 --moi 1 10
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple, Optional, List


THRESH_RE = re.compile(
    r'^\s*(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?P<op>>=|<=|<|>)\s*(?P<thr>\d+)\s*:\s*(?P<count>\d+)\s*\('
)

@dataclass
class RunResult:
    moi: int
    trials: int
    time_limit: int
    steps_cap: Optional[int]
    stealth_count: int
    hijack_count: int
    neither_count: int
    raw_lines: List[str]

def load_lambda_in(path: Path) -> List[str]:
    txt = path.read_text().splitlines()
    if not txt:
        raise ValueError(f"Empty infile: {path}")
    return txt

def set_moi(lines: List[str], moi: int) -> List[str]:
    out = []
    found = False
    for ln in lines:
        parts = ln.split()
        if len(parts) >= 3 and parts[0] == "MOI":
            # Preserve format: MOI <value> <thr-op> <thr>  or MOI <value> N
            # The provided lambda.in uses: MOI 6 N
            out.append(f"MOI {moi} " + " ".join(parts[2:]))
            found = True
        else:
            out.append(ln)
    if not found:
        raise ValueError("Could not find a line starting with 'MOI' in lambda.in")
    return out

def parse_threshold_counts(stdout: str) -> Dict[Tuple[str,str,int], int]:
    counts: Dict[Tuple[str,str,int], int] = {}
    for ln in stdout.splitlines():
        m = THRESH_RE.match(ln)
        if not m:
            continue
        name = m.group("name")
        op = m.group("op")
        thr = int(m.group("thr"))
        cnt = int(m.group("count"))
        counts[(name, op, thr)] = cnt
    return counts

def run_one(
    exe: str,
    infile_template: Path,
    rfile: Path,
    trials: int,
    mode: str,
    time_limit: int,
    steps_cap: Optional[int],
    verbosity: int,
    moi: int,
    workdir: Path,
) -> RunResult:
    base_lines = load_lambda_in(infile_template)
    mod_lines = set_moi(base_lines, moi)

    tmp_in = workdir / f"_lambda_MOI{moi}.in"
    tmp_in.write_text("\n".join(mod_lines) + "\n")

    # Build argv. Original aleae: <in> <r> <trials> <time> <verbosity>
    # Patched aleae_steps: same + [steps]
    argv = [exe, str(tmp_in), str(rfile), str(trials)]
    if mode == "time":
        argv += [str(time_limit)]
    elif mode == "until":
        argv += ["-1"]
    else:
        raise ValueError(f"Unknown mode: {mode}")
    argv += [str(verbosity)]
    if steps_cap is not None:
        argv += [str(steps_cap)]

    p = subprocess.run(argv, capture_output=True, text=True)
    out = (p.stdout or "") + ("\n" + p.stderr if p.stderr else "")
    if p.returncode != 0:
        raise RuntimeError(f"Run failed (MOI={moi}) rc={p.returncode}\nCommand: {' '.join(argv)}\n---- output ----\n{out}")

    counts = parse_threshold_counts(p.stdout or "")

    # In lambda.in provided, thresholds are:
    #   cI2 0 GE 145  -> printed as cI2 >= 145
    #   Cro2 0 GE 55  -> printed as Cro2 >= 55
    # But some builds print "GE" instead of ">="; we handle both by searching keys.
    def get_cnt(var: str, thr: int) -> int:
        # try >=
        for op in (">=", "GE"):
            key = (var, op, thr)
            if key in counts:
                return counts[key]
        # if not present, try any op with same var/thr
        for (name, op, t), c in counts.items():
            if name == var and t == thr:
                return c
        return 0

    stealth = get_cnt("cI2", 145)
    hijack  = get_cnt("Cro2", 55)
    neither = trials - stealth - hijack
    if neither < 0:
        # Shouldn't happen, but be robust
        neither = 0

    return RunResult(
        moi=moi,
        trials=trials,
        time_limit=(time_limit if mode == "time" else -1),
        steps_cap=steps_cap,
        stealth_count=stealth,
        hijack_count=hijack,
        neither_count=neither,
        raw_lines=p.stdout.splitlines(),
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default="./aleae", help="Path to C++ executable (./aleae or ./aleae_steps)")
    ap.add_argument("--infile", default="lambda.in", help="lambda.in template")
    ap.add_argument("--rfile", default="lambda.r", help="lambda.r file")
    ap.add_argument("--mode", choices=["time", "until"], default="time",
                    help="time: run with finite time limit; until: run with time=-1 (may be slow)")
    ap.add_argument("--time", type=int, default=20000, help="Time limit when --mode time")
    ap.add_argument("--steps", type=int, default=None,
                    help="Optional max step cap (only works if executable accepts an extra [steps] arg, e.g., aleae_steps)")
    ap.add_argument("--trials", type=int, default=2000, help="Trials per MOI (default)")
    ap.add_argument("--trials_moi1", type=int, default=None, help="Override trials for MOI=1 (often slower)")
    ap.add_argument("--verbosity", type=int, default=0, help="Pass-through verbosity to aleae")
    ap.add_argument("--moi", nargs=2, type=int, metavar=("MIN", "MAX"), default=[1, 10], help="MOI range inclusive")

    ap.add_argument("--out", default="lambda_sweep_results.csv", help="Output CSV file")
    ap.add_argument("--workdir", default=".", help="Working directory for temp inputs/output")

    args = ap.parse_args()

    exe = args.exe
    infile = Path(args.workdir) / args.infile
    rfile = Path(args.workdir) / args.rfile
    workdir = Path(args.workdir)

    if not infile.exists():
        raise FileNotFoundError(f"infile not found: {infile}")
    if not rfile.exists():
        raise FileNotFoundError(f"rfile not found: {rfile}")

    moi_min, moi_max = args.moi
    results: List[RunResult] = []

    # Quick guard: if mode=until and steps not provided and exe looks like ./aleae (no steps),
    # warn user that it may run extremely long.
    if args.mode == "until" and args.steps is None:
        print("[warn] --mode until without --steps can run extremely long for small MOI.", file=sys.stderr)
        print("       If you compiled aleae_steps, consider adding: --steps 2000000 (or larger).", file=sys.stderr)

    # Run sweep
    for moi in range(moi_min, moi_max + 1):
        t = args.trials_moi1 if (moi == 1 and args.trials_moi1 is not None) else args.trials
        res = run_one(
            exe=exe,
            infile_template=infile,
            rfile=rfile,
            trials=t,
            mode=args.mode,
            time_limit=args.time,
            steps_cap=args.steps,
            verbosity=args.verbosity,
            moi=moi,
            workdir=workdir,
        )
        results.append(res)

        p_s = res.stealth_count / res.trials
        p_h = res.hijack_count / res.trials
        p_n = res.neither_count / res.trials
        print(f"MOI={moi:2d} trials={res.trials:6d}  P(stealth)={p_s:.4f}  P(hijack)={p_h:.4f}  P(neither)={p_n:.4f}")

    # Write CSV
    out_path = workdir / args.out
    lines = ["MOI,trials,mode,time,steps_cap,stealth_count,hijack_count,neither_count,P_stealth,P_hijack,P_neither"]
    for r in results:
        mode = args.mode
        t = r.time_limit
        sc = "" if r.steps_cap is None else str(r.steps_cap)
        ps = r.stealth_count / r.trials
        ph = r.hijack_count / r.trials
        pn = r.neither_count / r.trials
        lines.append(f"{r.moi},{r.trials},{mode},{t},{sc},{r.stealth_count},{r.hijack_count},{r.neither_count},{ps:.8f},{ph:.8f},{pn:.8f}")
    out_path.write_text("\n".join(lines) + "\n")
    print(f"\nWrote: {out_path}")

if __name__ == "__main__":
    main()
