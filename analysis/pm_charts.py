#!/usr/bin/env python3
"""Project-management charts for the journal version.
  PM2 risk matrix : the risk register placed on a 5x5 probability-impact grid.
  PM3 break-even  : avoided annualized loss (ALE) vs mitigation cost, per attack class
                    -- reuses the paper's exact cost model (model/cost.py) so figures agree.
Result-grounded where it uses measured data (PM3); PM2 uses the pre-mitigation ratings
from the risk register (journal/pm_tables.tex)."""
import csv
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/analysis")
sys.path.insert(0, f"{ROOT}/model")
import yaml  # noqa: E402
import figstyle  # noqa: E402
import cost as costmod  # noqa: E402

FIG = f"{ROOT}/figures"
COL = figstyle.ATK
ATK_LABEL = figstyle.ATK_LABEL
figstyle.apply()


# ----------------------------------------------------------------- PM2 risk matrix
# (id, probability 1-5, impact 1-5, realized?)  -- mirrors the risk register table
RISKS = [
    ("R1", 2, 5, False), ("R2", 3, 4, True), ("R3", 3, 3, True), ("R4", 3, 3, True),
    ("R5", 4, 3, True), ("R6", 4, 4, True), ("R7", 2, 5, False), ("R8", 2, 3, False),
]


def risk_matrix():
    fig, ax = plt.subplots(figsize=(3.95, 3.85))  # square aspect -> author near column width (scale ~1.0)
    bands = figstyle.RISK_BANDS  # muted green/amber/orange/red
    # background heat by exposure = P*I
    for p in range(1, 6):
        for i in range(1, 6):
            e = p * i
            c = bands[0] if e <= 5 else bands[1] if e <= 10 else bands[2] if e <= 15 else bands[3]
            ax.add_patch(plt.Rectangle((p - 0.5, i - 0.5), 1, 1, facecolor=c,
                                       edgecolor="white", lw=1.2))
    # jitter risks that share a cell so the markers never overlap
    seen = defaultdict(int)
    for rid, p, i, realized in RISKS:
        k = (p, i); n = seen[k]; seen[k] += 1
        dx = (-0.30, 0.30)[n % 2] if sum(1 for r in RISKS if r[1] == p and r[2] == i) > 1 else 0
        ax.scatter(p + dx, i, s=120, marker="o",
                   facecolor=("#333333" if realized else "white"),
                   edgecolor="#333333", lw=1.0, zorder=3)
        ax.text(p + dx, i, rid, ha="center", va="center", zorder=4, fontsize=5,
                color=("white" if realized else "#333333"), fontweight="bold")
    ax.set_xlim(0.5, 5.5); ax.set_ylim(0.5, 5.5)
    ax.set_xticks(range(1, 6)); ax.set_yticks(range(1, 6))
    ax.set_xlabel("Probability"); ax.set_ylabel("Impact")
    ax.set_title("Risk register on a probability–impact grid")
    ax.set_aspect("equal")
    leg = [Patch(facecolor="#333333", edgecolor="#333333", label="realized"),
           Patch(facecolor="white", edgecolor="#333333", label="prevented")]
    ax.legend(handles=leg, loc="lower right", framealpha=0.95)
    fig.tight_layout(); fig.savefig(f"{FIG}/PM2_risk_matrix.pdf"); plt.close(fig)
    print("wrote", f"{FIG}/PM2_risk_matrix.pdf")


# ----------------------------------------------------------------- PM3 break-even
def disruption_by_mit(rows, app, mit):
    """mean per-attempt extra-wait, repeat-work, fail-rate for app at a given mitigation flag."""
    agg = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["valid"] != "1" or r["app"] != app or r["mitigation"] != mit:
            continue
        atk, lv = r["attack"], r["level"]
        if atk == "none":
            continue
        n = float(r.get("attack_n_tasks") or 0)
        if n <= 0:
            continue
        key = (atk, lv)
        agg[key]["ew"].append(float(r.get("attack_extra_wait_s") or 0) / n)
        agg[key]["rw"].append(float(r.get("attack_repeat_work_s") or 0) / n)
        agg[key]["fr"].append(float(r.get("attack_fail_rate") or 0))
    return {k: {m: sum(v) / len(v) for m, v in d.items()} for k, d in agg.items()}


def breakeven(app="shop", lv="L4"):
    rows = list(csv.DictReader(open(f"{ROOT}/data/processed/run_metrics.csv")))
    params = yaml.safe_load(open(f"{ROOT}/model/params.yaml"))
    d0 = disruption_by_mit(rows, app, "0")
    d1 = disruption_by_mit(rows, app, "1")
    C_mit = params["global"]["C_mitigation"]["value"]
    ARO = params["global"]["ARO"]["value"]
    atks = [a for a in ["syn", "http", "udp", "slow"] if (a, lv) in d0 and (a, lv) in d1]
    ale0 = [costmod.cost_for(app, d0[(a, lv)], params)["ale"] / 1e6 for a in atks]
    ale1 = [costmod.cost_for(app, d1[(a, lv)], params)["ale"] / 1e6 for a in atks]
    fig, ax = plt.subplots(figsize=figstyle.COL)
    x = range(len(atks)); w = 0.38
    ax.bar([i - w / 2 for i in x], ale0, w, color=figstyle.PRIMARY, label="no mitigation",
           edgecolor="white", linewidth=0.3)
    ax.bar([i + w / 2 for i in x], ale1, w, color=figstyle.SECONDARY, label="with mitigation",
           edgecolor="white", linewidth=0.3)
    # annualized mitigation cost reference line
    mit_annual = ARO * C_mit / 1e6
    ax.axhline(mit_annual, color=figstyle.GREY, ls="--", lw=0.9,
               label=f"mitigation cost (${ARO*C_mit:,.0f}/yr)")
    for i, a in enumerate(atks):
        avoided = ale0[i] - ale1[i]
        ax.annotate(f"−{avoided:.2f}M" if avoided > 0.01 else "no gain",
                    (i, max(ale0[i], ale1[i])), textcoords="offset points", xytext=(0, 2),
                    ha="center", fontsize=6, color="#333333")
    ax.set_xticks(list(x)); ax.set_xticklabels([ATK_LABEL[a] for a in atks])
    ax.set_ylabel("ALE ($M/yr)")
    ax.set_title(f"Mitigation break-even ({app}, {lv})")
    ax.set_axisbelow(True); ax.grid(axis="y")
    ax.set_ylim(0, max(ale0) * 1.32)
    ax.legend(loc="upper center", ncol=3, fontsize=5.6, handletextpad=0.4,
              columnspacing=0.9, borderpad=0.3)
    fig.tight_layout(); fig.savefig(f"{FIG}/PM3_breakeven.pdf"); plt.close(fig)
    print("wrote", f"{FIG}/PM3_breakeven.pdf")


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    risk_matrix()
    breakeven()
