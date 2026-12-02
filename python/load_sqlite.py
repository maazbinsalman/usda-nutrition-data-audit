"""Load the audit's food table into SQLite so sql/validation_rules.sql can run against it.

Usage:  python load_sqlite.py --results ../data/results --db ../data/nutrition.db
"""

import argparse
import os
import sqlite3

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--results", default="../data/results")
ap.add_argument("--db", default="../data/nutrition.db")
args = ap.parse_args()

with sqlite3.connect(args.db) as conn:
    foods = pd.read_csv(os.path.join(args.results, "foods.csv"))
    foods.to_sql("foods", conn, if_exists="replace", index=False)
print(f"loaded {len(foods):,} foods")
