#!/usr/bin/env python3
"""Produce the paper's figures and tables from data/processed/run_metrics.csv.

Figures (vector PDF, figures/):
  F1 task completion time (p50/p95) vs intensity, per attack  (one panel per app)
  F2 task failure rate vs intensity, per attack
  F3 time series of one run (warm-up/attack/cool-down) with the saturating resource + recovery
  F4 bottleneck attribution: which resource peaks for each attack (normalised)
  F5 user-minutes lost per 1000 attempts, by attack and intensity
  F6 organizational cost breakdown (permanent loss vs extra expense), separate from F5
  F7 mitigation comparison (with vs without), p95 and failure
  F8 tornado: sensitivity of OrgCost to each assumed parameter
Figures F5-F8 are produced by model/*.py (cost model); this file does F1-F4 and the time series.
Everything uses means over valid reps with 95% CIs. Colours are colour-blind safe.
"""
import csv
import glob
import json
import math
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figstyle  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = f"{ROOT}/figures"
LEVELS = ["L0", "L1", "L2", "L3", "L4"]
ATKS = ["syn", "udp", "http", "slow"]
ATK_LABEL = figstyle.ATK_LABEL
COL = figstyle.ATK  # tab10 muted palette (matches template)
figstyle.apply()
plt.rcParams.update({"axes.grid": True})


def load(metrics_csv):
    return list(csv.DictReader(open(metrics_csv)))


def mean_ci(xs):
    xs = [x for x in xs if x not in ("", None)]
    xs = [float(x) for x in xs]
    if not xs:
        return math.nan, 0
    m = sum(xs) / len(xs)
    if len(xs) < 2:
        return m, 0
    sd = (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5
    return m, 1.96 * sd / len(xs) ** 0.5


def agg(rows, app, attack, field):
    """mean,ci of `field` per level for one app+attack, including L0 baseline (attack=none)."""
    out = {}
    for lv in LEVELS:
        if lv == "L0":
            sel = [r for r in rows if r["app"] == app and r["attack"] == "none" and r["valid"] == "1"]
        else:
            sel = [r for r in rows if r["app"] == app and r["attack"] == attack
                   and r["level"] == lv and r["mitigation"] == "0" and r["valid"] == "1"]
        if sel:
            out[lv] = mean_ci([r.get(field, "") for r in sel])
    return out


APP_NAME = {"shop": "Online store", "lms": "LMS", "book": "Booking"}
MARK = {"syn": "o", "udp": "s", "http": "^", "slow": "D"}


def _panel_legend(fig, axes):
    """One shared legend above the panels (template style)."""
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=4, frameon=False,
               bbox_to_anchor=(0.5, 1.06), handletextpad=0.4, columnspacing=1.2)


def fig_overview(rows, apps):
    """Combined F1+F2: top row = task-time p95, bottom row = failure rate; one column per workload."""
    n = len(apps)
    fig, axes = plt.subplots(2, n, figsize=(7.1, 2.95), sharex=True)
    for j, app in enumerate(apps):
        top, bot = axes[0][j], axes[1][j]
        for atk in ATKS:
            d = agg(rows, app, atk, "attack_p95")
            xs = [i for i, lv in enumerate(LEVELS) if lv in d]
            if xs:
                top.errorbar(xs, [d[LEVELS[i]][0] for i in xs], yerr=[d[LEVELS[i]][1] for i in xs],
                             marker=MARK[atk], ms=3, capsize=1.8, lw=1.0, color=COL[atk], label=ATK_LABEL[atk])
            df = agg(rows, app, atk, "attack_fail_rate")
            xf = [i for i, lv in enumerate(LEVELS) if lv in df]
            if xf:
                bot.plot(xf, [100 * df[LEVELS[i]][0] for i in xf], marker=MARK[atk], ms=3, lw=1.0, color=COL[atk])
        top.set_title(APP_NAME.get(app, app)); top.margins(x=0.04)
        bot.set_xticks(range(5)); bot.set_xticklabels(LEVELS); bot.set_xlabel("attack intensity")
    axes[0][0].set_ylabel("task time p95 (s)")
    axes[1][0].set_ylabel("failure rate (%)")
    _panel_legend(fig, [axes[0][0]])
    fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(f"{FIG}/F1_overview.pdf"); plt.close(fig)


