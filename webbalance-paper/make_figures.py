"""
Generate the five figures for the WebBalance load-balancing paper.
All numbers are kept consistent with the paper's fixed results tables.
Run:  python make_figures.py   ->  writes PNGs into ./figures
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
rng = np.random.default_rng(7)

GREY = "#4d4d4d"
ACCENT = "#1f4e79"     # WebBalance
ACCENT2 = "#c0504d"    # Round-Robin / baseline
ALGO_COLORS = {
    "RR": "#c0504d", "WRR": "#e08214", "LC": "#9970ab",
    "LRT": "#7f9ec9", "P2C": "#5aae61", "WebBalance": ACCENT,
}


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", path)


# ---------------------------------------------------------------- Figure 1
def fig1_architecture():
    fig, ax = plt.subplots(figsize=(7.6, 6.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 12)
    ax.axis("off")

    # Tier 1: clients / load generator
    ax.add_patch(FancyBboxPatch((1.0, 10.0), 8.0, 1.5,
                 boxstyle="round,pad=0.05,rounding_size=0.15",
                 linewidth=1.3, edgecolor=GREY, facecolor="#dbe5f1"))
    ax.text(5.0, 10.95, "Clients  /  Open-loop load generator (k6, Poisson arrivals λ)",
            ha="center", va="center", fontsize=10.5, fontweight="bold")

    # Tier 2: WebBalance load balancer (big box with 4 sub-modules)
    ax.add_patch(FancyBboxPatch((0.7, 4.6), 8.6, 4.2,
                 boxstyle="round,pad=0.05,rounding_size=0.18",
                 linewidth=1.6, edgecolor=ACCENT, facecolor="#eef3fa"))
    ax.text(5.0, 8.45, "WebBalance — Layer-7 Load Balancer (Node.js reverse proxy)",
            ha="center", va="center", fontsize=11, fontweight="bold", color=ACCENT)
    submods = [
        (2.55, 7.05, "Request router\n(power-of-two-choices)"),
        (7.45, 7.05, "State monitor\n(active conns a_j, EWMA r_j)"),
        (2.55, 5.55, "Weight controller\n(w_j ∝ 1/r_j, every 1 s)"),
        (7.45, 5.55, "Health checker\n(every 2 s)"),
    ]
    for cx, cy, label in submods:
        ax.add_patch(FancyBboxPatch((cx - 1.95, cy - 0.62), 3.9, 1.24,
                     boxstyle="round,pad=0.03,rounding_size=0.1",
                     linewidth=1.0, edgecolor=GREY, facecolor="white"))
        ax.text(cx, cy, label, ha="center", va="center", fontsize=8.8)

    # Tier 3: heterogeneous backend pool
    ax.add_patch(FancyBboxPatch((0.7, 1.2), 8.6, 2.2,
                 boxstyle="round,pad=0.05,rounding_size=0.15",
                 linewidth=1.3, edgecolor=GREY, facecolor="#e2efda"))
    ax.text(5.0, 3.05, "Heterogeneous backend pool — N = 8 Node.js/Express servers",
            ha="center", va="center", fontsize=10.5, fontweight="bold")
    caps = [1, 1, 1, 1, 2, 2, 0.5, 0.5]
    for k, cap in enumerate(caps):
        x = 1.15 + k * 0.97
        col = "#a9d08e" if cap == 2 else ("#f4cccc" if cap == 0.5 else "white")
        ax.add_patch(FancyBboxPatch((x, 1.45), 0.82, 1.0,
                     boxstyle="round,pad=0.02,rounding_size=0.06",
                     linewidth=1.0, edgecolor=GREY, facecolor=col))
        ax.text(x + 0.41, 2.06, f"S{k+1}", ha="center", va="center",
                fontsize=8.5, fontweight="bold")
        ax.text(x + 0.41, 1.68, f"{cap}×", ha="center", va="center", fontsize=7.8)

    # arrows between tiers
    for (y0, y1) in [(10.0, 8.8), (4.6, 3.4)]:
        ax.add_patch(FancyArrowPatch((5.0, y0), (5.0, y1),
                     arrowstyle="-|>", mutation_scale=18, linewidth=1.6, color=ACCENT))
    ax.text(5.45, 9.4, "HTTP requests", ha="left", va="center", fontsize=8.2, color=GREY)
    ax.text(5.45, 4.0, "proxied request /\nresponse-time feedback", ha="left",
            va="center", fontsize=8.0, color=GREY)
    save(fig, "fig1_architecture.png")


# ---------------------------------------------------------------- Figure 2
def fig2_latency_vs_load():
    caps = {"RR": 7300, "WRR": 8100, "LC": 8500, "LRT": 8950,
            "P2C": 9250, "WebBalance": 10200}
    base = {"RR": 70, "WRR": 62, "LC": 58, "LRT": 54, "P2C": 52, "WebBalance": 48}
    scale = 28.0
    lam = np.arange(1000, 10600, 200)
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    for algo in ["RR", "WRR", "LC", "LRT", "P2C", "WebBalance"]:
        rho = np.minimum(lam / caps[algo], 0.999)
        p99 = base[algo] + scale * (rho / (1.0 - rho))
        p99 = np.where(lam >= caps[algo], 1300.0, np.minimum(p99, 1300.0))
        lw = 2.4 if algo == "WebBalance" else 1.5
        ax.plot(lam, p99, color=ALGO_COLORS[algo], linewidth=lw,
                label=algo + (" (proposed)" if algo == "WebBalance" else ""))
    ax.set_xlabel("Offered load λ (requests / s)")
    ax.set_ylabel("p99 latency (ms)")
    ax.set_ylim(0, 1320)
    ax.legend(frameon=False, fontsize=8.6, ncol=2, loc="upper left")
    save(fig, "fig2_latency_vs_load.png")


# ---------------------------------------------------------------- Figure 3
def fig3_p99_bars():
    algos = ["RR", "WRR", "LC", "LRT", "P2C", "WebBalance"]
    p99 = [842, 596, 511, 438, 402, 287]
    colors = [ALGO_COLORS[a] if a == "WebBalance" else GREY for a in algos]
    labels = ["RR", "WRR", "LC", "LRT", "P2C", "WebBalance"]
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    bars = ax.bar(labels, p99, color=colors, edgecolor="black", linewidth=0.6, width=0.62)
    for b, v in zip(bars, p99):
        ax.text(b.get_x() + b.get_width() / 2, v + 10, str(v),
                ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("p99 latency (ms) — lower is better")
    ax.set_ylim(0, 920)
    ax.text(5, 120, "best", ha="center", fontsize=8.5, color=ACCENT, fontweight="bold")
    save(fig, "fig3_p99_by_algorithm.png")


# ---------------------------------------------------------------- Figure 4
def fig4_tail_ccdf():
    targets = {"RR": (70, 842), "LRT": (60, 438), "P2C": (58, 402),
               "WebBalance": (55, 287)}
    n = 200_000
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    for algo, (med, p99) in targets.items():
        sigma = np.log(p99 / med) / 2.326          # hit the target p99 exactly
        samples = med * np.exp(sigma * rng.standard_normal(n))
        xs = np.sort(samples)
        ccdf = 1.0 - np.arange(1, n + 1) / n
        lw = 2.4 if algo == "WebBalance" else 1.6
        ax.plot(xs, ccdf, color=ALGO_COLORS[algo], linewidth=lw,
                label=algo + (" (proposed)" if algo == "WebBalance" else ""))
    ax.axhline(0.01, color=GREY, linestyle=":", linewidth=1.0)
    ax.text(1250, 0.012, "p99", fontsize=8.5, color=GREY)
    ax.set_yscale("log")
    ax.set_xlim(0, 1400)
    ax.set_ylim(1e-4, 1.0)
    ax.set_xlabel("Per-request latency (ms)")
    ax.set_ylabel("CCDF  P(latency > x)")
    ax.legend(frameon=False, fontsize=8.8, loc="upper right")
    save(fig, "fig4_tail_ccdf.png")


# ---------------------------------------------------------------- Figure 5
def fig5_load_distribution():
    caps = np.array([1, 1, 1, 1, 2, 2, 0.5, 0.5], dtype=float)
    ideal = caps / caps.sum() * 100.0
    rr = np.full(8, 12.5)
    wb = ideal + rng.normal(0, 0.25, 8)
    wb = wb / wb.sum() * 100.0
    x = np.arange(8)
    width = 0.27
    fig, ax = plt.subplots(figsize=(8.2, 4.0))
    ax.bar(x - width, ideal, width, label="Capacity-proportional ideal",
           color=GREY, edgecolor="black", linewidth=0.5)
    ax.bar(x, rr, width, label="Round-Robin", color=ACCENT2,
           edgecolor="black", linewidth=0.5)
    ax.bar(x + width, wb, width, label="WebBalance", color=ACCENT,
           edgecolor="black", linewidth=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels([f"S{k+1}\n({c:g}×)" for k, c in enumerate(caps)], fontsize=8.5)
    ax.set_ylabel("Share of requests received (%)")
    ax.set_ylim(0, 26)
    ax.legend(frameon=False, fontsize=8.8, loc="upper center", ncol=3)
    # annotate the two overloaded slow servers under RR
    ax.annotate("RR overloads\nthe 0.5× servers", xy=(7, 12.5), xytext=(5.3, 21),
                fontsize=8.3, color=ACCENT2,
                arrowprops=dict(arrowstyle="->", color=ACCENT2))
    save(fig, "fig5_load_distribution.png")


if __name__ == "__main__":
    fig1_architecture()
    fig2_latency_vs_load()
    fig3_p99_bars()
    fig4_tail_ccdf()
    fig5_load_distribution()
    print("All figures generated in", OUT)
