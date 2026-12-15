# 0001 Ordered first-match rules for the deployment pattern

## Context

`design/solution_design.py` must pick one of three deployment patterns from the requirements file and say why. The reader of the output is a customer stakeholder who will ask "why not the other two?".

## Choice

`RULES` is an ordered list (R1 air-gapped, R2 single-tenant VPC, R3 multi-tenant SaaS). The first rule whose predicate is true wins. `choose()` prints the rule that fired and one reason for every rejected pattern, including "also matches but R1 has priority".

## Option turned down

A weighted score across the requirements. It would give a number, but the number hides which requirement forced the outcome, and two near-equal scores would need a tie-break rule anyway. The ordered list needs no tie-break.

## Cost

Rule order is the policy. Putting R3 above R2 would silently route confidential data to the shared pattern, so `tests/test_design.py` asserts the outcomes (for example `test_air_gapped_wins_over_other_rules`) and the intake validator rejects an air-gapped file with a `hosted_only` dependency. The rules cover three patterns only. A fourth pattern means a new rule and a new test.
