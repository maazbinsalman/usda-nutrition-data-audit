# Power BI report

Built on the tables in [`data/results`](../data/results), written by `python/nutrition_audit.py`. Measures are in [`dax_measures.dax`](dax_measures.dax).

## Pages

**1. Audit summary**
- Cards: Foods Checked, Foods Failing, Foods Unexplained, Share Explained %
- Stacked bars by rule: explained vs unexplained, with a database slicer
- Table: the unexplained failures with their detail

**2. Why foods fail**
- Bar: failures by explanation
- Table: every failure, filterable by rule, explanation and database

**3. Using the data**
- Histogram: % difference when calories are rebuilt with 4-9-4, with the ±10% band marked
- Table: single-ingredient survey foods vs SR Legacy, sorted by difference, flagged where the survey value equals 4-9-4
