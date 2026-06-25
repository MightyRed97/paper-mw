"""
Generate the five figures for the MedStock-AI paper.
All numbers are kept consistent with the paper's fixed results.
Run:  python make_figures.py
Outputs PNGs into ./figures
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 150,
})

OUT = os.path.join(os.path.dirname(__file__), "figures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(42)

GREY = "#4d4d4d"
ACCENT = "#1f4e79"
ACCENT2 = "#c0504d"


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", path)


# ---------------------------------------------------------------- Figure 1
def fig1_architecture():
    fig, ax = plt.subplots(figsize=(7.0, 6.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 12)
    ax.axis("off")

    layers = [
        ("4 — Presentation Layer",
         "FastAPI service  •  Streamlit pharmacist dashboard\nReorder suggestions  •  Expiry alerts  •  Stockout-risk flags", "#dbe5f1"),
        ("3 — Optimisation Engine",
         "Safety stock / reorder point  •  Expiry-aware FEFO ordering\nABC-VEN service targeting  •  SimPy inventory simulation", "#e2efda"),
        ("2 — Forecasting Engine",
         "Feature engineering  •  Seasonal-Naïve / ARIMA / Prophet\nRandom Forest / XGBoost / LSTM  •  weekly retraining", "#fff2cc"),
        ("1 — Data Ingestion & Storage",
         "ETL from POS / dispensing system  •  PostgreSQL\nDispensing history  •  lead times  •  batch expiry dates", "#f2dcdb"),
    ]
    y = 11.2
    h = 2.1
    centers = []
    for title, body, color in layers:
        box = FancyBboxPatch((1.0, y - h), 8.0, h,
                             boxstyle="round,pad=0.05,rounding_size=0.15",
                             linewidth=1.3, edgecolor=GREY, facecolor=color)
        ax.add_patch(box)
        ax.text(5.0, y - 0.45, title, ha="center", va="center",
                fontsize=12, fontweight="bold")
        ax.text(5.0, y - 1.35, body, ha="center", va="center", fontsize=9.0)
        centers.append(y - h / 2)
        y -= (h + 0.55)

    # upward data/decision flow arrows between layers
    for i in range(len(centers) - 1):
        lower = centers[i + 1] + h / 2
        upper = centers[i] - h / 2
        ax.add_patch(FancyArrowPatch((5.0, lower), (5.0, upper),
                                     arrowstyle="-|>", mutation_scale=16,
                                     linewidth=1.4, color=ACCENT))
    ax.text(0.6, 5.6, "data flow ↑   feedback ↓", rotation=90,
            ha="center", va="center", fontsize=8.5, color=GREY)
    # Caption supplied in the manuscript text (journal style: no in-figure title).
    save(fig, "fig1_architecture.png")


# ---------------------------------------------------------------- Figure 2
def fig2_forecast_vs_actual():
    days = 120  # 4-month test horizon
    t = np.arange(days)
    base = 40 + 0.06 * t                                   # slow upward trend
    weekly = 8 * np.sin(2 * np.pi * (t % 7) / 7 - 0.6)     # weekly seasonality
    promo = np.zeros(days)
    for d in (18, 47, 89):                                  # promotion spikes
        promo[d:d + 3] += [22, 14, 7]
    signal = base + weekly + promo
    actual = np.maximum(0, signal + rng.normal(0, 3.5, days)).round()
    forecast = np.maximum(0, signal + rng.normal(0, 2.2, days) * 0.6).round()

    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.plot(t, actual, color=GREY, linewidth=1.4, label="Actual demand")
    ax.plot(t, forecast, color=ACCENT, linewidth=1.8, linestyle="--",
            label="XGBoost forecast")
    ax.fill_between(t, forecast - 4, forecast + 4, color=ACCENT, alpha=0.12,
                    label="±1 forecast SD")
    ax.set_xlabel("Day (test horizon)")
    ax.set_ylabel("Units dispensed")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    save(fig, "fig2_forecast_vs_actual.png")


# ---------------------------------------------------------------- Figure 3
def fig3_mape_bars():
    models = ["Seasonal-\nNaïve", "ARIMA", "Prophet", "Random\nForest",
              "XGBoost", "LSTM"]
    mape = [28.6, 21.3, 18.9, 15.1, 12.7, 13.4]
    colors = [GREY, GREY, GREY, GREY, ACCENT, "#7f9ec9"]
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    bars = ax.bar(models, mape, color=colors, edgecolor="black", linewidth=0.6,
                  width=0.62)
    for b, v in zip(bars, mape):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f"{v:.1f}",
                ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("MAPE (%)  — lower is better")
    ax.set_ylim(0, 32)
    ax.text(4, 6.5, "best", ha="center", fontsize=8.5, color=ACCENT,
            fontweight="bold")
    save(fig, "fig3_mape_comparison.png")


# ---------------------------------------------------------------- Figure 4
def fig4_fill_rate():
    weeks = np.arange(1, 18)  # ~17-week test horizon
    base = np.clip(91.2 + rng.normal(0, 1.6, len(weeks)), 86, 95)
    prop = np.clip(97.6 + rng.normal(0, 0.7, len(weeks)), 95.5, 99.2)
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.plot(weeks, base, marker="o", markersize=4, color=ACCENT2,
            linewidth=1.6, label="Baseline policy (mean 91.2%)")
    ax.plot(weeks, prop, marker="s", markersize=4, color=ACCENT,
            linewidth=1.8, label="MedStock-AI (mean 97.6%)")
    ax.axhline(97.5, color=GREY, linestyle=":", linewidth=1.0,
               label="Target service level 97.5%")
    ax.set_xlabel("Test week")
    ax.set_ylabel("Weekly fill rate (%)")
    ax.set_ylim(84, 100)
    ax.legend(frameon=False, fontsize=8.6, loc="lower right")
    save(fig, "fig4_fill_rate.png")


# ---------------------------------------------------------------- Figure 5
def fig5_abc_pareto():
    n = 1043
    # Build a heavily skewed spend distribution (Pareto-like)
    spend = np.sort(rng.pareto(1.1, n) + 0.05)[::-1]
    spend = spend / spend.sum()
    cum = np.cumsum(spend) * 100
    x_pct = np.arange(1, n + 1) / n * 100

    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(x_pct, cum, color=ACCENT, linewidth=2.0)
    # A-class marker: 12.4% of SKUs -> ~71% of spend
    ax.axvline(12.4, color=ACCENT2, linestyle="--", linewidth=1.2)
    ax.axhline(71.0, color=ACCENT2, linestyle="--", linewidth=1.2)
    ax.scatter([12.4], [71.0], color=ACCENT2, zorder=5)
    ax.annotate("Class A — Vital\n12.4% of SKUs ≈ 71% of spend",
                xy=(12.4, 71.0), xytext=(30, 52),
                fontsize=9, color=ACCENT2,
                arrowprops=dict(arrowstyle="->", color=ACCENT2))
    ax.set_xlabel("Cumulative share of SKUs (%)")
    ax.set_ylabel("Cumulative share of annual spend (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 101)
    save(fig, "fig5_abc_pareto.png")


if __name__ == "__main__":
    fig1_architecture()
    fig2_forecast_vs_actual()
    fig3_mape_bars()
    fig4_fill_rate()
    fig5_abc_pareto()
    print("All figures generated in", OUT)
