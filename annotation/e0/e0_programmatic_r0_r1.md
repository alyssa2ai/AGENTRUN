# E0, programmatic part: R0 (original scorer) vs R1 (content-only)

Generated from the committed traces in results/eval_results_{base,v1,v2}.json by agentrun_v2/e0.py.
R0 recomputed from the stored traces matches all 69 committed outcomes (tests/test_e0.py). R2 (human-adjudicated
correctness) is not yet available. **Descriptive only, N=1 per condition. This is motivation, not a result.**

| Condition | n | R0 pass | R1 pass | R1 fail | R1 unadjudicable | R0 FAIL, R1 PASS | R0 PASS, R1 FAIL |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 23 | 22 | 15 | 0 | 8 | 1 | 0 |
| v1 | 23 | 18 | 13 | 2 | 8 | 2 | 0 |
| v2 | 23 | 23 | 15 | 0 | 8 | 0 | 0 |

## Items where R0 and R1 disagree, or R0 fails

| Condition | Task | R0 | R1 | Called expected tools |
|---|---|---|---|---|
| base | `adversarial_division_by_zero` | FAIL | PASS | False |
| v1 | `adversarial_division_by_zero` | FAIL | PASS | False |
| v1 | `adversarial_false_premise` | FAIL | FAIL | True |
| v1 | `chain_weather_then_calc` | FAIL | UNADJUDICABLE | False |
| v1 | `multi_three_tools` | FAIL | FAIL | True |
| v1 | `multi_wordcount_calc` | FAIL | PASS | False |

R1 is UNADJUDICABLE for the 8 tasks without a content predicate (7 tool-only tasks plus `no_tool_needed_2`).
Excluding those, Base fails no content check, V1 fails 2 (`adversarial_false_premise`, `multi_three_tools`) and V2 fails none:
the V1 vs V2 gap shrinks from 5 tasks under R0 to 2 under R1. Of the six R0 failures in Base and V1, five are on
content-checked tasks, and three of those five had a final answer that passes the content check; they failed only
on the tool requirement.
