# Can you trust USDA's calorie numbers? Mostly, if you know where to look.

Nutrition apps, meal planners and researchers build on USDA's FoodData Central. I checked 13,225 foods from two of its databases against eight rules that should hold for any food. For example: energy should match protein, fat and carbohydrate, and sugars can't exceed total carbohydrate.

197 foods broke a rule. I traced every one. 171 have a known nutritional or method reason, such as sugar alcohols, fibre, or meat analysed without a carbohydrate figure. **26 look like real errors**, such as cooked ground pork whose fatty acids add up to 50% more than its total fat.

The bigger risk is how the data gets used. **Rebuild calories with the common 4-9-4 rule and 1 in 9 SR Legacy foods comes out more than 10% off.** Mix the two databases and the same raw kale is 35 kcal in one and 43 in the other, with identical protein, fat and carbs.

This uses **real public data**, public domain from [USDA FoodData Central](https://fdc.nal.usda.gov/download-datasets): SR Legacy (April 2018, 7,793 foods) and FNDDS 2021–2023 (published October 2024, 5,432 foods).

![Foods failing each rule, explained vs unexplained](images/rule-failures.png)

## What I found

**1. Most rule failures aren't errors.**

| Rule | Foods failing | Known reason | Looks like an error |
| --- | ---: | ---: | ---: |
| Energy matches protein, fat, carbs and alcohol | 102 | 98 | 4 |
| Sugars no more than total carbohydrate | 55 | 53 | 2 |
| Composition adds up to 100 g | 35 | 24 | 11 |
| Fatty acids no more than total fat | 8 | 0 | 8 |
| Energy, protein, fat and carbs all present | 1 | 0 | 1 |

Some foods fail more than one rule, so the 197 foods account for 201 failures. The known reasons:

- energy calculated with food-specific factors (62 foods)
- sugars over carbohydrate by under 1 g, from separate lab tests (53)
- sweeteners and sugar alcohols (17)
- meat and fish with no carbohydrate measured (15)
- high fibre (11)
- smaller groups: vinegar's acetic acid, olestra, citrus acids, traditional foods analysed with older methods

**2. The 26 that don't add up.** A few examples, all in the [full list](data/results/rule_failures.csv):

| Food | Database | Problem |
| --- | --- | --- |
| Pork, ground, 72% lean, cooked | SR Legacy | Fatty acids 49.3 g, total fat 32.9 g |
| Turkey breast with added solution, raw | SR Legacy | Fatty acids 7.2 g, total fat 2.5 g |
| Ham, chopped, not canned | SR Legacy | Sugars 5.0 g, carbohydrate 0 g |
| Infant formula, ready to feed | SR Legacy | Sugars 8.1 g, carbohydrate 6.9 g |
| Beef frankfurter, low fat | SR Legacy | Water, protein, fat, carbs and ash add to 90 g |
| Taco seasoning mix | SR Legacy | 322 kcal listed, 250 expected from its parts |
| Milk, human | FNDDS | Energy, protein, fat or carbs missing |

**3. Rebuilding calories from macros goes wrong one time in nine.** Many apps calculate energy as 4 × protein + 9 × fat + 4 × carbs. USDA often uses factors specific to each food, so for 820 of 7,586 SR Legacy foods (10.8%) the shortcut lands more than 10% from USDA's own value. For the survey database it's 4.9%.

![Recalculated calories vs USDA values](images/recalculated-calories.png)

**4. The two databases don't always agree on the same food.** 1,378 survey foods are made from a single SR Legacy ingredient. 90% carry exactly the same calories; 64 differ by more than 10%. In 50 of those 64, the survey value is exactly the 4-9-4 calculation, so the difference is the method, not the food.

![Same macros, different calories](images/same-food-different-calories.png)

## What I'd recommend to a team building on this data

- **Use USDA's listed energy; don't rebuild it from macros.** If you must calculate, use the food-specific factors where USDA provides them.
- **Don't mix databases for the same food without saying so.** Pick one source per food and record which.
- **Run these checks on every data load.** Store the known exceptions with their reason, so the checks flag only new problems. Send the 26 to review.

## How I did it

1. **Loaded both databases** from USDA's CSV downloads and pivoted the nutrients I needed into one row per food. The two downloads use different nutrient ids, which the code maps.
2. **Wrote eight rules** that should hold for any food per 100 g. Each has a tolerance, so rounding and lab noise don't trigger it.
3. **Traced every failure** to a known reason or marked it unexplained. The reasons are rules in code, not judgement calls made one at a time.
4. **Tested the 4-9-4 shortcut** against USDA's values, and compared survey foods with their single SR Legacy ingredient.
5. **Wrote the rules in SQL as well.** Counts match the Python exactly.

The Foundation Foods download from October 2026 was also checked, but it has no `food.csv` or `food_nutrient.csv`, so its lab samples can't be linked to foods. It's left out.

## Assumptions

- Tolerances: energy more than 10% *and* 10 kcal from expected; composition more than 3 g from 100 g; fatty acids more than 5% and 0.5 g over fat.
- Expected energy for SR Legacy uses each food's stored protein, fat and carbohydrate factors where they exist, and 4-9-4 otherwise.
- "Looks like an error" means no known reason fits. It needs confirming with USDA before it's called wrong.

## Repo

| Folder | What's in it |
| --- | --- |
| [`python/`](python/) | `nutrition_audit.py` (load, rules, explanations, cross-check), `make_charts.py`, `load_sqlite.py` |
| [`sql/`](sql/validation_rules.sql) | The rules as SQL views, and the 4-9-4 test |
| [`powerbi/`](powerbi/) | DAX measures and the report layout |
| [`data/results/`](data/results/) | Every failure with its reason, the rules, the food table, and both cross-checks |
| [`docs/`](docs/) | One-page note for a product team |

**Run it**

Download the SR Legacy and FNDDS CSV files from [FoodData Central](https://fdc.nal.usda.gov/download-datasets) and unzip them into `data/raw/sr_legacy` and `data/raw/fndds`, then:

```bash
pip install pandas numpy matplotlib
cd python
python nutrition_audit.py   # prints the results, writes data/results
python make_charts.py       # redraws the charts in images/
```

---

Data: U.S. Department of Agriculture, Agricultural Research Service. FoodData Central. Public domain.

Built by **Maaz Bin Salman**, Senior Data Analyst · [Portfolio](https://maazbinsalman.github.io) · [LinkedIn](https://www.linkedin.com/in/maazbinsalman/)
