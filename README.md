# Aave v3 DeFi Protocol Risk & Stress Testing Simulator

A quantitative risk engine and Monte Carlo stress-testing framework for **Aave v3-style DeFi lending protocols** (ETH collateral / USDC debt). This project evaluates protocol insolvency risk (**Bad Debt**, **VaR 99%**, and **Expected Shortfall 99%**) by comparing **Geometric Brownian Motion (GBM)** against **Merton Jump-Diffusion** at equal annualized volatility, incorporating **endogenous liquidation cascades**, **historical crypto crash backtesting**, and **live on-chain verification** against the Aave v3 smart contract on Base Sepolia.

![Aave v3 Stress Test Dashboard](stress_test_dashboard.png)

---

## Key Findings

1. **Standard Diffusion (GBM) Severely Underestimates DeFi Tail Risk**  
   At identical annualized volatility ($\sigma_{\text{total}} = 80\%$, 90-day horizon, 200 Monte Carlo paths, 500 borrowers), GBM produces almost zero bad debt (0%–1.5% insolvency probability across all 9 configurations). Under **Merton Jump-Diffusion**, insolvency probability jumps to **7.5%–27.0%**, with **99% Expected Shortfall reaching $2.06M** (~19% of initial debt) for aggressive borrowers at $\text{LT} = 0.85$.
2. **Liquidation Cascades Amplify Losses Endogenously**  
   In a single-step shock ($2,000 $\to$ $1,450 ETH, 1,000 aggressive positions, $30M market liquidity), accounting for market impact and dynamic order-book depletion drives the effective clearing price down to **$910.8** across 2 cascade waves, nearly doubling bad debt from **$119,497** to **$222,935** (+86.6%).
3. **Crash Velocity Matters More Than Cumulative Drawdown**  
   Historical backtests on ETH-USD show that the gradual **Luna/3AC 2022** drawdown (**-64.9%**) causes at most **0.78%** bad debt (liquidators clear positions smoothly over days), whereas the sudden gap down during the **COVID-19 March 2020** crash (**-58.2%**) causes up to **23.48%** bad debt ($2.12M).
4. **On-Chain Fidelity**  
   [`sepolia_check.py`](sepolia_check.py) queries Aave v3's live `Pool.getUserAccountData(address)` on **Base Sepolia** via raw ABI-encoded JSON-RPC `eth_call` (zero Web3 dependencies) and reconciles the smart contract's WAD-scaled Health Factor directly against the Python model.

---

## Protocol & Mathematical Model

### 1. Price Dynamics (`prices.py`)
Both models operate on a 24/7 crypto calendar ($\Delta t = 1/365$, $\mu = 0$, $\sigma_{\text{total}} = 80\%$):
- **GBM (Black-Scholes):**
  $$\ln\left(\frac{S_{t+\Delta t}}{S_t}\right) = \left(\mu - \frac{1}{2}\sigma^2\right)\Delta t + \sigma\sqrt{\Delta t}\,Z$$
- **Merton Jump-Diffusion (Variance-Matched):**
  $$\ln\left(\frac{S_{t+\Delta t}}{S_t}\right) = \left(\mu - \frac{1}{2}\sigma_{\text{diff}}^2 - \lambda\kappa\right)\Delta t + \sigma_{\text{diff}}\sqrt{\Delta t}\,Z + \sum_{k=1}^{N_t} Y_k$$
  where $N_t \sim \text{Poisson}(\lambda\Delta t)$, $Y_k \sim \mathcal{N}(\mu_J, \sigma_J^2)$, $\kappa = e^{\mu_J + \frac{1}{2}\sigma_J^2} - 1$, and $\sigma_{\text{diff}} = \sqrt{\sigma_{\text{total}}^2 - \lambda(\mu_J^2 + \sigma_J^2)}$ so both models share the exact same total variance ($\lambda = 4/\text{yr}$, $\mu_J = -0.25$, $\sigma_J = 0.15$).

