import numpy as np

DT = 1 / 365  # marchés crypto ouverts 24/7

def _to_prices(s0: float, log_ret: np.ndarray) -> np.ndarray:
    n_paths = log_ret.shape[0]
    log_paths = np.cumsum(log_ret, axis=1)
    log_paths = np.hstack([np.zeros((n_paths, 1)), log_paths])
    return s0 * np.exp(log_paths)

def simulate_gbm(s0: float, mu: float, sigma: float, n_steps: int, n_paths: int,
                 dt: float = DT, seed: int | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n_paths, n_steps))
    log_ret = (mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * z
    return _to_prices(s0, log_ret)

def simulate_merton(s0: float, mu: float, sigma: float, lam: float, mu_j: float, sigma_j: float,
                    n_steps: int, n_paths: int, dt: float = DT, seed: int | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    kappa = np.exp(mu_j + 0.5 * sigma_j**2) - 1.0
    z = rng.standard_normal((n_paths, n_steps))
    n_jumps = rng.poisson(lam * dt, size=(n_paths, n_steps))
    z_j = rng.standard_normal((n_paths, n_steps))
    jump_sum = mu_j * n_jumps + sigma_j * np.sqrt(n_jumps) * z_j
    drift = (mu - 0.5 * sigma**2 - lam * kappa) * dt
    log_ret = drift + sigma * np.sqrt(dt) * z + jump_sum
    return _to_prices(s0, log_ret)

def merton_sigma_for_total_vol(total_vol: float, lam: float, mu_j: float, sigma_j: float) -> float:
    jump_var = lam * (mu_j**2 + sigma_j**2)
    return float(np.sqrt(total_vol**2 - jump_var))