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
./aleae_steps hw1_problem1a.in hw1_problem1.r 20000 -1 0
```

### Prob.1 (b)
```bash
./aleae_steps hw1_problem1b.in hw1_problem1.r 20000 -1 1 7 > hw1b_steps7_trials.txt
python3 hw1b_meanvar.py --log hw1b_steps7_trials.txt
```

### Prob.2

```bash
python3 lambda_sweep_cpp.py --exe ./aleae_steps --infile lambda.in --rfile lambda.r \
  --mode until --steps 2000000 --trials 500 --trials_moi1 100 --moi 1 10
```

### Prob.3 (a)

```bash
./aleae hw3_mul_log.in hw3_mul_log.r 2000 100000 0
```

### Prob.3 (b)
```bash
./aleae hw3_exp_log.in hw3_exp_log.r 2000 20000 0
```