### 2. Borrower Positions & Health Factor (`positions.py`)
Each position holds log-normally distributed ETH collateral ($\text{median} = 10\text{ ETH}$, $\sigma = 1.0$) and USDC debt sampled across three borrower risk profiles:
- `prudent`: initial LTV $\in [30\%, 50\%]$
- `modere`: initial LTV $\in [45\%, 65\%]$
- `agressif`: initial LTV $\in [60\%, 72\%]$

$$\text{HF} = \frac{\text{Collateral}_{\text{ETH}} \times P_{\text{ETH}} \times \text{LT}}{\text{Debt}_{\text{USDC}}}$$

A position becomes liquidatable whenever $\text{HF} < 1.0$.

### 3. Aave v3 Two-Slope Interest Rate Curve (`pool.py`)
With pool utilization $U = \text{Borrows} / \text{Deposits}$, optimal utilization $U^* = 80\%$, $R_0 = 0\%$, $\text{slope}_1 = 4\%$, $\text{slope}_2 = 60\%$, and reserve factor $f_r = 10\%$:

$$R_{\text{borrow}}(U) = \begin{cases} R_0 + \frac{U}{U^*}\,\text{slope}_1 & \text{if } U \le U^* \\ R_0 + \text{slope}_1 + \frac{U - U^*}{1 - U^*}\,\text{slope}_2 & \text{if } U > U^* \end{cases}$$

$$R_{\text{deposit}}(U) = R_{\text{borrow}}(U) \cdot U \cdot (1 - f_r)$$

### 4. Liquidation Mechanics & Bad Debt (`liquidation.py`)
Implements Aave v3 liquidation rules:
- **Close Factor**: $50\%$ if $0.95 \le \text{HF} < 1.0$, escalating to **$100\%$** if $\text{HF} < 0.95$.
- **Liquidation Bonus**: $5\%$ incentive paid in seized ETH collateral.
- **Bad Debt**: When seized collateral cannot cover the target debt repayment plus the $5\%$ bonus, all remaining collateral is liquidated, and the uncovered debt is written off against pool deposits.

### 5. Endogenous Liquidation Cascade (`cascade.py`)
Within a single time step, seized ETH sold into the market pushes the spot price down iteratively (up to 10 intra-step waves) while depleting order-book liquidity (floored at 10% of initial liquidity $L_0 = \$30\text{M}$):

$$\Delta P_r = \min\left(0.50,\; \alpha \cdot \frac{\text{Sold}_{\text{USD}, r}}{L_r}\right), \qquad L_{r+1} = \max\left(0.10\,L_0,\; L_r - \text{Sold}_{\text{USD}, r}\right)$$

---

## Benchmark Results

### Monte Carlo Stress Test (90-Day Horizon, 200 Paths, $\sigma = 80\%$)

| LTV Profile | LT | Model | Initial Debt ($) | Avg Liquidations | Bad Debt Prob (%) | Avg Bad Debt ($) | VaR 99% ($) | ES 99% ($) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Prudent (30–50%) | 0.75 | GBM / **Merton** | 6,565,193 | 153.6 / **97.4** | 0.0 / **7.5** | 0 / **4,366** | 0 / **136,017** | 0 / **181,832** |
| Prudent (30–50%) | 0.80 | GBM / **Merton** | 6,565,193 | 140.7 / **83.0** | 0.0 / **8.5** | 0 / **9,276** | 0 / **212,959** | 0 / **345,966** |
| Prudent (30–50%) | 0.85 | GBM / **Merton** | 6,565,193 | 141.5 / **75.1** | 0.5 / **9.0** | 4 / **13,897** | 0 / **349,336** | 4 / **502,260** |
| Moderate (45–65%) | 0.75 | GBM / **Merton** | 9,033,286 | 472.5 / **294.3** | 0.0 / **12.5** | 0 / **20,104** | 0 / **528,674** | 0 / **789,848** |
| Moderate (45–65%) | 0.80 | GBM / **Merton** | 9,033,286 | 470.2 / **260.7** | 0.0 / **19.0** | 0 / **44,201** | 0 / **894,576** | 0 / **1,240,235** |
| Moderate (45–65%) | 0.85 | GBM / **Merton** | 9,033,286 | 510.4 / **254.1** | 1.5 / **19.5** | 70 / **75,555** | 240 / **1,362,186** | 6,919 / **1,503,897** |
| Aggressive (60–72%) | 0.75 | GBM / **Merton** | 10,849,777 | 812.0 / **518.6** | 0.0 / **18.0** | 0 / **42,666** | 0 / **731,220** | 0 / **1,334,850** |
| Aggressive (60–72%) | 0.80 | GBM / **Merton** | 10,849,777 | 844.6 / **467.8** | 0.0 / **25.0** | 0 / **72,417** | 0 / **1,212,392** | 0 / **1,519,571** |
| Aggressive (60–72%) | 0.85 | GBM / **Merton** | 10,849,777 | 961.6 / **476.5** | 1.0 / **27.0** | 36 / **111,048** | 0 / **1,738,393** | 3,585 / **2,057,103** |