def fig_completion(rows, apps):
    fig, axes = plt.subplots(1, len(apps), figsize=figstyle.WIDE, sharey=False)
    if len(apps) == 1:
        axes = [axes]
    for ax, app in zip(axes, apps):
        for atk in ATKS:
            d = agg(rows, app, atk, "attack_p95")
            xs = [i for i, lv in enumerate(LEVELS) if lv in d]
            ys = [d[LEVELS[i]][0] for i in xs]
            es = [d[LEVELS[i]][1] for i in xs]
            if xs:
                ax.errorbar(xs, ys, yerr=es, marker=MARK[atk], ms=3.5, capsize=2, lw=1.1,
                            color=COL[atk], label=ATK_LABEL[atk])
        ax.set_title(APP_NAME.get(app, app)); ax.set_xticks(range(5)); ax.set_xticklabels(LEVELS)
        ax.set_xlabel("attack intensity"); ax.margins(x=0.04)
    axes[0].set_ylabel("task time p95 (s)")
    _panel_legend(fig, axes)
    fig.tight_layout(); fig.savefig(f"{FIG}/F1_completion_time.pdf"); plt.close(fig)


def fig_failrate(rows, apps):
    fig, axes = plt.subplots(1, len(apps), figsize=figstyle.WIDE, sharey=True)
    if len(apps) == 1:
        axes = [axes]
    for ax, app in zip(axes, apps):
        for atk in ATKS:
            d = agg(rows, app, atk, "attack_fail_rate")
            xs = [i for i, lv in enumerate(LEVELS) if lv in d]
            ys = [100 * d[LEVELS[i]][0] for i in xs]
            if xs:
                ax.plot(xs, ys, marker=MARK[atk], ms=3.5, lw=1.1, color=COL[atk], label=ATK_LABEL[atk])
        ax.set_title(APP_NAME.get(app, app)); ax.set_xticks(range(5)); ax.set_xticklabels(LEVELS)
        ax.set_xlabel("attack intensity"); ax.margins(x=0.04)
    axes[0].set_ylabel("task failure rate (%)")
    _panel_legend(fig, axes)
    fig.tight_layout(); fig.savefig(f"{FIG}/F2_failure_rate.pdf"); plt.close(fig)


def fig_timeseries(run_dir):
    """F3: one run's task times over time with the saturating resource and recovery marked."""
    run = json.load(open(f"{run_dir}/run.json"))
    t0, win = run["t_wall_start"], run["attack_window"]
    tasks = list(csv.DictReader(open(f"{run_dir}/legit/tasks.csv")))
    mon = list(csv.DictReader(open(f"{run_dir}/monitor.csv")))
    fig, ax1 = plt.subplots(figsize=figstyle.COL)
    tx = [float(r["t_arrival"]) - t0 for r in tasks]
    ty = [float(r["total_time"]) for r in tasks]
    good = [(x, y) for x, y, r in zip(tx, ty, tasks) if r["ok"] == "1"]
    bad = [(x, y) for x, y, r in zip(tx, ty, tasks) if r["ok"] == "0"]
    ax1.scatter([x for x, _ in good], [y for _, y in good], s=6, color=figstyle.PRIMARY,
                label="task time", zorder=3)
    if bad:
        ax1.scatter([x for x, _ in bad], [y for _, y in bad], s=9, color=figstyle.ACCENT,
                    marker="x", lw=0.7, label="failed", zorder=3)
    # phase shading (house style: shaded attack window and recovery)
    xmax = max(tx) if tx else win[1]
    ax1.axvspan(win[0], win[1], color=figstyle.ATTACK_FILL, alpha=0.55, lw=0, zorder=0)
    ax1.axvspan(win[1], xmax, color=figstyle.RECOVERY_FILL, alpha=0.55, lw=0, zorder=0)
    ax1.text((win[0] + win[1]) / 2, ax1.get_ylim()[1] * 0.97, "attack", ha="center", va="top",
             fontsize=6.5, color="#9c3131")
    ax1.text((win[1] + xmax) / 2, ax1.get_ylim()[1] * 0.97, "recovery", ha="center", va="top",
             fontsize=6.5, color="#3a6b3a")
    ax1.set_xlabel("time since run start (s)"); ax1.set_ylabel("task completion time (s)")
    app = run["app"]
    cpu = [(float(r["t"]) - t0, float(r["cpu_pct"])) for r in mon
           if r["series"] == f"tb-{app}-app-1" and r["cpu_pct"]]
    ax2 = ax1.twinx()
    ax2.plot([x for x, _ in cpu], [y for _, y in cpu], color=figstyle.GREY, lw=0.9, alpha=0.9)
    ax2.set_ylabel("app CPU (%)", color=figstyle.GREY); ax2.grid(False)
    ax2.tick_params(colors=figstyle.GREY)
    ax1.legend(loc="upper left")
    ax1.set_title(f"{APP_NAME.get(app, app)} under {ATK_LABEL.get(run['attack'], run['attack'])} {run['level']}")
    fig.tight_layout(); fig.savefig(f"{FIG}/F3_timeseries.pdf"); plt.close(fig)


