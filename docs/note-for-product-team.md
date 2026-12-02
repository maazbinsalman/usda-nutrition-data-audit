# Note: using USDA nutrition data safely in our app

**To:** Product lead
**From:** Maaz Bin Salman, Analytics

*An example note, written as if for a team building a nutrition app on USDA FoodData Central.*

---

## The short version

USDA's data is in good shape. Of 13,225 foods, 197 break a basic rule and only 26 look like real errors. The risk is in how we use it, not in the data itself.

## Three things that would make our numbers wrong

1. **Recalculating calories from macros.** The 4-9-4 shortcut puts 1 in 9 SR Legacy foods more than 10% away from USDA's value. We should show USDA's listed energy.
2. **Mixing databases.** For 64 of 1,378 single-ingredient foods, SR Legacy and the survey database disagree on calories by more than 10%, mostly because they calculate energy differently. We should pick one source per food and record which.
3. **Loading data without checks.** 26 foods carry values that can't be right, for example cooked ground pork with more fatty acids than fat, and chopped ham with 5 g of sugar but no carbohydrate.

## What I propose

| | Action | Owner | By |
|---|---|---|---|
| 1 | Use USDA's listed energy everywhere; remove any 4-9-4 recalculation | Engineering lead | Next release |
| 2 | Store the source database with every food and don't mix sources for one food | Data engineer | Next release |
| 3 | Run the eight checks on every data load, with known exceptions stored, and block new failures until reviewed | Data engineer | Next quarter |
| 4 | Hide or flag the 26 foods until checked, and report them to USDA | Content lead | This month |

**How we'll know it worked:** no 4-9-4 values left in the app, every food tagged with its source, and zero unreviewed rule failures after each load.
