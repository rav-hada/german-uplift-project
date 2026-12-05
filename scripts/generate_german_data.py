"""Regenerate the committed synthetic dataset (data/german_retail_data.csv).

SYNTHETIC DATA - the customers, the campaign and the purchases are simulated
(round-1 world, unchanged rules; see scripts/uplift/generator.py). The
generation is deterministic: the same n + seed + world regenerates a
byte-identical CSV, which is what makes every figure and number in this repo
reproducible from the committed generator alone.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from uplift.generator import make_customers, segment_of

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "data", "german_retail_data.csv")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Regenerate the synthetic dataset")
    parser.add_argument("--n", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--world", default="main", choices=["main", "alt"])
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    df = make_customers(n=args.n, seed=args.seed, world=args.world)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    df.to_csv(args.out, index=False)

    segments = [segment_of(args.world, r.is_bavaria, r.age, r.history_orders,
                           r.recency_days, r.history_value_eur)
                for r in df.itertuples()]
    print("SYNTHETIC data written to %s" % args.out)
    print("rows: %d | Bavaria share: %.1f%% | conversion rate: %.1f%%"
          % (len(df), 100 * df["is_bavaria"].mean(), 100 * df["conversion"].mean()))
    for label in ["persuadable", "sure_thing", "lost_cause", "other"]:
        print("true '%s' customers: %d" % (label, segments.count(label)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
