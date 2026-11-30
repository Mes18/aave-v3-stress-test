from dataclasses import dataclass
from pool import Pool
from positions import Position

@dataclass
class StepStats:
    n_liquidated: int           # nombre de positions liquidées sur ce pas
    eth_seized: float           # volume total d'ETH saisi (servira pour la cascade à l'étape 5)
    debt_repaid: float          # dette remboursée au pool
    bad_debt_created: float     # dette irrécouvrable apparue sur ce pas

def process_step(
    pool: Pool,
    positions: list[Position],
    price: float,
    lt: float,
    dt: float,
    close_factor: float = 0.50,
    liq_bonus: float = 0.05,
) -> StepStats:
    """Fait avancer le protocole d'un pas de temps dt au prix donné de l'ETH."""
    # 1. Accumulation des intérêts sur le pool et sur chaque emprunteur
    interest_mult = pool.accrue(dt)
    for pos in positions:
        if pos.debt_usd > 0:
            pos.debt_usd *= (1.0 + interest_mult)

    n_liq = 0
    total_eth_seized = 0.0
    total_debt_repaid = 0.0
    total_bad_debt = 0.0

    # 2. Vérification et liquidation des positions avec HF < 1
    for pos in positions:
        hf = pos.health_factor(price, lt)
        if hf >= 1.0:
            continue

        n_liq += 1
        # Règle Aave v3 : si HF < 0.95, le liquidateur peut rembourser 100% de la dette
        cf = 1.0 if hf < 0.95 else close_factor
        target_repay = pos.debt_usd * cf

        # Collatéral nécessaire pour couvrir target_repay + la prime de 5%
        required_eth = (target_repay * (1.0 + liq_bonus)) / price

        if required_eth <= pos.collateral_eth:
            # Cas normal : assez de collatéral pour payer le liquidateur
            pos.collateral_eth -= required_eth
            pos.debt_usd -= target_repay
            total_eth_seized += required_eth
            total_debt_repaid += target_repay
        else:
            # Cas krach violent (Bad Debt) : tout le collatéral est saisi
            seized = pos.collateral_eth
            # Montant maximal que le liquidateur accepte de rembourser contre ce collatéral
            actual_repay = (seized * price) / (1.0 + liq_bonus)
            remaining_debt = pos.debt_usd - actual_repay

            pos.collateral_eth = 0.0
            pos.debt_usd = 0.0  # la dette restante est passée en perte (bad debt)

            total_eth_seized += seized
            total_debt_repaid += actual_repay
            total_bad_debt += remaining_debt

    # 3. Mise à jour de l'état global du pool
    pool.borrows = max(0.0, pool.borrows - total_debt_repaid - total_bad_debt)
    pool.deposits = max(0.0, pool.deposits - total_bad_debt)

    return StepStats(
        n_liquidated=n_liq,
        eth_seized=total_eth_seized,
        debt_repaid=total_debt_repaid,
        bad_debt_created=total_bad_debt,
    )