"""
Can we trust USDA's nutrition numbers? A rule-based audit of two FoodData Central databases.

  SR Legacy (April 2018)   7,793 foods: USDA's final Standard Reference release
  FNDDS (2021-2023, published Oct 2024)  5,432 foods: the foods behind the national dietary survey

Every food is checked against rules that must hold for any food, per 100 g:
energy matches its protein, fat, carbohydrate and alcohol; the parts add up to no more
than 100 g; sugars and fibre fit inside total carbohydrate; fatty acids fit inside total fat;
and so on. Each failure is then traced: is there a known reason, or does it look like an error?
Finally, survey foods made from a single SR Legacy ingredient are compared with that ingredient.

Data: USDA FoodData Central (public domain). https://fdc.nal.usda.gov/download-datasets

Usage:  python nutrition_audit.py --sr ../data/raw/sr_legacy --survey ../data/raw/fndds --out ../data/results
"""

import argparse
import os
import re

import numpy as np
import pandas as pd

# nutrient ids differ between the two downloads (SR uses FDC ids, FNDDS uses nutrient numbers)
NUTRIENTS = {
    "sr":     {1008: "energy_kcal", 1003: "protein", 1004: "fat", 1005: "carbohydrate", 1051: "water", 1007: "ash",
               1079: "fiber", 2000: "sugars", 1018: "alcohol", 1258: "fa_saturated", 1292: "fa_mono", 1293: "fa_poly",
               1093: "sodium_mg"},
    "survey": {208: "energy_kcal", 203: "protein", 204: "fat", 205: "carbohydrate", 255: "water",
               291: "fiber", 269: "sugars", 221: "alcohol", 606: "fa_saturated", 645: "fa_mono", 646: "fa_poly",
               307: "sodium_mg"},
}
ENERGY_TOLERANCE_PCT, ENERGY_TOLERANCE_KCAL = 10, 10
LOW_ENERGY_WORDS = re.compile(r"sugar[- ]?free|sugarless|sucralose|aspartame|saccharin|stevia|sweetener|"
                              r"reduced calorie|low calorie|diet\b|lite\b|light\b|sorbitol|xylitol|maltitol|isomalt|monk fruit|sugar substitute", re.I)


# ------------------------------------------------------------------ load

def load(folder, kind):
    food = pd.read_csv(os.path.join(folder, "food.csv"))
    fn = pd.read_csv(os.path.join(folder, "food_nutrient.csv"), usecols=["fdc_id", "nutrient_id", "amount"])
    ids = NUTRIENTS[kind]
    wide = (fn[fn.nutrient_id.isin(ids)].pivot_table(index="fdc_id", columns="nutrient_id", values="amount", aggfunc="first")
            .rename(columns=ids))
    df = food.set_index("fdc_id")[["description"]].join(wide)
    for col in ids.values():
        if col not in df:
            df[col] = np.nan
    df.insert(0, "database", "SR Legacy" if kind == "sr" else "FNDDS")
    if kind == "sr":
        df = df.join(energy_factors(folder))
        df = df.join(pd.read_csv(os.path.join(folder, "sr_legacy_food.csv")).set_index("fdc_id").NDB_number)
    return df, fn


def energy_factors(folder):
    """SR Legacy stores the protein, fat and carbohydrate energy factors used for many foods."""
    cal = pd.read_csv(os.path.join(folder, "food_calorie_conversion_factor.csv"))
    link = pd.read_csv(os.path.join(folder, "food_nutrient_conversion_factor.csv"))
    f = cal.merge(link, left_on="food_nutrient_conversion_factor_id", right_on="id").drop_duplicates("fdc_id")
    return f.set_index("fdc_id")[["protein_value", "fat_value", "carbohydrate_value"]].rename(
        columns={"protein_value": "factor_protein", "fat_value": "factor_fat", "carbohydrate_value": "factor_carb"})


# ------------------------------------------------------------------ rules

def expected_energy(df):
    alcohol = df.alcohol.fillna(0)
    if "factor_protein" in df:
        return (df.protein * df.factor_protein.fillna(4) + df.fat * df.factor_fat.fillna(9)
                + df.carbohydrate * df.factor_carb.fillna(4) + alcohol * 6.93)
    return 4 * df.protein + 9 * df.fat + 4 * df.carbohydrate + 7 * alcohol


