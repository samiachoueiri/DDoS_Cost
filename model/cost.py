#!/usr/bin/env python3
"""Cost model: turn MEASURED task disruption into separated, non-overlapping cost categories,
plus ALE and one-at-a-time sensitivity (tornado) and a Monte-Carlo band.

Inputs:  data/processed/run_metrics.csv (measured), model/params.yaml (economic parameters)
Outputs: data/processed/cost_by_condition.csv, data/processed/sensitivity.csv,
         figures/F5_usertime.pdf, F6_orgcost.pdf, F8_tornado.pdf

Reported quantities per (app, attack, level), averaged over valid reps:
  user_minutes_per_1000  : user-minutes lost per 1000 task attempts            (MEASURED)
  org_cost_per_event     : PermLoss + ExtraExp for one attack event ($)        (scenario)
  perm_loss / extra_exp  : the two OrgCost components, kept separate
  ale                    : ARO * org_cost_per_event ($/year)                   (scenario)
UserTime (minutes/$) and OrgCost ($) are always reported separately.
"""
import csv
import math
import os
import random
import sys
from collections import defaultdict

import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/analysis")
import figstyle  # noqa: E402
FIG = f"{ROOT}/figures"
LEVELS = ["L0", "L1", "L2", "L3", "L4"]
ATKS = ["syn", "udp", "http", "slow"]
ATK_LABEL = {"syn": "SYN", "udp": "UDP", "http": "HTTP", "slow": "Slow"}
COL = figstyle.ATK  # tab10 muted palette (matches template)
figstyle.apply()


def P(node):
    return node["value"]


def measured_disruption(rows):
    """Per (app, attack, level): mean per-attempt extra-wait (s), repeat-work (s), fail rate.
    These are MEASURED and rate-independent (per task attempt during the attack phase)."""
    agg = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["valid"] != "1" or r["mitigation"] != "0":
            continue
        app, atk, lv = r["app"], r["attack"], r["level"]
        if atk == "none":
            atk, lv = "baseline", "L0"
        n = float(r.get("attack_n_tasks") or 0)
        if n <= 0:
            continue
        ew = float(r.get("attack_extra_wait_s") or 0) / n      # extra wait per attempt (s)
        rw = float(r.get("attack_repeat_work_s") or 0) / n     # repeat work per attempt (s)
        fr = float(r.get("attack_fail_rate") or 0)
        key = (app, atk, lv)
        agg[key]["ew"].append(ew); agg[key]["rw"].append(rw); agg[key]["fr"].append(fr)
    out = {}
    for key, d in agg.items():
        out[key] = {k: sum(v) / len(v) for k, v in d.items()}
    return out


def cost_for(app, disrupt, params, overrides=None):
    g = {k: P(v) for k, v in params["global"].items()}
    w = {k: P(v) for k, v in params["workloads"][app].items()}
    if overrides:
        g.update({k: v for k, v in overrides.items() if k in g})
        w.update({k: v for k, v in overrides.items() if k in w})
    T = g["attack_minutes"]
    lam = w["arrival_rate"]                       # tasks/min
    n_attempts = lam * T
    # UserTime (user-minutes): measured per-attempt (extra wait + repeat work), scaled
    user_minutes = n_attempts * (disrupt["ew"] + disrupt["rw"]) / 60.0
    user_minutes_per_1000 = (disrupt["ew"] + disrupt["rw"]) / 60.0 * 1000.0
    # PermLoss ($): failed and not recovered
    perm_loss = n_attempts * disrupt["fr"] * (1 - w["recovery_rate"]) * w["value_per_task"]
    # ExtraExp ($): staff + mitigation (does not depend on task counts)
    extra_exp = g["h_resp"] * g["c_staff"] + g["C_mitigation"]
    org_cost = perm_loss + extra_exp
    return {"user_minutes": user_minutes, "user_minutes_per_1000": user_minutes_per_1000,
            "perm_loss": perm_loss, "extra_exp": extra_exp, "org_cost": org_cost,
            "ale": g["ARO"] * org_cost, "user_dollars_scenario": user_minutes / 60.0 * w["vot_per_hour"]}


def write_table(disrupt, params):
    out = f"{ROOT}/data/processed/cost_by_condition.csv"
    rows = []
    for (app, atk, lv), d in sorted(disrupt.items()):
        if atk == "baseline":
            continue
        c = cost_for(app, d, params)
        rows.append({"app": app, "attack": atk, "level": lv,
                     "extra_wait_s_per_attempt": round(d["ew"], 3),
                     "repeat_work_s_per_attempt": round(d["rw"], 3),
                     "fail_rate": round(d["fr"], 4),
                     "user_minutes_per_1000": round(c["user_minutes_per_1000"], 1),
                     "perm_loss_usd": round(c["perm_loss"], 2),
                     "extra_exp_usd": round(c["extra_exp"], 2),
                     "org_cost_usd": round(c["org_cost"], 2),
                     "ale_usd_per_year": round(c["ale"], 2),
                     "user_dollars_scenario": round(c["user_dollars_scenario"], 2)})
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("wrote", out, len(rows), "rows")
    return rows


