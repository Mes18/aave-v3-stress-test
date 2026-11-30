from pool import Pool
from positions import generate_positions
from liquidation import process_step
from prices import DT

PRICE0, LT = 2000.0, 0.80
positions = generate_positions(n=500, price0=PRICE0, profile="agressif", seed=42)
total_debt = sum(p.debt_usd for p in positions)
pool = Pool(deposits=total_debt / 0.80, borrows=total_debt)

# Trajectoire de test : baisse modérée puis saut brutal (krach)
test_prices = [2000.0, 1750.0, 1550.0, 1450.0, 950.0]

for day, p in enumerate(test_prices):
    stats = process_step(pool, positions, price=p, lt=LT, dt=DT)
    print(
        f"Jour {day} | Prix={p:6.0f}$ | Liquidés={stats.n_liquidated:3d} | "
        f"ETH saisi={stats.eth_seized:7.1f} | Bad Debt={stats.bad_debt_created:10,.0f}$ | "
        f"U={pool.utilization:.1%}"
    )