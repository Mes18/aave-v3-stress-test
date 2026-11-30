import copy
import numpy as np
import pandas as pd
import yfinance as yf

from pool import Pool
from positions import generate_positions
from prices import DT
from cascade import process_step_with_cascade

PRICE0 = 2000.0
N_POSITIONS = 500
MARKET_LIQ_USD = 30_000_000.0

PROFILES = ["prudent", "modere", "agressif"]
LT_VALUES = [0.75, 0.80, 0.85]

# Fenêtres historiques majeures sur ETH-USD
CRASH_EPISODES = {
    "COVID_Crash_2020": ("2020-02-15", "2020-04-15"),
    "May_2021_Crash":   ("2021-05-01", "2021-06-30"),
    "Luna_3AC_2022":    ("2022-05-01", "2022-07-01"),
    "FTX_Crash_2022":   ("2022-11-01", "2022-12-15"),
}


def fetch_normalized_episode(start: str, end: str, target_p0: float = PRICE0) -> np.ndarray:
    """Télécharge ETH-USD sur Yahoo Finance et normalise le prix de départ à target_p0."""
    df = yf.download("ETH-USD", start=start, end=end, progress=False, auto_adjust=True)
    # Gestion propre des colonnes MultiIndex selon la version de yfinance
    close = df["Close"].squeeze().dropna().to_numpy(dtype=float)
    return close * (target_p0 / close[0])


def run_historical_backtest() -> pd.DataFrame:
    episodes_data = {}
    for name, (start, end) in CRASH_EPISODES.items():
        prices = fetch_normalized_episode(start, end)
        max_dd = (prices.min() / prices[0] - 1.0) * 100.0
        episodes_data[name] = (prices, max_dd)
        print(f"Épisode chargé : {name:18s} | Jours : {len(prices):2d} | Drawdown max : {max_dd:6.1f} %")

    results = []

    for episode_name, (price_path, max_dd) in episodes_data.items():
        for profile in PROFILES:
            base_positions = generate_positions(
                n=N_POSITIONS, price0=PRICE0, profile=profile, seed=100
            )
            initial_debt = sum(p.debt_usd for p in base_positions)
            base_pool = Pool(deposits=initial_debt / 0.80, borrows=initial_debt)

            for lt in LT_VALUES:
                positions = copy.deepcopy(base_positions)
                pool = copy.deepcopy(base_pool)

                tot_liq = 0
                tot_bad_debt = 0.0
                max_rounds = 0

                for price in price_path[1:]:
                    stats = process_step_with_cascade(
                        pool=pool,
                        positions=positions,
                        price=float(price),
                        lt=lt,
                        dt=DT,
                        market_liquidity_usd=MARKET_LIQ_USD,
                    )
                    tot_liq += stats.n_liquidated
                    tot_bad_debt += stats.bad_debt_created
                    max_rounds = max(max_rounds, stats.cascade_rounds)

                results.append(
                    {
                        "Episode": episode_name,
                        "Max_Drawdown_%": round(max_dd, 1),
                        "Profil_LTV": profile,
                        "LT": lt,
                        "Events_Liq": tot_liq,
                        "BadDebt_$": round(tot_bad_debt),
                        "BadDebt_%_Dette": round((tot_bad_debt / initial_debt) * 100.0, 2),
                        "Max_Cascade_Vagues": max_rounds,
                    }
                )

    return pd.DataFrame(results)


if __name__ == "__main__":
    df_hist = run_historical_backtest()
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    print("\n=== BACKTEST HISTORIQUE : 9 CONFIGURATIONS SUR 4 KRACHS ETH ===")
    print(df_hist.to_string(index=False))
    df_hist.to_csv("historical_backtest_results.csv", index=False)