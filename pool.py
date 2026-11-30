from dataclasses import dataclass
# VOIR NOTES
@dataclass
class Pool:
    deposits: float                 # total déposé dans le pool (USDC)
    borrows: float                  # total emprunté (USDC)
    r0: float = 0.0                 # taux de base
    u_opt: float = 0.80             # utilisation optimale U*
    slope1: float = 0.04            # taux atteint à U* (pente 1) FIRST SLOPE
    slope2: float = 0.60            # surplus de taux entre U* et 100 % (pente 2) SECOND SLOPE
    reserve_factor: float = 0.10    # part des intérêts gardée par le protocole

    @property
    def utilization(self) -> float:
        """U = emprunté / déposé."""
        return self.borrows / self.deposits if self.deposits > 0 else 0.0

    def borrow_rate(self) -> float:
        """Courbe de taux à deux pentes."""
        u = self.utilization
        if u <= self.u_opt:
            return self.r0 + (u / self.u_opt) * self.slope1            # R(U) = R_0 + (U/U*)* slope1 : lineairment en slope1
        excess = (u - self.u_opt) / (1.0 - self.u_opt)
        return self.r0 + self.slope1 + excess * self.slope2             # R(U) = R_0 + slope1 + (U - U*)/(1 - U*)* slope2: lineairment en slope2

    def deposit_rate(self) -> float:
        """Taux perçu par les déposants."""
        return self.borrow_rate() * self.utilization * (1.0 - self.reserve_factor)

    def accrue(self, dt: float) -> float:
        """NOUVEAU (pour l'étape 4) : fait grossir les dettes et dépôts sur un pas de temps dt."""
        b_rate = self.borrow_rate()
        d_rate = self.deposit_rate()
        self.borrows *= (1.0 + b_rate * dt)      #on augmente juste les interets à chaque pas de temps pour les deposits and borrowers
        self.deposits *= (1.0 + d_rate * dt)      #---
        return b_rate * dt  # facteur de croissance de la dette de chaque emprunteur