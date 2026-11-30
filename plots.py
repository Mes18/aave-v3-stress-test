import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Style propre et professionnel
plt.style.use("seaborn-v0_8-whitegrid")
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["axes.edgecolor"] = "#333333"
plt.rcParams["axes.linewidth"] = 0.8


def generate_dashboard(csv_path: str = "stress_test_results.csv", output_path: str = "stress_test_dashboard.png"):
    df = pd.read_csv(csv_path)

    # Ordre logique des profils pour l'affichage
    profile_order = ["prudent", "modere", "agressif"]
    df["Profil_LTV"] = pd.Categorical(df["Profil_LTV"], categories=profile_order, ordered=True)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5.5), dpi=150)
    fig.suptitle(
        "Aave v3 Protocol Stress Test — GBM vs Merton Jump-Diffusion (Equal Volatility = 80%)",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )

    # ---------------------------------------------------------
    # GRAPHIQUE 1 : Heatmap 3x3 de l'Expected Shortfall 99% (Merton)
    # ---------------------------------------------------------
    merton_df = df[df["Modele"] == "Merton"]
    pivot_es = merton_df.pivot(index="Profil_LTV", columns="LT", values="ES_99_$") / 1e6  # en Millions $

    sns.heatmap(
        pivot_es,
        ax=axes[0],
        annot=True,
        fmt=".2f",
        cmap="YlOrRd",
        cbar_kws={"label": "ES 99% (Millions $)"},
        linewidths=1.5,
        linecolor="white",
        annot_kws={"size": 11, "weight": "bold"},
    )
    axes[0].set_title("1. Tail Risk (ES 99%) — Merton ($M)", fontsize=11, fontweight="bold", pad=12)
    axes[0].set_xlabel("Liquidation Threshold (LT)", fontsize=10, fontweight="bold")
    axes[0].set_ylabel("Profil Emprunteurs (LTV Initial)", fontsize=10, fontweight="bold")
    axes[0].set_yticklabels(["Prudent\n(30-50%)", "Modéré\n(45-65%)", "Agressif\n(60-72%)"], rotation=0)

    # ---------------------------------------------------------
    # GRAPHIQUE 2 : Bad Debt Moyenne (GBM vs Merton) par Profil & LT
    # ---------------------------------------------------------
    df["Config"] = df["Profil_LTV"].astype(str) + "\nLT=" + df["LT"].astype(str)
    configs = df["Config"].unique()
    x = np.arange(len(configs))
    width = 0.38

    gbm_vals = df[df["Modele"] == "GBM"]["BadDebt_Moy_$"].values / 1e3      # en milliers $
    merton_vals = df[df["Modele"] == "Merton"]["BadDebt_Moy_$"].values / 1e3

    axes[1].bar(x - width / 2, gbm_vals, width, label="GBM (Black-Scholes)", color="#4A90E2")
    axes[1].bar(x + width / 2, merton_vals, width, label="Merton (Jump-Diffusion)", color="#D9534F")

    axes[1].set_title("2. Bad Debt Moyenne : GBM vs Merton ($k)", fontsize=11, fontweight="bold", pad=12)
    axes[1].set_ylabel("Bad Debt Moyenne (Milliers $)", fontsize=10, fontweight="bold")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(configs, fontsize=8, rotation=45, ha="right")
    axes[1].legend(frameon=True, facecolor="white", fontsize=9)

    # ---------------------------------------------------------
    # GRAPHIQUE 3 : Probabilité d'apparition de Bad Debt (Merton)
    # ---------------------------------------------------------
    palette = {"prudent": "#2ECC71", "modere": "#F39C12", "agressif": "#E74C3C"}
    labels_fr = {"prudent": "Prudent (30-50%)", "modere": "Modéré (45-65%)", "agressif": "Agressif (60-72%)"}

    for prof in profile_order:
        sub = merton_df[merton_df["Profil_LTV"] == prof].sort_values("LT")
        axes[2].plot(
            sub["LT"].astype(str),
            sub["Prob_BadDebt_%"],
            marker="o",
            linewidth=2.5,
            markersize=8,
            color=palette[prof],
            label=labels_fr[prof],
        )

    axes[2].set_title("3. Probabilité de Bad Debt (%) — Merton", fontsize=11, fontweight="bold", pad=12)
    axes[2].set_xlabel("Liquidation Threshold (LT)", fontsize=10, fontweight="bold")
    axes[2].set_ylabel("Scénarios avec Bad Debt > 0 (%)", fontsize=10, fontweight="bold")
    axes[2].set_ylim(0, max(35, merton_df["Prob_BadDebt_%"].max() * 1.15))
    axes[2].legend(title="Profil Emprunteurs", frameon=True, facecolor="white", fontsize=9)

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches="tight")
    print(f"Dashboard sauvegardé avec succès dans '{output_path}'.")


if __name__ == "__main__":
    generate_dashboard()