def fig_bottleneck(rows, apps):
    """F4: peak of each resource during attack, per attack type, normalised to its max across attacks."""
    resources = [("app_cpu_peak", "app CPU"), ("tcp_synrecv_peak", "SYN backlog"),
                 ("procs_peak", "worker procs"), ("db_threads_peak", "DB conns"),
                 ("qdisc_drops_delta", "link drops")]
    app = "shop" if "shop" in apps else apps[0]
    data = {}
    for atk in ATKS:
        sel = [r for r in rows if r["app"] == app and r["attack"] == atk and r["level"] == "L4"
               and r["mitigation"] == "0" and r["valid"] == "1"]
        data[atk] = {k: mean_ci([r.get(k, "") for r in sel])[0] for k, _ in resources}
    maxv = {k: max([data[a][k] for a in ATKS if not math.isnan(data[a][k])] + [1]) for k, _ in resources}
    fig, ax = plt.subplots(figsize=figstyle.COL)
    x = range(len(resources)); w = 0.2
    for i, atk in enumerate(ATKS):
        vals = [(data[atk][k] / maxv[k] if not math.isnan(data[atk][k]) else 0) for k, _ in resources]
        ax.bar([xi + i * w for xi in x], vals, w, color=COL[atk], label=ATK_LABEL[atk],
               edgecolor="white", linewidth=0.3)
    ax.set_xticks([xi + 1.5 * w for xi in x]); ax.set_xticklabels([lbl for _, lbl in resources])
    ax.set_ylabel("peak (normalised)"); ax.set_title(f"{APP_NAME.get(app, app)}: resource saturation at L4")
    ax.set_axisbelow(True); ax.grid(axis="y")
    ax.legend(ncol=2)
    fig.tight_layout(); fig.savefig(f"{FIG}/F4_bottleneck.pdf"); plt.close(fig)


def main():
    metrics = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/data/processed/run_metrics.csv"
    os.makedirs(FIG, exist_ok=True)
    rows = load(metrics)
    present = {r["app"] for r in rows}
    apps = [a for a in ["shop", "lms", "book"] if a in present] or sorted(present)
    fig_overview(rows, apps)
    fig_completion(rows, apps)
    fig_failrate(rows, apps)
    fig_bottleneck(rows, apps)
    # F3: pick the shop HTTP L4 run if present
    cands = glob.glob(f"{ROOT}/data/raw/*/runs/shop_http_L4_*") + glob.glob(f"{ROOT}/data/raw/*/runs/shop_http_L3_*")
    if cands:
        fig_timeseries(sorted(cands)[0])
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
