import copy
import numpy as np
import pandas as pd

from pool import Pool
from positions import generate_positions
from prices import DT, simulate_gbm, simulate_merton, merton_sigma_for_total_vol
from cascade import process_step_with_cascade

# --- Paramètres globaux du Stress Test ---
PRICE0 = 2000.0
N_POSITIONS = 500
N_PATHS = 200          # Monte Carlo (passe à 1000+ pour le run final)
N_STEPS = 90           # Horizon de stress test : 90 jours
TOTAL_VOL = 0.80       # Volatilité annualisée totale : 80 %
MU = 0.0               # Drift neutre (stress test pur)

# Paramètres des sauts de Merton (krachs crypto)
LAM = 4.0              # En moyenne 4 sauts par an
MU_J = -0.25           # Saut moyen de -25 % (log-jump)
SIGMA_J = 0.15         # Dispersion de la taille du krach

# Paramètres de liquidité de marché
MARKET_LIQ_USD = 30_000_000.0

PROFILES = ["prudent", "modere", "agressif"]
LT_VALUES = [0.75, 0.80, 0.85]


def run_single_path(
    price_path: np.ndarray,
    base_positions: list,
    base_pool: Pool,
    lt: float,
) -> dict:
    """Simule une trajectoire complète (90 jours) et retourne les métriques de risque."""
    positions = copy.deepcopy(base_positions)
    pool = copy.deepcopy(base_pool)

    total_liq = 0
    total_bad_debt = 0.0
    max_rounds = 0

    # On parcourt la trajectoire de t=1 à t=N_STEPS (t=0 est le prix initial PRICE0)
    for price in price_path[1:]:
        stats = process_step_with_cascade(
            pool=pool,
            positions=positions,
            price=float(price),
            lt=lt,
            dt=DT,
            market_liquidity_usd=MARKET_LIQ_USD,
        )
        total_liq += stats.n_liquidated
        total_bad_debt += stats.bad_debt_created
        max_rounds = max(max_rounds, stats.cascade_rounds)

        # Arrêt anticipé si toutes les positions ont déjà été liquidées
        if pool.borrows <= 1e-6:
            break

    return {
        "n_liquidated": total_liq,
        "bad_debt": total_bad_debt,
        "max_cascade_rounds": max_rounds,
        "insolvent": 1 if total_bad_debt > 0 else 0,
    }


def run_benchmark() -> pd.DataFrame:
    """Exécute les 9 configurations sous GBM et sous Merton (à variance égale)."""
    # 1. Génération des deux matrices de prix (N_PATHS, N_STEPS + 1)
    gbm_paths = simulate_gbm(
        s0=PRICE0, mu=MU, sigma=TOTAL_VOL, n_steps=N_STEPS, n_paths=N_PATHS, seed=42
    )

    sigma_diff = merton_sigma_for_total_vol(TOTAL_VOL, LAM, MU_J, SIGMA_J)
    merton_paths = simulate_merton(
        s0=PRICE0,
        mu=MU,
        sigma=sigma_diff,
        lam=LAM,
        mu_j=MU_J,
        sigma_j=SIGMA_J,
        n_steps=N_STEPS,
        n_paths=N_PATHS,
        seed=42,
    )

    results = []

    for profile in PROFILES:
        # Même population de base pour comparer équitablement les 3 valeurs de LT
        base_positions = generate_positions(
            n=N_POSITIONS, price0=PRICE0, profile=profile, seed=100
        )
        initial_debt = sum(p.debt_usd for p in base_positions)
        base_pool = Pool(deposits=initial_debt / 0.80, borrows=initial_debt)

        for lt in LT_VALUES:
            for model_name, paths in [("GBM", gbm_paths), ("Merton", merton_paths)]:
                path_metrics = [
                    run_single_path(paths[i], base_positions, base_pool, lt)
                    for i in range(N_PATHS)
                ]

                bad_debts = np.array([m["bad_debt"] for m in path_metrics])
                liq_counts = np.array([m["n_liquidated"] for m in path_metrics])
                prob_insolv = np.mean([m["insolvent"] for m in path_metrics]) * 100.0

                # VaR 99 % et Expected Shortfall (CVaR 99 %) sur la Bad Debt
                var_99 = np.percentile(bad_debts, 99)
                es_99 = bad_debts[bad_debts >= var_99].mean()

                results.append(
                    {
                        "Profil_LTV": profile,
                        "LT": lt,
                        "Modele": model_name,
                        "Dette_Init_$": round(initial_debt),
                        "Liq_Moy": round(liq_counts.mean(), 1),
                        "Prob_BadDebt_%": round(prob_insolv, 1),
                        "BadDebt_Moy_$": round(bad_debts.mean()),
                        "VaR_99_$": round(var_99),
                        "ES_99_$": round(es_99),
                    }
                )

    return pd.DataFrame(results)


if __name__ == "__main__":
    print("Lancement du stress test Monte Carlo (9 configurations x 2 modèles)...")
    df = run_benchmark()
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    print("\n=== TABLEAU COMPARATIF : GBM vs MERTON JUMP-DIFFUSION ===")
    print(df.to_string(index=False))
    df.to_csv("stress_test_results.csv", index=False)
    print("\nRésultats sauvegardés dans 'stress_test_results.csv'.")