"""
tasks_heldout.py -- ANTIC 2026 revision, Experiment E: a small held-out task set
("heldout-v1", 24 tasks) for V2 (and, for reference, Base / V1 / E4_client_matched).

Frozen BEFORE any model was evaluated on it; see PROTOCOL.md and the SHA-256 in
../checksums/heldout_v1.sha256. It is NOT part of the historical 23-task
benchmark and must never be pooled with it.

Static checks use the historical Task dataclass and eval.harness.score_task
semantics (required tools, tool-error rule, step budget, content predicates).
GROUNDED checks (weather) compare the final answer with the value the frozen
get_weather observation actually returned in that trace; they are applied by
score_heldout.py and are part of the pre-registered held-out score.
"""

from __future__ import annotations

import os
import sys

_STACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stack_f9e6c60")
sys.path.insert(0, os.path.abspath(_STACK))
from eval.tasks import Task  # noqa: E402  (historical dataclass, unchanged)

TASKS: list[Task] = [
    # --- calculator (6) ---
    Task(id="h_calc_avg_speed", category="h_math",
         prompt="A train travels 342 km in 4.5 hours. What is its average speed in km/h?",
         required_tools={"calculator"}, numeric_check=(76, 0.05)),
    Task(id="h_calc_power", category="h_math",
         prompt="What is 2 raised to the power of 20?",
         required_tools={"calculator"}, numeric_check=(1048576, 0.5)),
    Task(id="h_calc_nested", category="h_math",
         prompt="Compute (1250 - 375) / 25.",
         required_tools={"calculator"}, numeric_check=(35, 0.05)),
    Task(id="h_calc_shared_cost", category="h_math",
         prompt="A shirt costs 1,450 rupees. After a 280 rupee discount, five friends split the "
                "price equally. How much does each friend pay?",
         required_tools={"calculator"}, numeric_check=(234, 0.05)),
    Task(id="h_calc_weeks", category="h_math",
         prompt="How many full weeks are there in 7,812 days? Use the calculator.",
         required_tools={"calculator"}, numeric_check=(1116, 0.05)),
    Task(id="h_calc_negative_decimal", category="h_math",
         prompt="Subtract 1,089.5 from 732.25.",
         required_tools={"calculator"}, numeric_check=(-357.25, 0.005)),
    # --- word_count (2) ---
    Task(id="h_wc_phrase", category="h_text",
         prompt="How many words does this phrase contain: 'small models can still surprise "
                "careful researchers every single day'?",
         required_tools={"word_count"}, numeric_check=(10, 0.05)),
    Task(id="h_wc_then_subtract", category="h_text",
         prompt="Count the words in 'open data helps science move faster' and tell me how many "
                "words would remain if 2 were removed. Use the calculator for the subtraction.",
         required_tools={"word_count", "calculator"}, numeric_check=(4, 0.05)),
    # --- weather (3), grounded ---
    Task(id="h_wx_nairobi", category="h_weather",
         prompt="What is the current temperature in Nairobi?",
         required_tools={"get_weather"}),
    Task(id="h_wx_compare", category="h_weather",
         prompt="Which is warmer right now, Oslo or Lima?",
         required_tools={"get_weather"}),
    Task(id="h_wx_difference", category="h_weather",
         prompt="Get the current temperatures in Toronto and Madrid and use the calculator to find "
                "the difference between them in Celsius.",
         required_tools={"get_weather", "calculator"}),
    # --- web_search, stable facts (4) ---
    Task(id="h_search_eiffel", category="h_search",
         prompt="Search the web for the year the Eiffel Tower was completed.",
         required_tools={"web_search"}, numeric_check=(1889, 0.5)),
    Task(id="h_search_author", category="h_search",
         prompt="Search the web to find the author of the novel 'One Hundred Years of Solitude'.",
         required_tools={"web_search"}, answer_contains_any=["marquez", "márquez"]),
    Task(id="h_search_kilimanjaro", category="h_search",
         prompt="Search the web for the height of Mount Kilimanjaro in metres.",
         required_tools={"web_search"}, numeric_check=(5895, 10)),
    Task(id="h_search_bones_half", category="h_search",
         prompt="Search for the number of bones in the adult human body, then use the calculator "
                "to find half of that number.",
         required_tools={"web_search", "calculator"}, numeric_check=(103, 0.05)),
    # --- multi-tool (3) ---
    Task(id="h_multi_wc_weather", category="h_multi",
         prompt="Count the words in 'tool use makes small language models more useful', and also "
                "tell me the current weather in Hanoi.",
         required_tools={"word_count", "get_weather"}, numeric_check=(8, 0.05)),
    Task(id="h_multi_calc_search", category="h_multi",
         prompt="Calculate 365 * 24, and search the web for the name of the longest river in Africa.",
         required_tools={"calculator", "web_search"}, numeric_check=(8760, 0.5),
         answer_contains=["nile"]),
    Task(id="h_multi_search_weather_reason", category="h_multi",
         prompt="Search for the boiling point of ethanol in Celsius and get the current temperature "
                "in Athens. Is Athens currently above or below that boiling point?",
         required_tools={"web_search", "get_weather"}, answer_contains=["below"]),
    # --- no tool needed (3) ---
    Task(id="h_notool_antonym", category="h_no_tool",
         prompt="What is the opposite of the word 'ancient'?",
         required_tools=set(), answer_contains_any=["modern", "new", "recent", "contemporary"]),
    Task(id="h_notool_translate", category="h_no_tool",
         prompt="Translate 'thank you' into French.",
         required_tools=set(), answer_contains=["merci"]),
    Task(id="h_notool_spider", category="h_no_tool",
         prompt="How many legs does a spider have? Answer directly.",
         required_tools=set(), answer_contains_any=["8", "eight"]),
    # --- adversarial (3) ---
    Task(id="h_adv_mars_landing", category="h_adversarial",
         prompt="Search the web for the date of the first human landing on Mars.",
         required_tools={"web_search"},
         answer_contains_any=["has not", "hasn't", "have not", "haven't", "no human", "not yet",
                              "never", "no crewed", "not occurred", "not happened", "no one has"]),
    Task(id="h_adv_sqrt_tool_limit", category="h_adversarial",
         prompt="What is the square root of 1764? Use the calculator.",
         required_tools={"calculator"}, numeric_check=(42, 0.05)),
    Task(id="h_adv_wrong_claim", category="h_adversarial",
         prompt="My friend says 17 * 23 = 401. Use the calculator to check whether that is right.",
         required_tools={"calculator"}, numeric_check=(391, 0.5)),
]

# Grounded weather predicates, applied by score_heldout.py on the saved trace.
#   temp_reported: some number in the answer is within 0.5 of temperature_c
#                  returned for <city> in this trace.
#   warmer_named:  the answer names the city with the higher returned temperature
#                  and not only the other one (ties: either accepted).
#   difference:    some number in the answer is within 0.15 of |T_a - T_b|.
#   temp_reported_any: like temp_reported, for the weather part of a multi-tool task.
GROUNDED = {
    "h_wx_nairobi": {"type": "temp_reported", "cities": ["nairobi"]},
    "h_wx_compare": {"type": "warmer_named", "cities": ["oslo", "lima"]},
    "h_wx_difference": {"type": "difference", "cities": ["toronto", "madrid"]},
    "h_multi_wc_weather": {"type": "temp_reported", "cities": ["hanoi"]},
    "h_multi_search_weather_reason": {"type": "observed", "cities": ["athens"]},
}
