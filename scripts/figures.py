"""Static charts used in the reports. Blue is always day, orange is always night."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from zippto import config as C

DAY, NIGHT, INK, MUTED, GRID = "#2a78d6", "#eb6834", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "axes.grid.axis": "y", "grid.color": GRID, "axes.axisbelow": True,
                     "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlesize": 10})


def _save(fig, name):
    C.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(C.FIGURES_DIR / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def _bars(ax, labels, values, colors, fmt):
    bars = ax.bar(labels, values, color=colors, width=0.62)
    ax.bar_label(bars, labels=[fmt.format(v) for v in values], padding=3, color=INK, fontsize=8)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.margins(y=0.15)


def build(r):
    fig, ax = plt.subplots(figsize=(7, 3))
    band = r["by_band"]
    _bars(ax, band["hour_band"].astype(str), band["contribution_per_order"],
          [NIGHT if b == "00-04" else DAY for b in band["hour_band"].astype(str)], "{:,.0f}")
    ax.set_title("Contribution margin per order by hour band (Rs, weeks 9-16)")
    _save(fig, "cm_by_hour_band")

    fig, ax = plt.subplots(figsize=(7, 3))
    night = r["by_city"][r["by_city"]["period"] == "Night"].sort_values("contribution_per_order")
    _bars(ax, night["city"], night["contribution_per_order"], NIGHT, "{:,.1f}")
    ax.set_title("Night contribution margin per order by city (Rs, weeks 9-16)")
    _save(fig, "night_cm_by_city")

    fig, ax = plt.subplots(figsize=(7, 3))
    w = r["weekly"]
    for period, color in (("Day", DAY), ("Night", NIGHT)):
        part = w[w["period"] == period]
        ax.plot(part["week"], part["contribution_per_order"], color=color, linewidth=2,
                marker="o", markersize=4, label=period)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(range(1, 17))
    ax.set_xlabel("Week (night delivery starts in week 9)")
    ax.set_title("Contribution margin per order by week (Rs)")
    ax.legend(frameon=False)
    _save(fig, "weekly_cm")

    fig, ax = plt.subplots(figsize=(7, 3))
    e = r["weekly_effect"]
    ax.fill_between(e["week"], e["lift_ci_low"], e["lift_ci_high"], color=NIGHT, alpha=0.18, linewidth=0,
                    label="95% confidence interval")
    ax.plot(e["week"], e["lift_pct"], color=NIGHT, linewidth=2, marker="o", markersize=5, label="Lift")
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("Week")
    ax.set_title("Lift in night orders per customer from free delivery (%)")
    ax.legend(frameon=False)
    _save(fig, "experiment_weekly_lift")

    fig, ax = plt.subplots(figsize=(7, 3))
    history = r["weekly_volume"].query("week >= 9")
    f = r["forecast"]
    ax.plot(history["week"], history["Night"], color=NIGHT, linewidth=2, marker="o", markersize=4, label="Actual")
    ax.plot(f["week"], f["forecast_orders"], color=NIGHT, linewidth=2, linestyle="--", label="Forecast")
    ax.fill_between(f["week"], f["low"], f["high"], color=NIGHT, alpha=0.18, linewidth=0, label="Approx. 95% range")
    ax.set_ylim(0, history["Night"].max() * 1.2)
    ax.set_title("Night orders per week: actual and four-week forecast")
    ax.set_xlabel("Week")
    ax.legend(frameon=False, loc="lower left")
    _save(fig, "night_forecast")
