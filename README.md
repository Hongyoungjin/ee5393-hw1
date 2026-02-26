# EE 5395 HW 1

### Runnning the codes

```bash
# Compile
g++ -O2 -std=c++11 aleae_main_steps.cc aleae_stoch_steps.cc aleae_io_steps.cc -o aleae_steps

# Run 
./aleae_steps <state.in> <rxn.r> <trials> <time> <verbosity> [steps]
```

### Prob.1 (a)

```bash
./aleae_steps hw1_problem1b.in hw1_problem1.r 20000 -1 0
```

### Prob.1 (b): Calculate terminal state, mean and variance for each trial

```bash
./aleae_steps hw1_problem1b.in hw1_problem1.r 20000 -1 1 7 > hw1b_steps7_trials.txt
python3 hw1b_meanvar.py --exe ./aleae_steps --state hw1b.in --rxn hw1b.r --trials 200000 --steps 7
```