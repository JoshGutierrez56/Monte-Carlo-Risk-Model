"""Deterministic, vectorized debt-covenant Monte Carlo model."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ModelConfig:
    """Calibratable inputs; defaults reproduce the committed case study."""

    years: int = 5
    dt: float = 0.25
    sofr_start: float = 0.040748
    sofr_mean: float = 0.035504
    sofr_vol: float = 0.016
    mean_reversion: float = 0.05
    noi_base: float = 11_278_069.0
    noi_growth_ann: float = 0.015
    noi_vol_q: float = 0.015
    senior_balance: float = 116_268_750.0
    mezz_balance: float = 38_756_250.0
    senior_spread: float = 0.016
    mezz_spread: float = 0.058

    def validate(self) -> None:
        if self.years <= 0 or not 0 < self.dt <= 1:
            raise ValueError("years and dt must be positive with dt <= 1")
        if self.sofr_vol < 0 or self.noi_vol_q < 0:
            raise ValueError("volatilities must be non-negative")
        if self.noi_base <= 0 or self.senior_balance < 0 or self.mezz_balance < 0:
            raise ValueError("NOI and balances must be valid")


def load_config(path: Path) -> ModelConfig:
    payload = json.loads(path.read_text(encoding="utf-8"))
    allowed = set(ModelConfig.__dataclass_fields__)
    unknown = set(payload).difference(allowed)
    if unknown:
        raise ValueError(f"unknown model-config fields: {sorted(unknown)}")
    config = ModelConfig(**payload)
    config.validate()
    return config


def simulate(
    n_paths: int = 200_000,
    seed: int = 42,
    config: ModelConfig | None = None,
) -> tuple[dict, pd.DataFrame, dict]:
    config = config or ModelConfig()
    config.validate()
    years, dt = config.years, config.dt
    steps = int(years / dt)
    rng = np.random.default_rng(seed)

    sofr_start, sofr_mean, sofr_vol, alpha = (
        config.sofr_start, config.sofr_mean, config.sofr_vol, config.mean_reversion
    )
    noi_base, noi_growth_ann, noi_vol_q = config.noi_base, config.noi_growth_ann, config.noi_vol_q
    senior_bal, mezz_bal = config.senior_balance, config.mezz_balance
    senior_spread, mezz_spread = config.senior_spread, config.mezz_spread

    ramp_end = min(int(3 / dt), steps - 1)
    dscr_floor = np.full(steps, 1.20)
    debt_yield_floor = np.full(steps, 0.075)
    for period in range(ramp_end + 1):
        dscr_floor[period] = 0.90 + (1.20 - 0.90) * period / ramp_end
        debt_yield_floor[period] = 0.070 + (0.075 - 0.070) * period / ramp_end

    sofr = np.empty((steps + 1, n_paths), dtype=np.float64)
    sofr[0] = sofr_start
    shocks = rng.standard_normal((steps, n_paths)) * np.sqrt(dt)
    for period in range(1, steps + 1):
        sofr[period] = np.maximum(
            sofr[period - 1]
            + alpha * (sofr_mean - sofr[period - 1]) * dt
            + sofr_vol * shocks[period - 1],
            0.0,
        )

    noi = np.full(n_paths, noi_base)
    dscr = np.empty((steps, n_paths))
    debt_yield = np.empty((steps, n_paths))
    breach = np.empty((steps, n_paths), dtype=bool)
    dscr_breach = np.empty_like(breach)
    debt_yield_breach = np.empty_like(breach)
    growth = (1.0 + noi_growth_ann) ** dt
    total_debt = senior_bal + mezz_bal

    for period in range(steps):
        noi *= growth * rng.lognormal(mean=0.0, sigma=noi_vol_q, size=n_paths)
        senior_rate_q = (np.maximum(sofr[period + 1], 0.01) + senior_spread) / 4.0
        mezz_rate_q = (np.maximum(sofr[period + 1], 0.01) + mezz_spread) / 4.0
        interest = senior_rate_q * senior_bal + mezz_rate_q * mezz_bal
        dscr[period] = (noi / 4.0) / interest
        debt_yield[period] = noi / total_debt
        dscr_breach[period] = dscr[period] < dscr_floor[period]
        debt_yield_breach[period] = debt_yield[period] < debt_yield_floor[period]
        breach[period] = dscr_breach[period] | debt_yield_breach[period]

    cumulative = np.logical_or.accumulate(breach, axis=0).mean(axis=1)
    by_quarter = pd.DataFrame({
        "quarter": np.arange(1, steps + 1),
        "dscr_floor": dscr_floor,
        "debt_yield_floor": debt_yield_floor,
        "cumulative_any_breach_probability": cumulative,
        "period_dscr_breach_probability": dscr_breach.mean(axis=1),
        "period_debt_yield_breach_probability": debt_yield_breach.mean(axis=1),
    })
    summary = {
        "data_boundary": "deterministic Monte Carlo from stated assumptions; not observed loan performance",
        "seed": seed,
        "paths": n_paths,
        "years": years,
        "model_config": asdict(config),
        "probability_any_breach": round(float(breach.any(axis=0).mean()), 6),
        "probability_any_dscr_breach": round(float(dscr_breach.any(axis=0).mean()), 6),
        "probability_any_debt_yield_breach": round(float(debt_yield_breach.any(axis=0).mean()), 6),
        "median_maturity_dscr": round(float(np.median(dscr[-1])), 6),
        "p05_maturity_dscr": round(float(np.quantile(dscr[-1], 0.05)), 6),
        "median_maturity_debt_yield": round(float(np.median(debt_yield[-1])), 6),
    }
    paths = {"dscr": dscr[:, :20], "debt_yield": debt_yield[:, :20], "dscr_floor": dscr_floor, "dy_floor": debt_yield_floor}
    return summary, by_quarter, paths


def write_results(summary: dict, by_quarter: pd.DataFrame, paths: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    by_quarter.to_csv(output / "breach_by_quarter.csv", index=False)
    quarters = by_quarter["quarter"].to_numpy()

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for column in paths["dscr"].T:
        axes[0].plot(quarters, column, alpha=0.45)
    axes[0].plot(quarters, paths["dscr_floor"], "k--", linewidth=2, label="Covenant floor")
    axes[0].set(title="Sample DSCR paths", xlabel="Quarter", ylabel="DSCR")
    axes[0].legend()
    for column in (paths["debt_yield"] * 100).T:
        axes[1].plot(quarters, column, alpha=0.45)
    axes[1].plot(quarters, paths["dy_floor"] * 100, "k--", linewidth=2, label="Covenant floor")
    axes[1].set(title="Sample debt-yield paths", xlabel="Quarter", ylabel="Debt yield (%)")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(output / "sample_paths.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(quarters, by_quarter["cumulative_any_breach_probability"] * 100, linewidth=2)
    ax.set(title="Cumulative covenant-breach probability", xlabel="Quarter", ylabel="Probability (%)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(output / "cumulative_breach_probability.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paths", type=int, default=200_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--config", type=Path,
                        help="JSON model inputs; restricted deal files belong under data/private")
    args = parser.parse_args()
    config = load_config(args.config) if args.config else ModelConfig()
    summary, by_quarter, paths = simulate(args.paths, args.seed, config)
    write_results(summary, by_quarter, paths, args.output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
