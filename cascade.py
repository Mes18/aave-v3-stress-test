from dataclasses import dataclass
from pool import Pool
from positions import Position
from liquidation import process_step

@dataclass
class CascadeStats:
    n_liquidated: int
    eth_seized: float
    debt_repaid: float
    bad_debt_created: float
    cascade_rounds: int
    initial_price: float
    final_price: float

def process_step_with_cascade(
    pool: Pool,
    positions: list[Position],
    price: float,
    lt: float,
    dt: float,
    market_liquidity_usd: float = 50_000_000.0,
    impact_factor: float = 0.50,
    close_factor: float = 0.50,
    liq_bonus: float = 0.05,
    max_rounds: int = 10,
) -> CascadeStats:
    """Exécute un pas de temps avec cascade et épuisement dynamique de la liquidité."""
    current_price = price
    remaining_liq = market_liquidity_usd
    tot_liq = 0
    tot_eth = 0.0
    tot_repaid = 0.0
    tot_bad = 0.0
    rounds = 0

    for r in range(max_rounds):
        step_dt = dt if r == 0 else 0.0

        stats = process_step(
            pool=pool,
            positions=positions,
            price=current_price,
            lt=lt,
            dt=step_dt,
            close_factor=close_factor,
            liq_bonus=liq_bonus,
        )

        tot_liq += stats.n_liquidated
        tot_eth += stats.eth_seized
        tot_repaid += stats.debt_repaid
        tot_bad += stats.bad_debt_created

        if stats.n_liquidated == 0 or stats.eth_seized <= 0:
            break

        rounds += 1

        # 1. Impact de marché calculé sur la liquidité RESTANTE (et non plus initiale)
        sold_usd = stats.eth_seized * current_price
        price_drop_pct = min(0.50, impact_factor * (sold_usd / remaining_liq))
        current_price *= (1.0 - price_drop_pct)

        # 2. Épuisement du carnet / retrait des market makers (avec plancher à 10% de la liq initiale)
        remaining_liq = max(0.10 * market_liquidity_usd, remaining_liq - sold_usd)

    return CascadeStats(
        n_liquidated=tot_liq,
        eth_seized=tot_eth,
        debt_repaid=tot_repaid,
        bad_debt_created=tot_bad,
        cascade_rounds=rounds,
        initial_price=price,
        final_price=current_price,
    )