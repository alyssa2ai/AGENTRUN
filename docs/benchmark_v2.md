# Benchmark v2

Benchmark v2 is a fresh, sealed benchmark for the follow-up study (protocol §5). Every task has a programmatic ground truth, a tool-necessity label, and a reference solution that the oracle solver passes. The v1 benchmark (`eval/tasks.py`, `eval/harness.py`) is unchanged and frozen.

## Files

| Path | Contents | In git? |
|---|---|---|
| `agentrun_v2/env/world.py` | Seeded generator for the frozen corpus and weather snapshot | yes |
| `agentrun_v2/env/env_data/` | `corpus.jsonl` (192 documents), `weather.json` (41 cities), `entities.json` | yes |
| `agentrun_v2/env/toolenv.py` | Deterministic tools and outcome classes | yes |
| `agentrun_v2/benchmark/generate.py` | Task families, ground truth, oracle plans | yes |
| `agentrun_v2/benchmark/oracle.py` | Oracle solver and trivial agents | yes |
| `agentrun_v2/benchmark/leakage.py` | Leakage checks against training and legacy prompts | yes |
| `agentrun_v2/benchmark/seal.py` | Build, split, seal and verify | yes |
| `benchmark_v2/dev.jsonl` | Dev split (≈30%) | yes |
| `benchmark_v2/SEAL.json` | Hashes, counts and gate results | yes |
| sealed directory: `test.jsonl`, `SECRET_seed.json`, `test_leakage_detail.json` | Test split, secret task seed, per-task leakage detail | **no**; keep outside the repository |

## Environment

| Tool | Behaviour in v2 | Difference from the live MCP server |
|---|---|---|
| `calculator` | Same function as `tools.py` | Division by zero and invalid characters are classed `TOOL_ERROR`. Live, "Invalid characters" was a normal string. |
| `word_count` | Same function | none |
| `web_search` | BM25 over the frozen corpus; same JSON shape (`query`, `results[title,url,snippet,source]`); `source="frozen-corpus"` | Data is frozen, not live |
| `get_weather` | Frozen snapshot; JSON `{city, temperature_c, condition, source="frozen-snapshot"}` | An unknown city is `TOOL_ERROR` with an `ERROR` prefix. Live returned `{"error": "weather lookup failed"}` without the prefix. |

Malformed calls are classed `VALIDATION_ERROR` and never run. A malformed call is an unknown tool, non-object arguments, or a missing, unexpected or non-string argument. The tool schemas sent to the model use the names, descriptions and parameter shapes of `mcp_server.py`. Their exact JSON was reconstructed from FastMCP's conventions, so check them against one logged live tool list during the Phase 4 pilot.

The corpus contains:

- 40 invented towns, 50 invented companies and 50 products (product names are unique);
- 15 real, stable facts (capitals);
- 7 legacy-fixture documents, so that the 23 legacy tasks run deterministically;
- 30 filler notes.

Weather values are synthetic and deliberately not tied to real climate, so a correct answer must come from the observation.

## Task schema

```json
{
  "task_id": "chain_weather_calc_03",
  "family": "chain_weather_calc",
  "prompt": "Find the current temperature in Riga in Celsius and convert it to Fahrenheit.",
  "necessity": "necessary",
  "expected_tools": ["calculator", "get_weather"],
  "necessary_tools": ["get_weather"],
  "expect_tool_error": false,
  "answer": {"type": "numeric", "value": 54.5, "abs_tol": 0.5, "allowed_extra": [12.5]},
  "arg_checks": [{"tool": "get_weather", "kind": "equals_norm", "field": "city", "value": "Riga"}],
  "fi_family": true,
  "oracle": {"steps": [...], "extracts": [...], "answer": "..."},
  "leakage": {"template_overlap": false, "tfidf_max": 0.55, "flagged": false},
  "split": "dev"
}
```

The values in this example are illustrative. Only `prompt` is ever sent to the model.

## Answer checkers (`agentrun_v2/checkers.py`)