def run_rules(df):
    """Return one row per food and rule that fails, with the numbers behind it."""
    exp = expected_energy(df)
    gap = df.energy_kcal - exp
    gap_pct = gap / exp.where(exp > 0) * 100
    parts = df[["water", "protein", "fat", "carbohydrate", "ash", "alcohol"]].fillna(0).sum(axis=1)
    has_ash = df.ash.notna()
    fatty = df[["fa_saturated", "fa_mono", "fa_poly"]].sum(axis=1, min_count=1)
    df = df.assign(energy_gap_pct=gap_pct, parts_total=parts)

    rules = [
        ("R1", "Energy matches protein, fat, carbs and alcohol", "error",
         (gap_pct.abs() > ENERGY_TOLERANCE_PCT) & (gap.abs() > ENERGY_TOLERANCE_KCAL),
         lambda d: f"{d.energy_kcal:.0f} kcal listed, {exp[d.name]:.0f} expected"),
        ("R2", "Composition adds up to 100 g", "error",
         (has_ash & ((parts - 100).abs() > 3)) | (~has_ash & (parts > 101)),
         lambda d: f"parts add to {parts[d.name]:.1f} g"),
        ("R3", "Sugars no more than total carbohydrate", "error",
         df.sugars > df.carbohydrate + 0.05,
         lambda d: f"sugars {d.sugars:.2f} g, carbohydrate {d.carbohydrate:.2f} g"),
        ("R4", "Fibre no more than total carbohydrate", "error",
         df.fiber > df.carbohydrate + 0.05,
         lambda d: f"fibre {d.fiber:.2f} g, carbohydrate {d.carbohydrate:.2f} g"),
        ("R5", "Fatty acids no more than total fat", "error",
         (fatty > df.fat * 1.05) & (fatty - df.fat > 0.5),
         lambda d: f"fatty acids {fatty[d.name]:.2f} g, fat {d.fat:.2f} g"),
        ("R6", "Sodium possible (no more than pure salt)", "error",
         df.sodium_mg > 39_400,
         lambda d: f"sodium {d.sodium_mg:,.0f} mg"),
        ("R7", "Energy, protein, fat and carbs all present", "warning",
         df[["energy_kcal", "protein", "fat", "carbohydrate"]].isna().any(axis=1),
         lambda d: "core value missing"),
        ("R8", "No negative amounts", "error",
         (df[sorted(set(NUTRIENTS["sr"].values()) | set(NUTRIENTS["survey"].values()))] < 0).any(axis=1),
         lambda d: "negative value"),
    ]
    rows = []
    for rid, name, severity, mask, detail in rules:
        for fdc_id, d in df[mask.fillna(False)].iterrows():
            rows.append({"database": d.database, "fdc_id": fdc_id, "description": d.description,
                         "rule": rid, "rule_name": name, "severity": severity, "detail": detail(d)})
    results = pd.DataFrame(rows)
    results["explanation"] = results.apply(lambda r: explain(r, df.loc[r.fdc_id]), axis=1) if len(results) else []
    return results, [(r[0], r[1], r[2]) for r in rules]


def explain(r, d):
    """Separate failures with a known nutritional or method reason from ones that look like data errors."""
    desc = d.description
    if r.rule == "R1":
        if LOW_ENERGY_WORDS.search(desc):
            return "Explained: sweeteners or sugar alcohols give little energy"
        if pd.notna(d.fiber) and d.carbohydrate and d.fiber / d.carbohydrate >= 0.3:
            return "Explained: high fibre gives little energy"
        if re.search(r"vinegar|baking powder|leavening|gum\b|gelatin", desc, re.I):
            return "Explained: standard energy factors don't apply"
        if re.search(r"\blime|lemon", desc, re.I):
            return "Explained: citrus acids give less energy than carbohydrate"
        no_factors = "factor_protein" not in d or pd.isna(d.get("factor_protein"))
        if no_factors and -25 <= d.energy_gap_pct < 0:
            return "Explained: energy uses food-specific factors, lower than 4-9-4"
        return "Unexplained"
    if r.rule == "R2":
        if re.search(r"Alaska Native|Shoshone|Navajo|Hopi|Apache|Northern Plains", desc):
            return "Explained: traditional food, older analysis methods"
        if re.search(r"vinegar", desc, re.I):
            return "Explained: acetic acid isn't counted in the main parts"
        if re.search(r"olestra", desc, re.I):
            return "Explained: fat substitute (olestra) not counted as fat"
        if (d.carbohydrate == 0 or pd.isna(d.carbohydrate)) and d.parts_total < 100:
            return "Explained: carbohydrate not measured for meat or fish"
        return "Unexplained"
    if r.rule == "R3":
        if d.sugars - d.carbohydrate < 1:
            return "Explained: under 1 g, separate lab tests or rounding"
        return "Unexplained"
    if r.rule == "R5":
        if d.fat < 1:
            return "Explained: under 1 g of fat, separate lab tests"
        return "Unexplained"
    return "Unexplained"


def recalc_with_general_factors(foods):
    """What an app gets if it rebuilds calories as 4 x protein + 9 x fat + 4 x carbs + 7 x alcohol."""
    general = 4 * foods.protein + 9 * foods.fat + 4 * foods.carbohydrate + 7 * foods.alcohol.fillna(0)
    out = foods[["database", "description", "energy_kcal"]].assign(kcal_at_4_9_4=general)
    out = out[(out.kcal_at_4_9_4 > 20) & (out.energy_kcal > 0)].copy()
    diff = (out.kcal_at_4_9_4 - out.energy_kcal) / out.energy_kcal
    out["off_by_more_than_10pct"] = diff.abs() > 0.10
    out["diff_pct"] = (diff * 100).round(1)
    out["kcal_at_4_9_4"] = out.kcal_at_4_9_4.round(1)
    return out


