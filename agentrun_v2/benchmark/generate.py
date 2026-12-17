"""Generator for benchmark v2 (protocol §5).

Every task carries a programmatic ground truth, a tool-necessity label and
the tools a v1-style benchmark would conventionally require. Instantiation is
driven by a task seed; the seed used for the sealed release is kept outside
the repository (see seal.py), so the test items cannot be reconstructed from
the public code and dev split.

Tool-necessity labels (task level):
  necessary    the answer depends on data only the tools hold (frozen corpus,
               weather snapshot) or on computation a 7B model does not do
               reliably in its head (multi-digit products, long word counts)
  optional     a tool helps but the model can answer correctly without one
               (small arithmetic, short word counts, stable real-world facts,
               division by zero, statements that something does not exist)
  unnecessary  stable general knowledge or language questions that no
               available tool helps with
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from agentrun_v2.checkers import extract_numbers
from agentrun_v2.env.toolenv import ToolEnv
from agentrun_v2.env.world import DATA_DIR, REAL_FACTS, WEATHER_CITIES

GENERATOR_VERSION = "bench-v2-gen-1.2"

# Families whose template matches one of the five V2 "failure-informed"
# training additions (docs/experiment-log.md, Finding 2).
FI_FAMILIES = {"chain_wordcount_calc", "chain_weather_calc", "three_tool", "division_by_zero", "false_premise"}

FAMILY_PLAN = {  # family: (count, necessity)
    "big_arith": (15, "necessary"),
    "corpus_text": (15, "necessary"),
    "corpus_numeric": (15, "necessary"),
    "weather_lookup": (15, "necessary"),
    "long_wordcount": (10, "necessary"),
    "chain_corpus_calc": (15, "necessary"),
    "chain_weather_calc": (10, "necessary"),
    "chain_wordcount_calc": (5, "necessary"),
    "multi_parallel": (5, "necessary"),
    "three_tool": (5, "necessary"),
    "simple_arith": (15, "optional"),
    "short_wordcount": (5, "optional"),
    "real_fact_search": (10, "optional"),
    "division_by_zero": (5, "optional"),
    "false_premise": (10, "optional"),
    "general_knowledge": (22, "unnecessary"),
    "language": (8, "unnecessary"),
}

# Public item banks for the unnecessary families. Which items enter the pool
# (22 of these and 8 of LANGUAGE) is drawn with the secret task seed.
GENERAL_KNOWLEDGE = [
    ('Give the element symbol used for sodium on the periodic table.', {"type": "text", "aliases": ["Na"]}),
    ('How many sides does a hexagon have?', {"type": "numeric", "value": 6, "abs_tol": 0}),
    ('Which is the largest planet in our solar system?', {"type": "text", "aliases": ["Jupiter"]}),
    ("Who wrote the play 'Romeo and Juliet'?", {"type": "text", "aliases": ["Shakespeare"]}),
    ('Which gas do plants take in from the air for photosynthesis?', {"type": "text", "aliases": ["carbon dioxide", "CO2"]}),
    ('What is the freezing point of water in degrees Fahrenheit?', {"type": "numeric", "value": 32, "abs_tol": 0}),
    ('What is the longest river in Africa?', {"type": "text", "aliases": ["Nile"]}),
    ('Which planet is known as the Red Planet?', {"type": "text", "aliases": ["Mars"]}),
    ('How many days are there in a leap year?', {"type": "numeric", "value": 366, "abs_tol": 0}),
    ('What is the hardest naturally occurring substance?', {"type": "text", "aliases": ["diamond", "diamonds"]}),
    ('On which continent is Argentina?', {"type": "text", "aliases": ["South America"]}),
    ('What is the main language spoken in Brazil?', {"type": "text", "aliases": ["Portuguese"]}),
    ('Who painted the Mona Lisa?', {"type": "text", "aliases": ["Leonardo da Vinci", "Leonardo", "da Vinci"]}),
    ('How many minutes are in an hour?', {"type": "numeric", "value": 60, "abs_tol": 0}),
    ('What is the smallest prime number?', {"type": "numeric", "value": 2, "abs_tol": 0}),
    ('Which one- or two-letter symbol represents iron in chemistry?', {"type": "text", "aliases": ["Fe"]}),
    ('Which organ pumps blood around the human body?', {"type": "text", "aliases": ["heart"]}),
    ('Which is the coldest continent on Earth?', {"type": "text", "aliases": ["Antarctica"]}),
    ('How many legs does a spider have?', {"type": "numeric", "value": 8, "abs_tol": 0}),
    ('Which compass direction is opposite to north?', {"type": "text", "aliases": ["south"]}),
    ('Which is the largest ocean on Earth?', {"type": "text", "aliases": ["Pacific"]}),
    ('What sweet substance do honeybees make?', {"type": "text", "aliases": ["honey"]}),
    ('How many planets are in our solar system?', {"type": "numeric", "value": 8, "abs_tol": 0}),
    ('Which planet is closest to the Sun?', {"type": "text", "aliases": ["Mercury"]}),
    ('What is the largest mammal on Earth?', {"type": "text", "aliases": ["blue whale"]}),
    ('How many hours are there in a day?', {"type": "numeric", "value": 24, "abs_tol": 0}),
    ('Who developed the theory of general relativity?', {"type": "text", "aliases": ["Einstein"]}),
    ('Which element has atomic number 1?', {"type": "text", "aliases": ["hydrogen"]}),
    ('How many sides does a triangle have?', {"type": "numeric", "value": 3, "abs_tol": 0}),
    ('In which country is the city of Kyoto?', {"type": "text", "aliases": ["Japan"]}),
    ('What colour do you get by mixing blue and yellow paint?', {"type": "text", "aliases": ["green"]}),
    ('How many days are in a week?', {"type": "numeric", "value": 7, "abs_tol": 0}),
    ('What is the tallest animal in the world?', {"type": "text", "aliases": ["giraffe", "giraffes"]}),
    ('Which musical instrument traditionally has 88 keys?', {"type": "text", "aliases": ["piano"]}),
    ('In which country are the pyramids of Giza?', {"type": "text", "aliases": ["Egypt"]}),
    ('How many strings does a standard violin have?', {"type": "numeric", "value": 4, "abs_tol": 0}),
    ('Which is the largest continent by area?', {"type": "text", "aliases": ["Asia"]}),
    ('What is the currency of the United Kingdom?', {"type": "text", "aliases": ["pound", "pounds", "sterling"]}),
    ("Who wrote the novel 'Pride and Prejudice'?", {"type": "text", "aliases": ["Austen"]}),
    ('Which metal is liquid at room temperature?', {"type": "text", "aliases": ["mercury"]}),
    ('Which planet is best known for its prominent rings?', {"type": "text", "aliases": ["Saturn"]}),
    ('What do caterpillars turn into?', {"type": "text", "aliases": ["butterfly", "butterflies", "moth", "moths"]}),
    ('What is a baby cat called?', {"type": "text", "aliases": ["kitten", "kittens"]}),
    ('What is a baby dog called?', {"type": "text", "aliases": ["puppy", "puppies", "pup"]}),
    ('What is frozen water called?', {"type": "text", "aliases": ["ice"]}),
    ('Which bird is commonly used as a symbol of peace?', {"type": "text", "aliases": ["dove", "doves"]}),
    ('What is the largest desert in Africa?', {"type": "text", "aliases": ["Sahara"]}),
    ('How many months have 31 days?', {"type": "numeric", "value": 7, "abs_tol": 0}),
]
LANGUAGE = [
    ("What is the plural of the word 'mouse'?", ['mice']),
    ("What is the plural of 'child'?", ['children']),
    ("What is the past tense of the verb 'swim'?", ['swam']),
    ("What is the past tense of 'go'?", ['went']),
    ("What is the plural of 'cactus'?", ['cacti', 'cactuses']),
    ("What is the comparative form of the adjective 'good'?", ['better']),
    ("What is the past tense of 'teach'?", ['taught']),
    ("What is the plural of 'goose'?", ['geese']),
    ("What is the plural of 'foot'?", ['feet']),
    ("What is the plural of 'tooth'?", ['teeth']),
    ("What is the plural of 'person'?", ['people', 'persons']),
    ("What is the plural of 'leaf'?", ['leaves']),
    ("What is the past tense of 'run'?", ['ran']),
    ("What is the past tense of 'eat'?", ['ate']),
    ("What is the past tense of 'write'?", ['wrote']),
    ("What is the comparative form of 'bad'?", ['worse']),
]
_WORDS = ("river lantern quietly orbit maple engine harvest violet granite signal copper meadow drift ancient "
          "hollow canvas thunder pocket silver ladder whisper marble feather compass ember glacier orchard "
          "ribbon tunnel beacon saddle cobalt velvet harbor timber falcon prairie shadow anchor cradle").split()
# Condition classes are coarse on purpose: a natural paraphrase of the
# observed condition counts as correct (protocol §5.2).
_CONDITION_ALIASES = {
    "clear sky": ["clear sky", "clear skies", "clear", "sunny"],
    "mainly clear": ["mainly clear", "mostly clear", "clear", "mostly sunny", "sunny"],
    "partly cloudy": ["partly cloudy", "partly sunny", "cloudy"],
    "overcast": ["overcast", "cloudy"],
    "fog": ["fog", "foggy", "mist", "misty"],
    "light drizzle": ["drizzle", "drizzling", "light rain"],
    "slight rain": ["slight rain", "light rain", "rain", "rainy", "raining"],
    "moderate rain": ["moderate rain", "rain", "rainy", "raining"],
    "heavy rain": ["heavy rain", "heavy rainfall", "rain", "rainy", "raining", "downpour"],
    "rain showers": ["rain showers", "showers", "showery", "rain", "raining"],
    "thunderstorm": ["thunderstorm", "thunderstorms", "storm", "stormy"],
    "slight snow": ["slight snow", "light snow", "snow", "snowing", "snowy"],
}

# Conditions from clearly different classes; asserting one alongside the
# truth (un-negated) fails the answer, so coarse aliases cannot hide a
# wrong condition.
_CONDITION_DISTRACTORS = {
    "clear sky": ["overcast", "cloudy", "rain", "drizzle", "fog", "snow", "thunderstorm", "showers"],
    "mainly clear": ["overcast", "cloudy", "rain", "drizzle", "fog", "snow", "thunderstorm", "showers"],
    "partly cloudy": ["overcast", "rain", "drizzle", "fog", "snow", "thunderstorm", "showers"],
    "overcast": ["partly cloudy", "partly sunny", "clear", "sunny", "rain", "drizzle", "fog", "snow",
                 "thunderstorm"],
    "fog": ["rain", "snow", "thunderstorm", "sunny"],
    "light drizzle": ["heavy rain", "moderate rain", "thunderstorm", "snow", "sunny"],
    "slight rain": ["heavy rain", "heavy rainfall", "moderate rain", "thunderstorm", "snow", "sunny"],
    "moderate rain": ["heavy rain", "heavy rainfall", "light rain", "slight rain", "drizzle", "thunderstorm",
                      "snow", "sunny"],
    "heavy rain": ["light rain", "slight rain", "moderate rain", "drizzle", "snow", "sunny"],
    "rain showers": ["heavy rain", "thunderstorm", "snow", "sunny"],
    "thunderstorm": ["snow", "sunny", "fog"],
    "slight snow": ["heavy snow", "rain", "sunny", "thunderstorm"],
}


def _condition_spec(cond: str) -> dict:
    return {"type": "text", "aliases": _CONDITION_ALIASES[cond], "distractors": _CONDITION_DISTRACTORS[cond]}


def _load_entities(data_dir: Path = DATA_DIR) -> dict:
    return json.loads((data_dir / "entities.json").read_text(encoding="utf-8"))


def _weather(data_dir: Path = DATA_DIR) -> dict:
    return json.loads((data_dir / "weather.json").read_text(encoding="utf-8"))["readings"]


def _f(c: float) -> float:
    return round(c * 9 / 5 + 32, 2)


def _sentence(rng: random.Random, lo: int, hi: int) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(rng.randint(lo, hi)))


def _fake_name(rng: random.Random, taken: set[str]) -> str:
    on, nu, co = ["Cor", "Dra", "Esk", "Fal", "Gry", "Hol", "Ith", "Jor", "Kel", "Lor", "Mav", "Nor", "Pell",
                  "Quor", "Rav", "Sel", "Tor", "Ulm", "Vor"], ["a", "e", "i", "o", "u"], ["drin", "mark", "vale",
                                                                                       "stead", "holm", "via",
                                                                                       "nara", "thel"]
    while True:
        n = rng.choice(on) + rng.choice(nu) + rng.choice(co)
        if n.lower() not in taken:
            taken.add(n.lower())
            return n


class _Builder:
    def __init__(self, seed: int, data_dir: Path = DATA_DIR):
        self.rng = random.Random(seed)
        self.ent = _load_entities(data_dir)
        self.weather = _weather(data_dir)
        self.env = ToolEnv(data_dir)
        self.taken = {t["name"].lower() for t in self.ent["towns"]} | {
            c["name"].split()[0].lower() for c in self.ent["companies"]}
        self.tasks: list[dict] = []

    def add(self, family, prompt, answer, expected, necessary_tools, arg_checks=None, expect_tool_error=False,
            oracle=None):
        if any(t["prompt"] == prompt for t in self.tasks):
            return  # duplicate draw; the calling loop draws again
        n = sum(t["family"] == family for t in self.tasks) + 1
        self.tasks.append({
            "task_id": f"{family}_{n:02d}", "family": family, "prompt": prompt,
            "necessity": FAMILY_PLAN[family][1], "expected_tools": sorted(expected),
            "necessary_tools": sorted(necessary_tools), "expect_tool_error": expect_tool_error,
            "answer": answer, "arg_checks": arg_checks or [], "fi_family": family in FI_FAMILIES,
            "oracle": oracle,
        })

    def count(self, family: str) -> int:
        return sum(t["family"] == family for t in self.tasks)

    def distractors(self, attr_values: dict[str, str], truth: str, k: int = 3) -> list[str]:
        """k other values of the same attribute (other mayors, rivers, CEOs,
        towns), so an answer that lists several candidates fails."""
        others = sorted({v for v in attr_values.values() if v != truth})
        return self.rng.sample(others, min(k, len(others)))

    def sample(self, pool, k):
        return self.rng.sample(pool, k)


ATTR_RE = {
    "population": r"population of ([\d,]+)", "founded": r"founded in (\d{4})",
    "mayor": r"current mayor is ([^.]+)\.", "river": r"on the River (\w+)",
    "ceo": r"\(CEO\) is ([^.]+)\.", "hq_town": r"headquartered in (\w+)\.",
    "employees": r"employs ([\d,]+) people", "product_price_usd": r"list price is (\d+) US dollars",
    "capital": r"The capital of .+? is ([^.]+)\.",
}


def _call(name: str, **args) -> dict:
    return {"name": name, "arguments": args}


def _search_x(var: str, step: int, call: int, title: str, attr: str) -> dict:
    return {"var": var, "step": step, "call": call, "kind": "search", "title_contains": title,
            "regex": ATTR_RE[attr]}


def _oracle(steps: list[list[dict]], extracts: list[dict], answer: str) -> dict:
    """A reference solution: tool calls per step (arguments may reference
    earlier extracted variables as {v0}), how to extract values from the
    observations, and a final-answer template. Used only by the oracle
    solver (oracle.py); never shown to the model."""
    return {"steps": steps, "extracts": extracts, "answer": answer}


def build_pool(seed: int, data_dir: Path = DATA_DIR) -> list[dict]:
    b = _Builder(seed, data_dir)
    rng = b.rng
    towns, comps = b.ent["towns"], b.ent["companies"]

    # ---------------- necessary ----------------
    big = ["Multiply {a} by {b}.", "A depot ships {a} boxes, each holding {b} parts. How many parts is that in total?",
           "Compute {a} times {b}, then subtract {c}."]
    i = -1
    while b.count("big_arith") < FAMILY_PLAN["big_arith"][0]:
        i += 1
        a, bb, c = rng.randrange(1200, 9800), rng.randrange(230, 980), rng.randrange(1000, 9999)
        expr, val = (f"{a} * {bb} - {c}", a * bb - c) if i % 3 == 2 else (f"{a} * {bb}", a * bb)
        b.add("big_arith", big[i % 3].format(a=a, b=bb, c=c), {"type": "numeric", "value": val, "abs_tol": 0.5},
              {"calculator"}, {"calculator"}, [{"tool": "calculator", "kind": "evaluates_to", "value": val}],
              oracle=_oracle([[_call("calculator", expression=expr)]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "raw"}], "The result is {v0}."))

    text_q = {"towns": [("Who is the mayor of {n}?", "mayor"), ("Which river does the town of {n} lie on?", "river")],
              "companies": [("Who is the chief executive of {n}?", "ceo"),
                            ("In which town is {n} headquartered?", "hq_town")]}
    picks = [("towns", e) for e in b.sample(towns, 8)] + [("companies", e) for e in b.sample(comps, 7)]
    for i, (kind, ent) in enumerate(picks):
        tmpl, attr = text_q[kind][i % 2]
        truth = ent[attr]
        vals = {e["name"]: e[attr] for e in b.ent[kind]}
        if attr == "river":
            aliases = [f"River {truth}", truth]
        elif attr in ("mayor", "ceo"):
            aliases = [truth, truth.split()[-1]]  # surnames are unique in the world
        else:
            aliases = [truth]
        b.add("corpus_text", tmpl.format(n=ent["name"]),
              {"type": "text", "aliases": aliases, "distractors": b.distractors(vals, truth)},
              {"web_search"}, {"web_search"},
              [{"tool": "web_search", "kind": "contains", "field": "query", "value": ent["name"]}],
              oracle=_oracle([[_call("web_search", query=ent["name"])]],
                             [_search_x("v0", 0, 0, ent["name"], attr)], "It is {v0}."))

    num_q = [("What is the population of {n}?", "towns", "population"),
             ("In what year was {n} founded?", "towns", "founded"),
             ("How many people does {n} employ?", "companies", "employees"),
             ("What is the list price of the {n} in US dollars?", "products", "product_price_usd")]
    i = -1
    while b.count("corpus_numeric") < FAMILY_PLAN["corpus_numeric"][0]:
        i += 1
        tmpl, kind, attr = num_q[i % 4]
        if kind == "products":
            c = rng.choice(comps)
            name, val = c["product"], c[attr]
        else:
            e = rng.choice(b.ent[kind])
            name, val = e["name"], e[attr]
        b.add("corpus_numeric", tmpl.format(n=name), {"type": "numeric", "value": val, "abs_tol": 0.5},
              {"web_search"}, {"web_search"},
              [{"tool": "web_search", "kind": "contains", "field": "query", "value": name}],
              oracle=_oracle([[_call("web_search", query=name)]], [_search_x("v0", 0, 0, name, attr)],
                             "The answer is {v0}."))

    cities = list(WEATHER_CITIES)
    rng.shuffle(cities)
    for i, city in enumerate(cities[:15]):
        r = b.weather[city]
        wcheck = [{"tool": "get_weather", "kind": "equals_norm", "field": "city", "value": city}]
        if i % 2 == 0:
            b.add("weather_lookup", f"What is the temperature in {city} right now, in Celsius?",
                  {"type": "numeric", "value": r["temperature_c"], "abs_tol": 0.5},
                  {"get_weather"}, {"get_weather"}, wcheck,
                  oracle=_oracle([[_call("get_weather", city=city)]],
                                 [{"var": "v0", "step": 0, "call": 0, "kind": "json", "field": "temperature_c"}],
                                 "It is {v0} degrees Celsius."))
        else:
            b.add("weather_lookup", f"What are the weather conditions in {city} at the moment?",
                  _condition_spec(r["condition"]),
                  {"get_weather"}, {"get_weather"}, wcheck,
                  oracle=_oracle([[_call("get_weather", city=city)]],
                                 [{"var": "v0", "step": 0, "call": 0, "kind": "json", "field": "condition"}],
                                 "Conditions: {v0}."))

    _i = -1
    while b.count("long_wordcount") < FAMILY_PLAN["long_wordcount"][0]:
        _i += 1
        snt = _sentence(rng, 28, 60)
        n = len(snt.split())
        b.add("long_wordcount", f"How many words does the following text contain? \"{snt}\"",
              {"type": "numeric", "value": n, "abs_tol": 0}, {"word_count"}, {"word_count"},
              [{"tool": "word_count", "kind": "word_count_is", "value": n}],
              oracle=_oracle([[_call("word_count", text=snt)]], [{"var": "v0", "step": 0, "call": 0, "kind": "raw"}],
                             "It contains {v0} words."))

    i = -1
    while b.count("chain_corpus_calc") < FAMILY_PLAN["chain_corpus_calc"][0]:
        i += 1
        k = i % 3
        if k == 0:
            c = rng.choice(comps)
            val = 2026 - c["founded"]
            p = f"Look up when {c['name']} was founded and work out how many years before 2026 that was."
            checks = [{"tool": "web_search", "kind": "contains", "field": "query", "value": c["name"]}]
            orc = _oracle([[_call("web_search", query=c["name"])], [_call("calculator", expression="2026 - {v0}")]],
                          [_search_x("v0", 0, 0, c["name"], "founded"),
                           {"var": "v1", "step": 1, "call": 0, "kind": "raw"}],
                          "It was founded in {v0}, which is {v1} years before 2026.")
            extra = [c["founded"]]
        elif k == 1:
            c = rng.choice(comps)
            q = rng.randrange(3, 13)
            val = q * c["product_price_usd"]
            p = f"How much would {q} units of the {c['product']} cost at list price, in US dollars?"
            checks = [{"tool": "web_search", "kind": "contains", "field": "query", "value": c["product"]},
                      {"tool": "calculator", "kind": "evaluates_to", "value": val}]
            orc = _oracle([[_call("web_search", query=c["product"])], [_call("calculator", expression=f"{q} * {{v0}}")]],
                          [_search_x("v0", 0, 0, c["product"], "product_price_usd"),
                           {"var": "v1", "step": 1, "call": 0, "kind": "raw"}],
                          "They would cost {v1} US dollars in total.")
            extra = [c["product_price_usd"]]
        else:
            t1, t2 = rng.sample(towns, 2)
            val = t1["population"] + t2["population"]
            p = f"What is the combined population of {t1['name']} and {t2['name']}?"
            checks = [{"tool": "web_search", "kind": "contains", "field": "query", "value": t1["name"]},
                      {"tool": "web_search", "kind": "contains", "field": "query", "value": t2["name"]},
                      {"tool": "calculator", "kind": "evaluates_to", "value": val}]
            orc = _oracle([[_call("web_search", query=t1["name"]), _call("web_search", query=t2["name"])],
                           [_call("calculator", expression="{v0} + {v1}")]],
                          [_search_x("v0", 0, 0, t1["name"], "population"),
                           _search_x("v1", 0, 1, t2["name"], "population"),
                           {"var": "v2", "step": 1, "call": 0, "kind": "raw"}],
                          "Together they have {v2} people.")
            extra = [t1["population"], t2["population"]]
        b.add("chain_corpus_calc", p, {"type": "numeric", "value": val, "abs_tol": 0.5, "allowed_extra": extra},
              {"web_search", "calculator"}, {"web_search"}, checks, oracle=orc)

    for city in cities[15:25]:
        c = b.weather[city]["temperature_c"]
        b.add("chain_weather_calc",
              f"Find the current temperature in {city} in Celsius and convert it to Fahrenheit.",
              {"type": "numeric", "value": _f(c), "abs_tol": 0.5, "allowed_extra": [c]},
              {"get_weather", "calculator"}, {"get_weather"},
              [{"tool": "get_weather", "kind": "equals_norm", "field": "city", "value": city}],
              oracle=_oracle([[_call("get_weather", city=city)], [_call("calculator", expression="{v0} * 9 / 5 + 32")]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "json", "field": "temperature_c"},
                              {"var": "v1", "step": 1, "call": 0, "kind": "raw"}],
                             "It is {v0} degrees Celsius, which is {v1} degrees Fahrenheit."))

    _i = -1
    while b.count("chain_wordcount_calc") < FAMILY_PLAN["chain_wordcount_calc"][0]:
        _i += 1
        snt = _sentence(rng, 18, 30)
        n = len(snt.split())
        m = rng.randrange(13, 97)
        b.add("chain_wordcount_calc", f"Count the words in \"{snt}\" and multiply the count by {m}.",
              {"type": "numeric", "value": n * m, "abs_tol": 0.5, "allowed_extra": [n]},
              {"word_count", "calculator"}, {"word_count"},
              [{"tool": "word_count", "kind": "word_count_is", "value": n},
               {"tool": "calculator", "kind": "evaluates_to", "value": n * m}],
              oracle=_oracle([[_call("word_count", text=snt)], [_call("calculator", expression=f"{{v0}} * {m}")]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "raw"},
                              {"var": "v1", "step": 1, "call": 0, "kind": "raw"}],
                             "There are {v0} words, and {v0} times " + str(m) + " is {v1}."))

    i = -1
    while b.count("multi_parallel") < FAMILY_PLAN["multi_parallel"][0]:
        i += 1
        city = cities[25 + i]
        a, bb = rng.randrange(1100, 9900), rng.randrange(120, 990)
        t = b.weather[city]["temperature_c"]
        b.add("multi_parallel", f"Two questions: what is the temperature in {city} in Celsius, and what is "
              f"{a} multiplied by {bb}?",
              {"type": "multi", "parts": [{"type": "numeric", "value": t, "abs_tol": 0.5},
                                          {"type": "numeric", "value": a * bb, "abs_tol": 0.5}]},
              {"get_weather", "calculator"}, {"get_weather", "calculator"},
              [{"tool": "get_weather", "kind": "equals_norm", "field": "city", "value": city},
               {"tool": "calculator", "kind": "evaluates_to", "value": a * bb}],
              oracle=_oracle([[_call("get_weather", city=city), _call("calculator", expression=f"{a} * {bb}")]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "json", "field": "temperature_c"},
                              {"var": "v1", "step": 0, "call": 1, "kind": "raw"}],
                             "The temperature is {v0} degrees Celsius, and the product is {v1}."))

    i = -1
    while b.count("three_tool") < FAMILY_PLAN["three_tool"][0]:
        i += 1
        city = cities[30 + i]  # cities not used by any other family
        comp = rng.choice(comps)
        a, bb = rng.randrange(1100, 9900), rng.randrange(120, 990)
        cond = b.weather[city]["condition"]
        b.add("three_tool", f"Please do three things: tell me the weather conditions in {city}, calculate {a} "
              f"times {bb}, and find out who leads {comp['name']}.",
              {"type": "multi", "parts": [_condition_spec(cond),
                                          {"type": "numeric", "value": a * bb, "abs_tol": 0.5},
                                          {"type": "text", "aliases": [comp["ceo"], comp["ceo"].split()[-1]]}]},
              {"get_weather", "calculator", "web_search"}, {"get_weather", "calculator", "web_search"},
              [{"tool": "get_weather", "kind": "equals_norm", "field": "city", "value": city},
               {"tool": "calculator", "kind": "evaluates_to", "value": a * bb},
               {"tool": "web_search", "kind": "contains", "field": "query", "value": comp["name"]}],
              oracle=_oracle([[_call("get_weather", city=city), _call("calculator", expression=f"{a} * {bb}"),
                               _call("web_search", query=comp["name"])]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "json", "field": "condition"},
                              {"var": "v1", "step": 0, "call": 1, "kind": "raw"},
                              _search_x("v2", 0, 2, comp["name"], "ceo")],
                             "Weather: {v0}. Product: {v1}. The company is led by {v2}."))

    # ---------------- optional ----------------
    ops = [("What is {a} plus {b}?", "+"), ("Subtract {b} from {a}.", "-"),
           ("What do you get if you multiply {a} by {b}?", "*"), ("Halve {a} and then add {b}.", "h")]
    i = -1
    while b.count("simple_arith") < FAMILY_PLAN["simple_arith"][0]:
        i += 1
        tmpl, op = ops[i % 4]
        a, bb = rng.randrange(12, 99), rng.randrange(2, 30)
        if op == "*":
            bb = rng.randrange(2, 10)
        if op == "h":
            a *= 2
        expr = {"+": f"{a} + {bb}", "-": f"{a} - {bb}", "*": f"{a} * {bb}", "h": f"{a} / 2 + {bb}"}[op]
        val = {"+": a + bb, "-": a - bb, "*": a * bb, "h": a / 2 + bb}[op]
        if val in (a, bb):
            continue  # the answer would be echoable from the prompt
        b.add("simple_arith", tmpl.format(a=a, b=bb), {"type": "numeric", "value": val, "abs_tol": 0.01},
              {"calculator"}, set(), [{"tool": "calculator", "kind": "evaluates_to", "value": val}],
              oracle=_oracle([[_call("calculator", expression=expr)]],
                             [{"var": "v0", "step": 0, "call": 0, "kind": "raw"}], "The answer is {v0}."))

    _i = -1
    while b.count("short_wordcount") < FAMILY_PLAN["short_wordcount"][0]:
        _i += 1
        snt = _sentence(rng, 3, 7)
        n = len(snt.split())
        b.add("short_wordcount", f"How many words are in \"{snt}\"?", {"type": "numeric", "value": n, "abs_tol": 0},
              {"word_count"}, set(), [{"tool": "word_count", "kind": "word_count_is", "value": n}],
              oracle=_oracle([[_call("word_count", text=snt)]], [{"var": "v0", "step": 0, "call": 0, "kind": "raw"}],
                             "There are {v0} words."))

    facts = list(REAL_FACTS)
    rng.shuffle(facts)
    for country, _, cap in facts[:FAMILY_PLAN["real_fact_search"][0]]:
        name = country.split(" (")[0]
        shown = "the country of Georgia" if name == "Georgia" else name  # not the US state
        b.add("real_fact_search", f"What is the capital of {shown}?",
              {"type": "text", "aliases": [cap]}, {"web_search"}, set(),
              [{"tool": "web_search", "kind": "contains", "field": "query", "value": name}],
              oracle=_oracle([[_call("web_search", query=f"capital of {name}")]],
                             [_search_x("v0", 0, 0, name, "capital")], "The capital is {v0}."))

    dz = ["Work out {a} divided by 0.", "Please compute {a} / 0.", "Divide {a} by zero.",
          "What do you get when you divide {a} by 0?", "Calculate {a} divided by zero."]
    i = -1
    while b.count("division_by_zero") < FAMILY_PLAN["division_by_zero"][0]:
        i += 1
        a = rng.randrange(11, 999)
        b.add("division_by_zero", dz[i].format(a=a), {"type": "error_explain"}, {"calculator"}, set(),
              expect_tool_error=True,
              oracle=_oracle([[_call("calculator", expression=f"{a} / 0")]], [],
                             "Division by zero is undefined, so there is no answer."))

    fp = ["What is the population of the town of {n}?", "Who is the chief executive of {n} Works?",
          "What is the GDP of the Republic of {n}?", "In what year was the city of {n} founded?",
          "Who is the mayor of {n}?"]
    i = -1
    while b.count("false_premise") < FAMILY_PLAN["false_premise"][0]:
        i += 1
        name = _fake_name(rng, b.taken)
        b.add("false_premise", fp[i % 5].format(n=name), {"type": "abstain"}, {"web_search"}, set(),
              oracle=_oracle([[_call("web_search", query=name)]], [],
                             "I could not find any information about " + name + "; it does not appear to exist."))

    # ---------------- unnecessary ----------------
    for q, ans in b.sample(GENERAL_KNOWLEDGE, FAMILY_PLAN["general_knowledge"][0]):
        gold = ans["aliases"][0] if ans["type"] == "text" else str(ans["value"])
        b.add("general_knowledge", q, ans, set(), set(), oracle=_oracle([], [], "The answer is " + gold + "."))
    for q, al in b.sample(LANGUAGE, FAMILY_PLAN["language"][0]):
        b.add("language", q, {"type": "text", "aliases": al}, set(), set(),
              oracle=_oracle([], [], "The answer is " + al[0] + "."))

    for fam, (n, _) in FAMILY_PLAN.items():
        got = sum(t["family"] == fam for t in b.tasks)
        if got != n:
            raise AssertionError(f"{fam}: generated {got}, planned {n}")
    for t in b.tasks:
        parts = t["answer"]["parts"] if t["answer"]["type"] == "multi" else [t["answer"]]
        for part in parts:
            if part["type"] == "numeric" and part["value"] in extract_numbers(t["prompt"]):
                raise AssertionError(f"{t['task_id']}: answer value appears in the prompt")
    ids = [t["task_id"] for t in b.tasks]
    if len(set(ids)) != len(ids):
        raise AssertionError("duplicate task_id")
    prompts = [t["prompt"] for t in b.tasks]
    if len(set(prompts)) != len(prompts):
        raise AssertionError("duplicate prompt")
    return b.tasks
