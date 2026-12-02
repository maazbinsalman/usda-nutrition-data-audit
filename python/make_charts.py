"""Draw the README charts from the audit results.

Usage:  python make_charts.py --results ../data/results --out ../images
"""

import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

INK, SOFT, GRID = "#1f2328", "#6b7280", "#e5e7eb"
ACCENT, MUTED = "#1d4ed8", "#c4c9d2"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": SOFT,
    "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.25,
})


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=14, fontweight="bold", color=INK, pad=28)
    ax.text(0, 1.035, sub, transform=ax.transAxes, fontsize=10.5, color=SOFT)


def failures_chart(fail, rules, out):
    per = fail.groupby(["rule", fail.explanation.eq("Unexplained")]).fdc_id.nunique().unstack(fill_value=0)
    per.columns = ["explained" if not c else "unexplained" for c in per.columns]
    per = per.reindex(columns=["explained", "unexplained"], fill_value=0)
    per = per.join(rules.set_index("rule").rule_name).sort_values(["unexplained", "explained"])
    fig, ax = plt.subplots(figsize=(9.5, 3.9))
    y = range(len(per))
    ax.barh(y, per.explained, color=MUTED, height=0.6, label="Has a known reason")
    ax.barh(y, per.unexplained, left=per.explained, color=ACCENT, height=0.6, label="Looks like an error")
    for i, (_, r) in enumerate(per.iterrows()):
        total = r.explained + r.unexplained
        ax.text(total + 2, i, f"{int(r.unexplained)} of {int(total)}" if r.unexplained else f"0 of {int(total)}",
                va="center", color=INK, fontweight="bold" if r.unexplained else "normal")
    ax.set_yticks(list(y), per.rule_name)
    ax.set_xticks([])
    for sp in ["bottom", "left"]:
        ax.spines[sp].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=10.5, labelcolor=INK)
    ax.set_xlim(0, per[["explained", "unexplained"]].sum(axis=1).max() * 1.18)
    ax.legend(loc="lower right", frameon=False, fontsize=10)
    n_fail, n_err = fail.fdc_id.nunique(), fail[fail.explanation == "Unexplained"].fdc_id.nunique()
    title(ax, f"{n_fail} of 13,225 foods broke a rule. Only {n_err} look like real errors.",
          "Foods failing each check, split by whether there's a known nutritional or method reason")
    fig.savefig(os.path.join(out, "rule-failures.png"))
    plt.close(fig)


def same_food_chart(cc, foods, out):
    sr = foods[foods.database == "SR Legacy"].set_index("fdc_id")
    sv = foods[foods.database == "FNDDS"].set_index("fdc_id")
    c = cc.join(sv[["protein", "fat", "carbohydrate"]], on="fdc_id").join(
        sr[["protein", "fat", "carbohydrate"]].add_prefix("sr_"), on="sr_fdc_id")
    same = c[(abs(c.protein - c.sr_protein) < 0.05) & (abs(c.fat - c.sr_fat) < 0.05)
             & (abs(c.carbohydrate - c.sr_carbohydrate) < 0.05) & (c.kcal_diff_pct.abs() > 5)]
    same = same.sort_values("kcal_diff_pct")
    fig, ax = plt.subplots(figsize=(8.5, 0.62 * len(same) + 1.5))
    for i, (_, r) in enumerate(same.iterrows()):
        ax.barh(i, r.kcal_diff_pct, color=ACCENT, height=0.55)
        ax.text(r.kcal_diff_pct + 0.6, i, f"+{r.kcal_diff_pct:.0f}%   {r.sr_kcal:.0f} → {r.survey_kcal:.0f} kcal",
                va="center", color=INK)
    ax.set_yticks(range(len(same)), same.description)
    ax.set_xlim(0, same.kcal_diff_pct.max() * 2.2)
    ax.set_xticks([])
    for sp in ["bottom", "left"]:
        ax.spines[sp].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=11, labelcolor=INK)
    title(ax, "Same protein, fat and carbs. Different calories.",
          "Energy per 100 g, SR Legacy → survey database, for foods with identical protein, fat and carbohydrate")
    fig.savefig(os.path.join(out, "same-food-different-calories.png"))
    plt.close(fig)


def recalc_chart(recalc, out):
    r = recalc[recalc.database == "SR Legacy"].diff_pct.clip(-16, 40)
    off = (recalc[recalc.database == "SR Legacy"].off_by_more_than_10pct).mean() * 100
    fig, ax = plt.subplots(figsize=(9, 3.8))
    bins = range(-16, 42, 2)
    n, edges, patches = ax.hist(r, bins=bins, color=MUTED)
    for p, left in zip(patches, edges[:-1]):
        if left >= 10 or left < -10:
            p.set_facecolor(ACCENT)
    ax.axvline(-10, color=SOFT, lw=1, ls="--")
    ax.axvline(10, color=SOFT, lw=1, ls="--")
    ax.set_xticks([-10, 0, 10, 20, 30, 40], ["−10%", "0", "+10%", "+20%", "+30%", "+40%+"])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    title(ax, f"Rebuild calories with 4-9-4 and {off:.0f}% of foods come out more than 10% off",
          "SR Legacy foods: calories from 4 × protein + 9 × fat + 4 × carbs, compared with USDA's own value")
    fig.savefig(os.path.join(out, "recalculated-calories.png"))
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="../data/results")
    ap.add_argument("--out", default="../images")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fail = pd.read_csv(os.path.join(a.results, "rule_failures.csv"))
    rules = pd.read_csv(os.path.join(a.results, "rules.csv"))
    foods = pd.read_csv(os.path.join(a.results, "foods.csv"))
    cc = pd.read_csv(os.path.join(a.results, "cross_check_energy.csv"))
    recalc = pd.read_csv(os.path.join(a.results, "energy_at_4_9_4.csv"))
    failures_chart(fail, rules, a.out)
    same_food_chart(cc, foods, a.out)
    recalc_chart(recalc, a.out)
    print("charts written to", a.out)


if __name__ == "__main__":
    main()
