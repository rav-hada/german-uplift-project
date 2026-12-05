"""Deterministic synthetic customer world (SYNTHETIC DATA - no real persons).

Round 1 generated this world with Faker; Faker was never in requirements.txt,
its multi-line addresses broke CSV row counts, and its output drifts across
versions. This generator uses fixed name/city pools and one numpy Generator,
so the committed CSV and every downstream figure regenerate byte-identically.

The "hidden rules" below are the designed truth of the world. The analysis
never uses them as features; they exist so holdout results can be checked
against what is actually true.

main world (round-1 rules, unchanged):
  sure_thing  history_orders > 10            -> buys anyway (85%), coupon +2pp
  persuadable Bavaria, age < 30, orders <= 10 -> buys only with coupon (15% -> 65%)
  lost_cause  recency > 300 (otherwise)       -> ~never buys, coupon does nothing
  other                                        -> 5%, coupon does nothing

alt world (the anti-hardcode check): the persuadable rule shares nothing
with the round-1 hunch - recency <= 60 and history_value >= 800 instead of
region/age - so a pipeline that merely re-encodes the known answer fails it.
"""
import numpy as np
import pandas as pd

BAVARIA_SHARE = 0.30
TICKET_MEAN, TICKET_SD = 100.0, 20.0
COUPON_DISCOUNT = 0.2  # treated buyers pay 80% of the ticket (round-1 rule)
TREATMENT_SHARE = 0.5  # coupons go to 50% of customers at random (round-1 rule)

# The rule text the README's world table shows (documentation-as-code: the
# numeric cells come from RULES; these strings state the rule conditions).
RULE_TEXT = {
    "main": {"sure_thing": ">10 past orders",
             "persuadable": "Bavaria, age < 30, ≤10 orders",
             "lost_cause": ">300 days since last purchase",
             "other": "everyone else"},
    "alt": {"persuadable": "recency ≤ 60 days, value ≥ EUR 800"},
}

RULES = {
    "main": {"sure_thing": (0.85, 0.02), "persuadable": (0.15, 0.50),
             "lost_cause": (0.01, 0.00), "other": (0.05, 0.00)},
    "alt":  {"sure_thing": (0.85, 0.02), "persuadable": (0.15, 0.35),
             "lost_cause": (0.01, 0.00), "other": (0.05, 0.00)},
}

FIRST_NAMES = ["Anna", "Ben", "Charlotte", "David", "Elisabeth", "Felix", "Greta",
               "Hans", "Ida", "Jonas", "Katharina", "Lukas", "Marie", "Niklas",
               "Olivia", "Paul", "Quirin", "Rosa", "Sebastian", "Sophie",
               "Thomas", "Ulrike", "Viktor", "Wilhelm"]
LAST_NAMES = ["Bauer", "Becker", "Brandt", "Fischer", "Fuchs", "Hartmann",
              "Hoffmann", "Keller", "Krause", "Lehmann", "Maus", "Meyer",
              "Müller", "Neumann", "Richter", "Sauer", "Schmidt", "Schneider",
              "Schulz", "Wagner", "Walther", "Weber", "Werner", "Wolf"]
BAVARIAN_CITIES = ["München", "Nürnberg", "Augsburg", "Regensburg", "Ingolstadt",
                   "Würzburg", "Erlangen", "Bamberg"]
OTHER_CITIES = ["Berlin", "Hamburg", "Köln", "Frankfurt am Main", "Stuttgart",
                "Düsseldorf", "Leipzig", "Dresden", "Hannover", "Bremen",
                "Kiel", "Mainz", "Münster", "Rostock"]


def segment_of(world, is_bavaria, age, history_orders, recency_days, history_value_eur):
    """Ground-truth group of a customer under the world's hidden rules."""
    if world == "main":
        if history_orders > 10:
            return "sure_thing"
        if is_bavaria == 1 and age < 30:
            return "persuadable"
        if recency_days > 300:
            return "lost_cause"
        return "other"
    if world == "alt":
        if history_orders > 10:
            return "sure_thing"
        if recency_days <= 60 and history_value_eur >= 800:
            return "persuadable"
        if recency_days > 300:
            return "lost_cause"
        return "other"
    raise ValueError("unknown world: %r" % (world,))


def make_customers(n=20000, seed=42, world="main"):
    """Generate n customers. Fully deterministic for a given (n, seed, world)."""
    if world not in RULES:
        raise ValueError("unknown world: %r" % (world,))
    rng = np.random.default_rng(seed)
    records = []
    for _ in range(int(n)):
        is_bavaria = 1 if rng.random() < BAVARIA_SHARE else 0
        first = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
        last = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
        if is_bavaria:
            city = BAVARIAN_CITIES[int(rng.integers(0, len(BAVARIAN_CITIES)))]
        else:
            city = OTHER_CITIES[int(rng.integers(0, len(OTHER_CITIES)))]
        age = int(rng.integers(18, 70))
        recency_days = int(rng.integers(1, 365))
        history_orders = int(rng.integers(1, 20))
        history_value_eur = int(rng.integers(50, 2000))
        treatment_group = int(rng.random() < TREATMENT_SHARE)

        segment = segment_of(world, is_bavaria, age, history_orders,
                            recency_days, history_value_eur)
        base_prob, uplift = RULES[world][segment]
        prob_buy = base_prob + (uplift if treatment_group == 1 else 0.0)
        prob_buy = min(max(prob_buy, 0.0), 1.0)
        conversion = int(rng.random() < prob_buy)

        spend_eur = 0.0
        if conversion:
            ticket = float(max(rng.normal(TICKET_MEAN, TICKET_SD), 5.0))
            spend_eur = round(ticket * (1.0 - COUPON_DISCOUNT if treatment_group == 1 else 1.0), 2)

        records.append({
            "user_id": _user_id(rng),
            "name": "%s %s" % (first, last),
            "city": city,
            "is_bavaria": is_bavaria,
            "age": age,
            "recency_days": recency_days,
            "history_orders": history_orders,
            "history_value_eur": history_value_eur,
            "treatment_group": treatment_group,
            "conversion": conversion,
            "spend_eur": spend_eur,
        })
    return pd.DataFrame.from_records(records)


def _user_id(rng):
    """Deterministic uuid4-format id from the row's own rng stream."""
    digits = [format(int(x), "x") for x in rng.integers(0, 16, size=32)]
    digits[12] = "4"                      # uuid version nibble
    digits[16] = format(8 + (int(digits[16], 16) % 4), "x")  # uuid variant
    s = "".join(digits)
    return "%s-%s-%s-%s-%s" % (s[:8], s[8:12], s[12:16], s[16:20], s[20:])