# ------------------------------------------------------------------ cross-check

def cross_check(sr, sr_folder, survey, survey_folder):
    """Survey foods made from exactly one SR Legacy ingredient, compared on energy."""
    inp = pd.read_csv(os.path.join(survey_folder, "input_food.csv"))
    single = inp[inp.groupby("fdc_id").fdc_id.transform("size") == 1]
    m = single.merge(sr.reset_index()[["fdc_id", "NDB_number", "energy_kcal", "description"]]
                     .rename(columns={"fdc_id": "sr_fdc_id", "energy_kcal": "sr_kcal", "description": "sr_description_db"}),
                     left_on="sr_code", right_on="NDB_number")
    m = m.join(survey[["description", "energy_kcal"]].rename(columns={"energy_kcal": "survey_kcal"}), on="fdc_id")
    m = m[m.sr_kcal > 0].copy()
    m["kcal_diff_pct"] = (m.survey_kcal - m.sr_kcal) / m.sr_kcal * 100
    m["cooked_or_prepared"] = m.retention_code.fillna(0) > 0
    macros = survey[["protein", "fat", "carbohydrate", "alcohol"]].fillna(0)
    general = (4 * macros.protein + 9 * macros.fat + 4 * macros.carbohydrate + 7 * macros.alcohol).rename("survey_kcal_at_4_9_4")
    m = m.join(general, on="fdc_id")
    m["survey_uses_4_9_4"] = (m.survey_kcal - m.survey_kcal_at_4_9_4).abs() < 1.5
    return m[["fdc_id", "description", "sr_fdc_id", "sr_description", "sr_kcal", "survey_kcal",
              "kcal_diff_pct", "cooked_or_prepared", "survey_uses_4_9_4"]].round(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sr", default="../data/raw/sr_legacy")
    ap.add_argument("--survey", default="../data/raw/fndds")
    ap.add_argument("--out", default="../data/results")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    sr, _ = load(a.sr, "sr")
    survey, _ = load(a.survey, "survey")
    foods = pd.concat([sr, survey])
    results, rules = run_rules(foods)

    print(f"FOODS CHECKED: {len(foods):,} (SR Legacy {len(sr):,}, FNDDS {len(survey):,})\n")
    summary = (results.groupby(["database", "rule", "rule_name"]).fdc_id.nunique().unstack("database").fillna(0).astype(int))
    print("FOODS FAILING EACH RULE\n", summary.to_string())
    failing = results.groupby("database").fdc_id.nunique()
    print("\nFOODS FAILING AT LEAST ONE RULE")
    for db, n in failing.items():
        total = (foods.database == db).sum()
        print(f"  {db}: {n:,} of {total:,} ({n / total * 100:.1f}%)")
    print("\nWHY THEY FAIL\n", results.groupby(["rule", "explanation"]).fdc_id.nunique().to_string())
    unexplained = results[results.explanation == "Unexplained"]
    print("\nFOODS WITH AT LEAST ONE UNEXPLAINED FAILURE:", unexplained.fdc_id.nunique(),
          unexplained.groupby("database").fdc_id.nunique().to_dict())

    recalc = recalc_with_general_factors(foods)
    print("\nIF AN APP RECALCULATED ENERGY WITH 4-9-4 (foods over 20 kcal)")
    print(recalc.groupby("database").off_by_more_than_10pct.agg(["sum", "size", "mean"]).assign(mean=lambda d: (d["mean"] * 100).round(1)).to_string())

    cc = cross_check(sr, a.sr, survey, a.survey)
    same = (cc.kcal_diff_pct.abs() < 0.5).mean() * 100
    raw_off = cc[(~cc.cooked_or_prepared) & (cc.kcal_diff_pct.abs() > 10)]
    print(f"\nSINGLE-INGREDIENT SURVEY FOODS vs THEIR SR LEGACY INGREDIENT: {len(cc):,}")
    print(f"  same energy (within 0.5%): {same:.0f}%")
    big = cc[cc.kcal_diff_pct.abs() > 10]
    print(f"  differ by more than 10%: {len(big)}, of which the survey value equals the general 4-9-4 calculation: {big.survey_uses_4_9_4.sum()}")
    print(f"  differ by more than 10% with no cooking step: {len(raw_off)}")
    print(raw_off.sort_values("kcal_diff_pct", key=abs, ascending=False).head(10).to_string(index=False))

    results.to_csv(os.path.join(a.out, "rule_failures.csv"), index=False)
    pd.DataFrame(rules, columns=["rule", "rule_name", "severity"]).to_csv(os.path.join(a.out, "rules.csv"), index=False)
    foods.reset_index().round(3).to_csv(os.path.join(a.out, "foods.csv"), index=False)
    cc.to_csv(os.path.join(a.out, "cross_check_energy.csv"), index=False)
    recalc.reset_index().to_csv(os.path.join(a.out, "energy_at_4_9_4.csv"), index=False)
    print("\nWritten: rule_failures.csv, rules.csv, foods.csv, cross_check_energy.csv, energy_at_4_9_4.csv")


if __name__ == "__main__":
    main()
