# Results

Generated with:

```bash
python run_model.py --paths 200000 --seed 42
```

- [`summary.json`](summary.json): headline breach and maturity statistics
- [`breach_by_quarter.csv`](breach_by_quarter.csv): cumulative and period breach probabilities
- [`sample_paths.png`](sample_paths.png): 20 illustrative DSCR and debt-yield paths
- [`cumulative_breach_probability.png`](cumulative_breach_probability.png): horizon accumulation

The 89.758% any-breach probability is conditional on the assumptions listed in the root README. It is a modeled scenario result, not realized performance.