*Full output available in [`stress_test_results.csv`](stress_test_results.csv).*

### Historical ETH-USD Crash Backtest Summary

| Episode | Window | Max Drawdown | Worst Bad Debt (% of Initial Debt) | Max Cascade Waves |
| :--- | :---: | :---: | :---: | :---: |
| **COVID Crash 2020** | Feb–Apr 2020 | -58.2% | **23.48%** ($2,121,086 — Moderate, LT=0.85) | 10 |
| **May 2021 Crash** | May–Jun 2021 | -38.4% | **0.00%** ($0 across all 9 configs) | 9 |
| **Luna / 3AC 2022** | May–Jul 2022 | -64.9% | **0.78%** ($51,063 — Prudent, LT=0.85) | 10 |
| **FTX Crash 2022** | Nov–Dec 2022 | -30.4% | **1.93%** ($209,716 — Aggressive, LT=0.85) | 10 |

*Full 36-row breakdown available in [`historical_backtest_results.csv`](historical_backtest_results.csv).*

---

## Project Structure

```text
.
├── prices.py                        # GBM & variance-matched Merton Jump-Diffusion price generators
├── positions.py                     # Borrower Position model (LTV, Health Factor, profiles)
├── pool.py                          # Aave v3 two-slope interest rate pool & interest accrual
├── liquidation.py                   # Aave v3 single-step liquidation & bad debt engine
├── cascade.py                       # Multi-wave liquidation cascade with dynamic liquidity depletion
├── simulation.py                    # Monte Carlo benchmark (9 configs x 2 models -> CSV)
├── backtest.py                      # Historical ETH-USD crash backtesting via yfinance -> CSV
├── plots.py                         # 3-panel risk dashboard generator (heatmap, bar, tail prob)
├── sepolia_check.py                 # Live on-chain Health Factor verification on Aave v3 (Base Sepolia)
├── test_liquidation.py              # Step-by-step liquidation sanity test
├── test_cascade.py                  # Shock comparison: with vs. without liquidation cascade
├── stress_test_results.csv          # Saved Monte Carlo benchmark results
├── historical_backtest_results.csv  # Saved historical crash backtest results
├── stress_test_dashboard.png        # Generated 3-panel visualization dashboard
├── requirements.txt                 # Python dependencies
└── README.md
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Unit & Stress Scenarios
```bash
# Verify single-step liquidation and bad debt mechanics
python test_liquidation.py

# Compare a sharp ETH shock ($2,000 -> $1,450) with vs. without cascades
python test_cascade.py
```

### 3. Run the Full Monte Carlo Benchmark & Regenerate Dashboard
```bash
python simulation.py
python plots.py
```

### 4. Run Historical ETH Crash Backtests
```bash
python backtest.py
```

### 5. Live On-Chain Verification (Aave v3 on Base Sepolia)
```bash
python sepolia_check.py
```
Queries the live Base Sepolia RPC (`https://sepolia.base.org`), decodes the 6 `uint256` ABI words returned by `Pool.getUserAccountData(address)`, and verifies exact numerical agreement between the smart contract's Health Factor and the Python formula.

---

## Disclaimer

This project is built for educational and quantitative research purposes. Simplified assumptions (single-collateral pool, constant liquidation bonus, parametric market impact curve) are used to isolate and study tail risk and liquidation cascade dynamics.
