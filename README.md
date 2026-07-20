# Debt Covenant Monte Carlo Risk Model

A five-year commercial-real-estate debt-covenant simulation for a senior/mezzanine capital stack. The model jointly simulates mean-reverting SOFR and quarterly NOI shocks, then evaluates ramping DSCR and debt-yield covenants.

The original case-study notebook is retained, but `run_model.py` is now the canonical reproducible implementation: it is seeded, vectorized, tested, CI-checked, and writes explicit results.

## Verified result

The committed seed-42 run uses 200,000 Monte Carlo paths and produces:

- probability of any covenant breach: 89.758%
- probability of any DSCR breach: 80.158%
- probability of any debt-yield breach: 55.805%
- median maturity DSCR: 1.179
- 5th-percentile maturity DSCR: 0.652
- median maturity debt yield: 7.839%

The original unseeded one-million-path notebook displayed 89.75%, which is directionally consistent. The committed number is the reproducible result to cite.

These are modeled probabilities under stated assumptions, **not observed loan performance or a forecast guarantee**. See [`results/README.md`](results/README.md).

## Reproduce

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install pytest
pytest -q
python run_model.py
```

Use `--paths` and `--seed` for sensitivity checks:

```bash
python run_model.py --paths 1000000 --seed 42
```

## Core assumptions

- five-year horizon with quarterly steps;
- starting SOFR 4.0748%, long-run mean 3.5504%, 1.6% annualized volatility;
- starting NOI $11.278 million, 1.5% annual growth, 1.5% quarterly lognormal shock;
- $116.269 million senior balance at SOFR + 1.60%;
- $38.756 million mezzanine balance at SOFR + 5.80%;
- DSCR floor ramps from 0.90x to 1.20x by year three;
- debt-yield floor ramps from 7.0% to 7.5% by year three.

## Files

- `run_model.py`: canonical vectorized model
- `Debt Covenant Monte Carlo Risk Model.ipynb`: original exploratory notebook
- `2025 AEW Kazantis Case Study.pdf`: supporting case-study document
- `results/`: committed reproducible outputs

## Real-data upgrade assessment

**Status: configurable calibration layer and ORATS/WRDS readiness probes implemented; deal-level calibration remains pending.**

- `--config` now accepts validated JSON inputs for rates, NOI, balances, and spreads. The committed `config/example_real_data.json` reproduces the existing case-study assumptions.
- ORATS is used only for a listed-real-estate ETF stress proxy (`VNQ`/`IYR`). It is not described as cap/floor or direct property data and does not silently calibrate the core simulation.
- Calibrate NOI growth, volatility, seasonality, and property-level correlation from authorized asset histories or a commercial real-estate source such as internal operating statements, Trepp, CoStar, MSCI/PREA, or another licensed dataset.
- Encode actual loan balances, spreads, amortization, hedges, covenant definitions, cure rights, capex, lease rollover, and refinancing assumptions from dated documents.
- News can define separately documented macro or tenant stress scenarios; it should not be used to tune paths retrospectively. Equity WRDS data alone is not a substitute for property and loan performance data.

The engine now accepts calibrated parameters and includes metadata-only provider checks. A defensible live model still requires authorized property histories and loan documents beyond WRDS and ORATS.

### Credentialed setup

```bash
pip install -r requirements-live.txt
python scripts/check_orats_access.py
python scripts/check_wrds_access.py
python run_model.py --config config/example_real_data.json --paths 200000
```

The bounded ORATS check can run independently:

```bash
python scripts/check_orats_access.py --live --trade-date 2024-01-31
```

At the PC, use `python scripts/check_wrds_access.py --live` to inspect CRSP/Compustat access. Restricted deal inputs belong under ignored `data/private/`.

## Limitations

- Assumptions are stylized and should be sensitized, not treated as calibrated forecasts.
- NOI and rates are modeled independently.
- No refinancing, amortization, cure rights, capex, asset sale, or covenant waiver is modeled.
- Breach probability is highly path- and covenant-definition-sensitive.