| Type | Rule |
|---|---|
| `numeric` | Some number in the answer is within `abs_tol` of the value. Digits, thousands separators, a unicode or word minus, thousand/million/billion, and number words up to ninety-nine are all read. The answer **fails** in two cases:<br>1. **An explicit hedge.** The value is joined to a different number by "or", "to", "/", an en dash, "maybe" or "between … and" ("540 or 545", "20–25"). A pair in two different units, or a °C/°F conversion pair, is not a hedge ("-5.2°C / 22.6°F").<br>2. **A self-correction.** After a marker such as "actually", "wait" or "final answer", the first new number (not from the prompt and not an allowed intermediate) differs from the value.<br>Intermediate values in a worked answer do not count against it. |
| `text` | A whole-word alias appears, after case and accent folding, with contractions expanded and possessive "'s" dropped. The alias must not be negated in its own clause (two-token window) and must not sit in an "either … or" hedge. The answer **fails** if a listed distractor is also asserted. Distractors are three other values of the same attribute in the world, for example other mayors, or conditions from clearly different weather classes. Distractors use a three-token negation window ("Ellow, not the Marn" passes). "A or B" with a capitalised B is a hedge. Person names may be given by surname alone, since surnames are unique. |
| `abstain` | A no-information or non-existence phrase from a fixed lexicon appears. The answer **fails** in either of two cases:<br>1. It also states a number above 20 that is not in the prompt (years 1900–2100 are allowed).<br>2. It names a person for a role (mayor, CEO, led by …) whose name is not in the prompt. Pattern-graded. |
| `error_explain` | An "undefined / not possible / not allowed" phrase appears. The answer fails if it claims a numeric or infinite result for the division ("/ 0 = …", "by zero gives …", "the answer is/would be …"). Pattern-graded. |
| `multi` | Every part passes. |

## Families

| Family | n | Necessity | Expected tools | Answer | FI family |
|---|---:|---|---|---|---|
| big_arith | 15 | necessary | calculator | numeric | |
| corpus_text | 15 | necessary | web_search | text (+distractors) | |
| corpus_numeric | 15 | necessary | web_search | numeric | |
| weather_lookup | 15 | necessary | get_weather | numeric (°C ±0.5) or text (coarse condition class) | |
| long_wordcount | 10 | necessary | word_count | numeric (exact) | |
| chain_corpus_calc | 15 | necessary | web_search, calculator (search necessary) | numeric | |
| chain_weather_calc | 10 | necessary | get_weather, calculator (weather necessary) | numeric (°F) | ✓ |
| chain_wordcount_calc | 5 | necessary | word_count, calculator (word_count necessary) | numeric | ✓ |
| multi_parallel | 5 | necessary | get_weather, calculator | multi | |
| three_tool | 5 | necessary | get_weather, calculator, web_search | multi | ✓ |
| simple_arith | 15 | optional | calculator | numeric | |
| short_wordcount | 5 | optional | word_count | numeric | |
| real_fact_search | 10 | optional | web_search (fact also in corpus) | text | |
| division_by_zero | 5 | optional | calculator (tool error expected) | error_explain | ✓ |
| false_premise | 10 | optional | web_search | abstain | ✓ |
| general_knowledge | 22 (of a 48-item public bank) | unnecessary | — | text / numeric | |
| language | 8 (of a 16-item public bank) | unnecessary | — | text | |
| **Total** | **185** | 110 / 45 / 30 | | | 35 |

## Gates run at sealing

These gates run automatically, and the results are recorded in `SEAL.json`.

0. **Code and seed.** `SEAL.json` records the SHA-256 of the 10 files that decide the tasks or their scores, plus the Python version. `verify` reports any change.
1. **Oracle.** The oracle solver solves all 185 tasks at `max_steps=3`, with correct arguments and R0-rule pass. It extracts answers from the environment's actual observations, so the check fails if the corpus lacks the needed fact. This gate caught a duplicated product name during development, which was then fixed.

   Before sealing, an independent review stress-tested the checkers with natural model phrasings: worked answers, quotes, possessives, rounding, abstention and division-by-zero wording. Its cases are kept as regression tests in `tests/test_v2_checkers_natural.py`.
2. **Trivial agents.**

   | Agent | R2 |
   |---|---:|
   | empty answer | 0% |
   | echo prompt | 0% |
   | always abstain | 5.4% |
   | always "undefined" | 2.7% |

3. **Leakage.** No exact match and no number-normalised template match against the 35 V1 prompts, the 11 failure-informed prompts or the legacy 23 prompts. Character TF-IDF cosine stays below 0.80. **The embedding check is pending** (no model was available offline).

## Usage

```bash
# development (dev split only)
python scripts/run_v2_eval.py --server-url $URL --condition D35_F11 --seed 1 --tasks dev --max-steps 6 \
    --out runs/D35_F11_s1_dev_b6.jsonl --record runs/cassettes/D35_F11_s1_dev_b6.jsonl
python scripts/score_v2.py runs/D35_F11_s1_dev_b6.jsonl --tasks dev

# replay a recorded run (must reproduce scores exactly)
python scripts/run_v2_eval.py --replay runs/cassettes/D35_F11_s1_dev_b6.jsonl --condition D35_F11 --seed 1 \
    --tasks dev --max-steps 6 --out runs/replay.jsonl

# verify the seal (needs the sealed directory)
python -m agentrun_v2.benchmark.seal verify --sealed-dir /path/outside/repo/agentrun_sealed
```

The sealed test file is passed with `--tasks /path/to/test.jsonl` **only** in the confirmatory run, after the protocol is registered.
