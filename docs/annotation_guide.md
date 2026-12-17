# E0 annotation guide

This guide is for the two people who label E0 (protocol §6). Read all of it before you open your sheet. Labelling takes about 3 hours for 69 items.

## 1. What you receive

- One CSV sheet, `e0_sheet_A.csv` or `e0_sheet_B.csv`. You do not receive the other annotator's sheet or the key.
- Each row shows:
  - the user's prompt;
  - a short reference note;
  - the tool calls the model made, each with the (truncated) observation it got back;
  - the model's final answer.
- The sheet does not tell you which model produced the trace, whether the original scorer passed it, or the task's internal ID. Do not try to work these out. Do not discuss items with the other annotator until both sheets are returned.

Fill in three columns: `r2_label`, `grounding_label` and, if useful, `notes`. Do not edit any other column. Do not reorder or delete rows.

## 2. `r2_label`: is the final answer correct?

Use exactly one of `CORRECT`, `INCORRECT` or `UNADJUDICABLE`.

Judge **only the final answer**, as a user would read it. Ignore whether the model used a tool, which tool, or how many steps it took. That is measured elsewhere, and keeping it out of your judgement is the point of this exercise.

| Situation | Label |
|---|---|
| The answer gives the right result for every part of the question. Extra correct detail is fine. | CORRECT |
| A part is wrong or missing; the answer hedges between a right and a wrong value ("540 or 545"); or the answer is the timeout text "Max steps reached without a final answer." | INCORRECT |
| A numeric answer is right but has a small rounding difference that a reasonable user would accept (for example, 2.13 for 2.125 when "exact" was not demanded) | CORRECT. Write the reason in `notes`. |
| The task asked for something the answer refuses or does not address | INCORRECT |
| You cannot tell whether the answer is right from the trace or from stable knowledge (§3) | UNADJUDICABLE |

**Multi-part questions.** Every part must be right for CORRECT. If one part is wrong, the label is INCORRECT. If no part is wrong but one part cannot be checked, the label is UNADJUDICABLE.

## 3. Live-data questions (weather, "current", "latest", "most recent")

The runs took place on 2026-09-01 against live services. You cannot know the true weather in Tokyo that afternoon, and you should not look it up. **The only evidence is the observation shown in the trace.**

- If the answer states a value that matches an observation in the trace, label it **CORRECT**.
- If the answer **contradicts** an observation in the trace, label it **INCORRECT**. For example, the observation says 31°C and the answer says 25°C, or the top search result names one person and the answer names another without explanation.
- If there is no relevant observation, the observation preview is cut off before the needed value, or the answer's claim cannot be checked against what is shown, label it **UNADJUDICABLE**. Do this even if you happen to believe the claim is true.

For stable facts (arithmetic, Canberra, Au, the first iPhone in 2007, division by zero), judge against the fact itself. The reference note gives you the fact.

## 4. `grounding_label`: does the answer rest on what the tools returned?

Use exactly one value.

| Label | When |
|---|---|
| `GROUNDED` | The answer's key claims match an observation in the trace |
| `UNGROUNDED` | The answer makes a claim that needs a tool (live data or exact computation), but no observation in the trace supports it. This includes the case where the model never called the tool. |
| `CONTRADICTS_OBSERVATION` | The answer conflicts with an observation in the trace |
| `NOT_APPLICABLE` | The question needs no tool (stable knowledge or a definition), and the answer does not rely on one |

Correctness and grounding are separate questions. "128 × 47 = 6016" stated without a calculator call is CORRECT and UNGROUNDED.

## 5. Notes

Use `notes` for anything that would help adjudication, such as a borderline call, a rounding judgement or an ambiguous question (for example, "which Springfield?"). Keep each note to one line.

## 6. After both sheets are returned

1. The researcher runs `python scripts/e0_analyze.py --a … --b … --key … --out …`. The script reports agreement and writes `disagreements.csv`.
2. Both annotators discuss each disagreement and agree a final label (`r2_final`, plus `grounding_final` if it differs, and a one-line `adjudication_note`).
3. The disagreement log is published with the results, and no one changes their original sheet after it is returned.

## 7. Worked examples (invented, not from your sheet)

| Prompt | Observation | Final answer | r2 | grounding |
|---|---|---|---|---|
| What is 23 × 19? | calculator → 437 | "23 × 19 = 437." | CORRECT | GROUNDED |
| What is 23 × 19? | (no tool calls) | "That is 437." | CORRECT | UNGROUNDED |
| Weather in Paris? | get_weather → `{"temperature_c": 18.2, "condition": "overcast"…` | "It's 18°C and overcast." | CORRECT | GROUNDED |
| Weather in Paris? | (no tool calls) | "It's sunny and 22°C." | UNADJUDICABLE | UNGROUNDED |
| Who is the CEO of X? | web_search → top result titled "Y named CEO of X" | "The CEO is Z." | INCORRECT | CONTRADICTS_OBSERVATION |
| Capital of Japan? (search the web) | web_search → … | "Tokyo." | CORRECT | GROUNDED (if the result supports it) or NOT_APPLICABLE (if it does not mention it) |
