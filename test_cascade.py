import copy
from pool import Pool
from positions import generate_positions
from liquidation import process_step
from cascade import process_step_with_cascade
from prices import DT

PRICE0 = 2000.0
SHOCK_PRICE = 1450.0
LT = 0.80

# 1. Création de deux clones strictement identiques (1000 emprunteurs agressifs)
pos_sans_cascade = generate_positions(n=1000, price0=PRICE0, profile="agressif", seed=42)
pos_avec_cascade = copy.deepcopy(pos_sans_cascade)

total_debt = sum(p.debt_usd for p in pos_sans_cascade)
pool_sans = Pool(deposits=total_debt / 0.80, borrows=total_debt)
pool_avec = copy.deepcopy(pool_sans)

# 2. Exécution du choc SANS impact de prix (prix exogène fixe)
s1 = process_step(
    pool=pool_sans,
    positions=pos_sans_cascade,
    price=SHOCK_PRICE,
    lt=LT,
    dt=DT,
)

# 3. Exécution du même choc AVEC cascade de liquidations (liquidité marché = 30M$)
s2 = process_step_with_cascade(
    pool=pool_avec,
    positions=pos_avec_cascade,
    price=SHOCK_PRICE,
    lt=LT,
    dt=DT,
    market_liquidity_usd=30_000_000.0,
)

# 4. Affichage comparatif
print("=== RÉSULTAT DU STRESS TEST (Choc ETH : 2000$ -> 1450$) ===")
print(
    f"SANS cascade | Liquidés : {s1.n_liquidated:4d} | "
    f"Prix final : {SHOCK_PRICE:7.1f}$ | Bad Debt : {s1.bad_debt_created:10,.0f}$"
)
print(
    f"AVEC cascade | Liquidés : {s2.n_liquidated:4d} | "
    f"Prix final : {s2.final_price:7.1f}$ | Bad Debt : {s2.bad_debt_created:10,.0f}$ "
    f"({s2.cascade_rounds} vagues)"
)