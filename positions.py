from dataclasses import dataclass
import numpy as np

@dataclass
class Position:
    collateral_eth: float   # quantité d'ETH déposée en garantie
    debt_usd: float         # dette en USDC (1 USDC = 1 $)

    def collateral_value(self, price: float) -> float:
        return self.collateral_eth * price

    def ltv(self, price: float) -> float:
        if self.collateral_eth <= 0:
            return float("inf")
        return self.debt_usd / self.collateral_value(price)

    def health_factor(self, price: float, lt: float) -> float:
        if self.debt_usd <= 0:
            return float("inf")
        return (self.collateral_value(price) * lt) / self.debt_usd

    def is_liquidable(self, price: float, lt: float) -> bool:
        return self.health_factor(price, lt) < 1.0

    def liquidation_price(self, lt: float) -> float:
        if self.collateral_eth <= 0:
            return float("inf")
        return self.debt_usd / (self.collateral_eth * lt)

LTV_PROFILES = {
    "prudent":  (0.30, 0.50),
    "modere":   (0.45, 0.65),
    "agressif": (0.60, 0.72),
}

def generate_positions(n: int, price0: float, profile: str, seed: int | None = None) -> list[Position]:
    rng = np.random.default_rng(seed)
    lo, hi = LTV_PROFILES[profile]
    collateral = rng.lognormal(mean=np.log(10), sigma=1.0, size=n)
    ltv0 = rng.uniform(lo, hi, size=n)
    debt = ltv0 * collateral * price0
    return [Position(float(c), float(d)) for c, d in zip(collateral, debt)]