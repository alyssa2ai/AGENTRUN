"""Seeded generator for the frozen search corpus and weather snapshot.

The corpus is mostly *fictional* (invented companies, towns, products), so a
model cannot answer tool-necessary questions from parametric knowledge, plus a
small hand-written set of real, stable facts used for tool-optional search
tasks. Weather values are synthetic and frozen: they are fixtures, not
observations, and are labelled so in every record (source="frozen-snapshot").

Running this module regenerates env_data/corpus.jsonl and
env_data/weather.json byte-for-byte (tests enforce this).
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

WORLD_SEED = 20261016
DATA_DIR = Path(__file__).resolve().parent / "env_data"

_ON = ["br", "c", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t", "v", "z", "th", "qu", "sk", "tr", "vel"]
_NU = ["a", "e", "i", "o", "u", "ae", "io", "ou"]
_CO = ["n", "r", "l", "x", "th", "nd", "rk", "sh", "m", "v", "st", "lt"]
_CO_SUFFIX = ["Labs", "Systems", "Works", "Dynamics", "Foods", "Textiles", "Robotics", "Optics", "Freight",
              "Ceramics"]
_SECTORS = ["battery recycling", "precision optics", "cold-chain logistics", "industrial ceramics", "soil sensors",
            "water filtration", "bicycle components", "satellite antennas", "textile dyes", "warehouse robots"]
_PRODUCTS = ["Halcyon", "Brisk", "Marrow", "Tessel", "Quill", "Ember", "Lattice", "Orrin", "Pallas", "Sable",
             "Tamsin", "Verge", "Wren", "Zephyr", "Cobalt", "Juniper", "Kestrel", "Lumen", "Nimbus", "Ostrel"]
_FIRST = ["Asha", "Bruno", "Chiara", "Dmitri", "Elif", "Farah", "Goran", "Hana", "Ines", "Jonah", "Kavya", "Lior",
          "Mira", "Nikhil", "Oona", "Pavel", "Rhea", "Soren", "Tara", "Umar", "Vera", "Wim", "Yara", "Zeno"]
_RIVERS = ["Ellow", "Marn", "Tessaly", "Oskel", "Varra", "Corrin", "Fendle", "Quessel", "Drumal", "Sarrow"]
_REGIONS = ["Calder Province", "the Northmarch", "Vesk Valley", "the Saltreach coast", "Upper Ommen",
            "the Pellam Highlands"]
_CONDITIONS = ["clear sky", "mainly clear", "partly cloudy", "overcast", "fog", "light drizzle", "slight rain",
               "moderate rain", "heavy rain", "rain showers", "thunderstorm", "slight snow"]

# Real cities with synthetic frozen readings (chosen to avoid the cities in the
# v1 benchmark and in both training sets).
WEATHER_CITIES = ["Nairobi", "Oslo", "Lima", "Hanoi", "Montreal", "Kraków", "Accra", "Perth", "Valparaíso",
                  "Tbilisi", "Kathmandu", "Glasgow", "Osaka", "Bogotá", "Tunis", "Vancouver", "Riga", "Kochi",
                  "Ljubljana", "Hobart", "Dakar", "Quito", "Bergen", "Porto", "Zagreb", "Muscat", "Cusco",
                  "Windhoek", "Tallinn", "Ulaanbaatar", "Antwerp", "Busan", "Córdoba", "Gdańsk", "Hiroshima"]

# Legacy fixture: frozen readings for the cities in the v1 23-task benchmark,
# so the legacy tasks can be re-run deterministically (protocol §4.3).
LEGACY_WEATHER_CITIES = ["Tokyo", "London", "Delhi", "Mumbai", "Bangalore", "Springfield"]

# Real, stable facts for tool-optional search tasks (also answerable from
# parametric knowledge). Kept small and uncontroversial.
REAL_FACTS = [
    ("Kenya", "capital", "Nairobi"), ("Peru", "capital", "Lima"), ("Vietnam", "capital", "Hanoi"),
    ("Norway", "capital", "Oslo"), ("Ghana", "capital", "Accra"), ("Georgia (country)", "capital", "Tbilisi"),
    ("Nepal", "capital", "Kathmandu"), ("Latvia", "capital", "Riga"), ("Slovenia", "capital", "Ljubljana"),
    ("Senegal", "capital", "Dakar"), ("Estonia", "capital", "Tallinn"), ("Mongolia", "capital", "Ulaanbaatar"),
    ("Croatia", "capital", "Zagreb"), ("Oman", "capital", "Muscat"), ("Namibia", "capital", "Windhoek"),
]

LEGACY_DOCS = [
    ("OpenAI leadership", "OpenAI's chief executive officer is Sam Altman (frozen fixture; not a live result)."),
    ("Canberra", "Canberra is the capital city of Australia."),
    ("Prime Minister of the United Kingdom", "Frozen fixture: the UK Prime Minister is Keir Starmer "
     "(as recorded for this environment; not a live result)."),
    ("Apple iPhone lineup", "Frozen fixture: the latest iPhone model in this environment is the iPhone 17."),
    ("First iPhone", "The first iPhone was released by Apple in 2007."),
    ("Indian Premier League", "Frozen fixture: the most recent IPL season in this environment was won by "
     "Royal Challengers Bengaluru."),
    ("Wakanda", "Wakanda is a fictional African nation in Marvel Comics and films. It is not a real country "
     "and has no real GDP."),
]


@dataclass
class Company:
    name: str
    sector: str
    founded: int
    hq_town: str
    ceo: str
    employees: int
    product: str
    product_price_usd: int


@dataclass
class Town:
    name: str
    region: str
    population: int
    founded: int
    river: str
    mayor: str
    elevation_m: int


def _word(rng: random.Random, syllables: int) -> str:
    s = "".join(rng.choice(_ON) + rng.choice(_NU) for _ in range(syllables)) + rng.choice(_CO)
    return s.capitalize()


# Invented surnames (onset + ending), unique per person and chosen not to
# read as English place names.
_SUR_ON = ["Abr", "Brev", "Calv", "Dov", "Esk", "Fyr", "Garv", "Hesk", "Ilv", "Kozm", "Lasz", "Mirv", "Nost", "Orv",
           "Pask", "Rusk", "Svel", "Trav", "Vosk", "Zarv"]
_SUR_END = ["anek", "oril", "esko", "unda", "aro", "ilde", "osz", "ener", "uvia", "ekka", "imov", "aqua"]


def generate_world(seed: int = WORLD_SEED, n_towns: int = 40, n_companies: int = 50):
    rng = random.Random(seed)
    used: set[str] = set()
    surnames: set[str] = set()

    def _person(rng: random.Random) -> str:
        # Surnames are unique across the whole world, so a surname alone
        # identifies one person (answers may give only the surname).
        while True:
            sur = rng.choice(_SUR_ON) + rng.choice(_SUR_END)
            if sur not in surnames:
                surnames.add(sur)
                return f"{rng.choice(_FIRST)} {sur}"

    def fresh(syl: int) -> str:
        while True:
            w = _word(rng, syl)
            if w.lower() not in used and len(w) >= 5:
                used.add(w.lower())
                return w

    towns = [Town(name=fresh(2), region=rng.choice(_REGIONS), population=rng.randrange(4_000, 900_000),
                  founded=rng.randrange(1150, 1950), river=rng.choice(_RIVERS), mayor=_person(rng),
                  elevation_m=rng.randrange(3, 2400)) for _ in range(n_towns)]
    companies = []
    products: set[str] = set()
    for _ in range(n_companies):
        product = f"{rng.choice(_PRODUCTS)} {rng.randrange(2, 99)}"
        while product in products:
            product = f"{rng.choice(_PRODUCTS)} {rng.randrange(2, 99)}"
        products.add(product)
        companies.append(Company(
            name=f"{fresh(2)} {rng.choice(_CO_SUFFIX)}", sector=rng.choice(_SECTORS),
            founded=rng.randrange(1952, 2022), hq_town=rng.choice(towns).name, ceo=_person(rng),
            employees=rng.randrange(40, 60_000), product=product,
            product_price_usd=rng.randrange(19, 4_999)))
    weather = {}
    for city in WEATHER_CITIES + LEGACY_WEATHER_CITIES:
        temp = round(rng.uniform(-12.0, 38.0), 1)
        allowed = [c for c in _CONDITIONS if ("snow" not in c or temp <= 2.0)
                   and (temp > 0.0 or c not in ("light drizzle", "slight rain", "moderate rain", "heavy rain",
                                                "rain showers", "thunderstorm"))]
        weather[city] = {"temperature_c": temp, "condition": rng.choice(allowed)}
    return towns, companies, weather


def build_corpus(towns, companies) -> list[dict]:
    docs = []

    def add(title: str, text: str, kind: str, entity: str | None = None):
        doc_id = f"doc-{len(docs):04d}"
        docs.append({"doc_id": doc_id, "title": title, "url": f"https://frozen.example/{doc_id}",
                     "text": text, "kind": kind, "entity": entity})

    for t in towns:
        add(f"{t.name} ({t.region})",
            f"{t.name} is a town in {t.region} on the River {t.river}. It was founded in {t.founded} and has a "
            f"population of {t.population:,}. The town sits at an elevation of {t.elevation_m} metres. "
            f"Its current mayor is {t.mayor}.", "town", t.name)
    for c in companies:
        add(f"{c.name} — company profile",
            f"{c.name} is a {c.sector} company headquartered in {c.hq_town}. It was founded in {c.founded} and "
            f"employs {c.employees:,} people. Its chief executive officer (CEO) is {c.ceo}.", "company", c.name)
        add(f"{c.product} by {c.name}",
            f"The {c.product} is a product made by {c.name}. Its list price is {c.product_price_usd} US dollars.",
            "product", c.product)
    for country, rel, val in REAL_FACTS:
        add(f"{country}", f"The {rel} of {country} is {val}.", "real_fact", country)
    for title, text in LEGACY_DOCS:
        add(title, text, "legacy_fixture", title)
    # Unrelated filler so that searches for absent entities still return hits.
    filler_rng = random.Random(WORLD_SEED + 1)
    for i in range(30):
        s = filler_rng.choice(_SECTORS)
        add(f"Industry note {i + 1}: {s}",
            f"A general overview of the {s} sector, covering suppliers, regulation and typical costs.",
            "filler", None)
    return docs


def write_env_data(out_dir: Path = DATA_DIR) -> dict[str, Path]:
    towns, companies, weather = generate_world()
    corpus = build_corpus(towns, companies)
    out_dir.mkdir(parents=True, exist_ok=True)
    cp = out_dir / "corpus.jsonl"
    cp.write_text("".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n" for d in corpus),
                  encoding="utf-8")
    wp = out_dir / "weather.json"
    wp.write_text(json.dumps({"_note": "Synthetic frozen fixture values, not observations.",
                              "readings": weather}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                  encoding="utf-8")
    ep = out_dir / "entities.json"
    ep.write_text(json.dumps({"towns": [asdict(t) for t in towns], "companies": [asdict(c) for c in companies]},
                             ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"corpus": cp, "weather": wp, "entities": ep}


if __name__ == "__main__":
    for k, v in write_env_data().items():
        print(k, v)