def fig_usertime(rows, apps):
    fig, ax = plt.subplots(figsize=figstyle.COL)
    x = range(1, 5); w = 0.2
    app = "shop" if "shop" in apps else apps[0]
    for i, atk in enumerate(ATKS):
        ys = [next((r["user_minutes_per_1000"] for r in rows if r["app"] == app and r["attack"] == atk
                    and r["level"] == f"L{k}"), 0) for k in range(1, 5)]
        ax.bar([xi + i * w for xi in x], ys, w, color=COL[atk], label=ATK_LABEL[atk])
    ax.set_xticks([xi + 1.5 * w for xi in x]); ax.set_xticklabels([f"L{k}" for k in range(1, 5)])
    ax.set_xlabel("attack intensity"); ax.set_ylabel("user-minutes lost / 1000 attempts")
    ax.set_title(f"{app}: user time lost (measured)"); ax.legend(); ax.set_axisbelow(True); ax.grid(axis="y")
    fig.tight_layout(); fig.savefig(f"{FIG}/F5_usertime.pdf"); plt.close(fig)


def fig_orgcost(rows, apps):
    app = "shop" if "shop" in apps else apps[0]
    fig, ax = plt.subplots(figsize=figstyle.COL)
    x = range(1, 5); w = 0.2
    for i, atk in enumerate(ATKS):
        pl = [next((r["perm_loss_usd"] for r in rows if r["app"] == app and r["attack"] == atk
                    and r["level"] == f"L{k}"), 0) for k in range(1, 5)]
        ee = [next((r["extra_exp_usd"] for r in rows if r["app"] == app and r["attack"] == atk
                    and r["level"] == f"L{k}"), 0) for k in range(1, 5)]
        ax.bar([xi + i * w for xi in x], pl, w, color=COL[atk], label=f"{ATK_LABEL[atk]} perm-loss")
        ax.bar([xi + i * w for xi in x], ee, w, bottom=pl, color=COL[atk], alpha=0.4)
    ax.set_xticks([xi + 1.5 * w for xi in x]); ax.set_xticklabels([f"L{k}" for k in range(1, 5)])
    ax.set_xlabel("attack intensity"); ax.set_ylabel("organizational cost / event ($)")
    ax.set_title(f"{app}: org cost (solid=perm-loss, faded=extra-expense)"); ax.legend(ncol=2)
    fig.tight_layout(); fig.savefig(f"{FIG}/F6_orgcost.pdf"); plt.close(fig)


def sensitivity(disrupt, params, app="shop", atk="http", lv="L4"):
    """One-at-a-time tornado on OrgCost: each parameter to its range ends, others at base."""
    key = (app, atk, lv)
    if key not in disrupt:
        return
    d = disrupt[key]
    base = cost_for(app, d, params)["org_cost"]
    bars = []
    for scope, name, node in ([("global", k, v) for k, v in params["global"].items()] +
                              [("workloads", k, v) for k, v in params["workloads"][app].items()]):
        if "range" not in node:
            continue
        lo, hi = node["range"]
        clo = cost_for(app, d, params, {name: lo})["org_cost"]
        chi = cost_for(app, d, params, {name: hi})["org_cost"]
        bars.append((name, clo, chi, node.get("assumed", True)))
    bars.sort(key=lambda b: abs(b[2] - b[1]))
    with open(f"{ROOT}/data/processed/sensitivity.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["param", "low_cost", "high_cost", "base", "assumed"])
        for n, lo, hi, asm in bars:
            w.writerow([n, round(lo, 2), round(hi, 2), round(base, 2), int(asm)])
    # keep only parameters that actually move OrgCost (drop zero-width bars for a clean tornado)
    bars = [b for b in bars if abs(b[2] - b[1]) > 0.005 * base]
    sc = 1e6  # display in $M
    fig, ax = plt.subplots(figsize=figstyle.COL_TALL)
    from matplotlib.patches import Patch
    for i, (n, lo, hi, asm) in enumerate(bars):
        ax.barh(i, (hi - lo) / sc, left=min(lo, hi) / sc,
                color=figstyle.ASSUMED if asm else figstyle.SOURCED,
                edgecolor="white", lw=0.5, zorder=3)
    ax.axvline(base / sc, color=figstyle.GREY, ls="--", lw=0.9, zorder=2, label="base case")
    ax.set_yticks(range(len(bars))); ax.set_yticklabels([b[0] for b in bars])
    ax.set_xlabel("organizational cost / event ($M)")
    ax.set_axisbelow(True); ax.grid(axis="x")
    ax.set_title(f"OrgCost sensitivity ({app}, {ATK_LABEL[atk]}, {lv})")
    leg = [Patch(facecolor=figstyle.ASSUMED, label="assumed input"),
           Patch(facecolor=figstyle.SOURCED, label="sourced input")]
    ax.legend(handles=leg, loc="lower right", fontsize=6.5, framealpha=0.95)
    fig.tight_layout(); fig.savefig(f"{FIG}/F8_tornado.pdf"); plt.close(fig)
    print("sensitivity: base OrgCost ${:.0f}; most influential = {}".format(base, bars[-1][0]))


def main():
    metrics = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/data/processed/run_metrics.csv"
    params = yaml.safe_load(open(f"{ROOT}/model/params.yaml"))
    rows = list(csv.DictReader(open(metrics)))
    os.makedirs(FIG, exist_ok=True)
    disrupt = measured_disruption(rows)
    table = write_table(disrupt, params)
    present = {r["app"] for r in table}
    apps = [a for a in ["shop", "lms", "book"] if a in present] or sorted(present)
    fig_usertime(table, apps); fig_orgcost(table, apps)
    sensitivity(disrupt, params, app=apps[0], atk="http", lv="L4")


if __name__ == "__main__":
    main()
