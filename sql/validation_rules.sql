-- USDA nutrition data audit: the validation rules in SQL (SQLite)
-- Runs on data/results/foods.csv loaded as table `foods` (python/load_sqlite.py).
-- One row per food and failed rule; counts match python/nutrition_audit.py.
-- Values are per 100 g. Energy factors: SR Legacy foods use their stored factors where present.

DROP VIEW IF EXISTS v_checks;
CREATE VIEW v_checks AS
SELECT f.*,
       protein * COALESCE(factor_protein, 4) + fat * COALESCE(factor_fat, 9)
         + carbohydrate * COALESCE(factor_carb, 4)
         + COALESCE(alcohol, 0) * CASE WHEN database = 'SR Legacy' THEN 6.93 ELSE 7 END      AS expected_kcal,
       COALESCE(water, 0) + COALESCE(protein, 0) + COALESCE(fat, 0) + COALESCE(carbohydrate, 0)
         + COALESCE(ash, 0) + COALESCE(alcohol, 0)                                             AS parts_total,
       COALESCE(fa_saturated, 0) + COALESCE(fa_mono, 0) + COALESCE(fa_poly, 0)                 AS fatty_acids,
       (fa_saturated IS NOT NULL OR fa_mono IS NOT NULL OR fa_poly IS NOT NULL)               AS has_fatty_acids
FROM foods f;

DROP VIEW IF EXISTS v_failures;
CREATE VIEW v_failures AS
-- R1 energy matches its parts (more than 10% and 10 kcal apart)
SELECT database, fdc_id, description, 'R1' AS rule,
       printf('%.0f kcal listed, %.0f expected', energy_kcal, expected_kcal) AS detail
FROM v_checks
WHERE expected_kcal > 0
  AND ABS(energy_kcal - expected_kcal) > 10
  AND ABS(energy_kcal - expected_kcal) / expected_kcal > 0.10
UNION ALL
-- R2 composition adds up (within 3 g when ash is measured; never over 101 g otherwise)
SELECT database, fdc_id, description, 'R2', printf('parts add to %.1f g', parts_total)
FROM v_checks
WHERE (ash IS NOT NULL AND ABS(parts_total - 100) > 3)
   OR (ash IS NULL AND parts_total > 101)
UNION ALL
-- R3 sugars fit inside carbohydrate
SELECT database, fdc_id, description, 'R3', printf('sugars %.2f g, carbohydrate %.2f g', sugars, carbohydrate)
FROM v_checks WHERE sugars > carbohydrate + 0.05
UNION ALL
-- R4 fibre fits inside carbohydrate
SELECT database, fdc_id, description, 'R4', printf('fibre %.2f g, carbohydrate %.2f g', fiber, carbohydrate)
FROM v_checks WHERE fiber > carbohydrate + 0.05
UNION ALL
-- R5 fatty acids fit inside total fat (more than 5% and 0.5 g over)
SELECT database, fdc_id, description, 'R5', printf('fatty acids %.2f g, fat %.2f g', fatty_acids, fat)
FROM v_checks WHERE has_fatty_acids AND fatty_acids > fat * 1.05 AND fatty_acids - fat > 0.5
UNION ALL
-- R6 sodium no higher than pure salt
SELECT database, fdc_id, description, 'R6', printf('sodium %.0f mg', sodium_mg)
FROM v_checks WHERE sodium_mg > 39400
UNION ALL
-- R7 core values present
SELECT database, fdc_id, description, 'R7', 'core value missing'
FROM v_checks WHERE energy_kcal IS NULL OR protein IS NULL OR fat IS NULL OR carbohydrate IS NULL;

-- Foods failing each rule, by database
SELECT rule, database, COUNT(DISTINCT fdc_id) AS foods
FROM v_failures
GROUP BY rule, database
ORDER BY rule, database;

-- Foods failing at least one rule
SELECT database, COUNT(DISTINCT fdc_id) AS foods_failing,
       (SELECT COUNT(*) FROM foods f WHERE f.database = v.database) AS foods_checked
FROM v_failures v
GROUP BY database;

-- What an app gets if it rebuilds calories with 4-9-4 (foods over 20 kcal)
SELECT database,
       SUM(ABS(k - energy_kcal) / energy_kcal > 0.10) AS off_by_more_than_10pct,
       COUNT(*)                                       AS foods,
       ROUND(100.0 * SUM(ABS(k - energy_kcal) / energy_kcal > 0.10) / COUNT(*), 1) AS pct
FROM (
    SELECT database, energy_kcal, 4 * protein + 9 * fat + 4 * carbohydrate + 7 * COALESCE(alcohol, 0) AS k
    FROM foods
)
WHERE k > 20 AND energy_kcal > 0
GROUP BY database;
