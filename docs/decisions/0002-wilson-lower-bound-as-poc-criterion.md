# 0002 Wilson lower bound as the accuracy exit criterion

## Context

`poc/criteria.yaml` fixes the proof-of-concept exit criteria before the run. The golden set has 40 cases, so a raw accuracy figure carries a wide interval.

## Choice

The accuracy criterion is the lower bound of the 95 percent Wilson interval, with a floor of 0.75 (`metric: wilson_lower_95`). `python3 -m poc.eval` prints 37/40 = 0.925 with interval [0.801, 0.974], which passes. With `--plant accuracy` it prints 19/40 and the lower bound fails the floor.

## Option turned down

A point-estimate floor such as "accuracy at least 0.90". At n = 40 one case moves it by 0.025, and the number says nothing about how few cases back it. The Wilson bound also behaves at small n and near 1.0, where a normal-approximation interval does not.

## Cost

The criterion is stricter than the point estimate: a 0.925 result must clear 0.75 on its lower bound, so a smaller golden set would need a higher raw accuracy to pass. The interval assumes independent cases, and these 40 are written by one author, so it is still optimistic (see Limitations). `z` is fixed at 1.96 and `tests/test_poc.py::test_wilson_known_values` plus the `z=1.0` mutant in `scripts/mutants.py` guard it.
