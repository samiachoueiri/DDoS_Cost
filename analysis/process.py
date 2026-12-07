#!/usr/bin/env python3
"""Turn raw run logs into per-run, per-phase task metrics -> data/processed/run_metrics.csv.

For each run we split task attempts into warm-up / attack / cool-down by the attack window in
run.json, and compute the primary task-level metrics (PROJECT_BRIEF Sec. 6):
  completion time p50/p95/p99, task failure rate, mean retries, extra waiting time, repeat-work
  time, task-disruption rate. Baseline (warm-up of the same run) gives the reference time, so
  extra-wait is measured within-run. Also records recovery time (cool-down -> back to baseline)
  and the peak bottleneck resource during the attack from monitor.csv.
Invalid runs (generator saturated) are kept but flagged; summarise.py drops them.
"""
import csv
import glob
import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pct(xs, p):
    if not xs:
        return ""
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, int(round(p / 100 * len(xs) + 0.5)) - 1))
    return xs[k]


def phase_of(t, t0, win):
    rel = t - t0
    if win[0] is None:
        return "attack" if 60 <= rel < 180 else ("warmup" if rel < 60 else "cooldown")
    return "warmup" if rel < win[0] else ("attack" if rel < win[1] else "cooldown")


def load_run(rd):
    run = json.load(open(f"{rd}/run.json"))
    t0 = run["t_wall_start"]
    win = run.get("attack_window", [60, 180])
    tasks = list(csv.DictReader(open(f"{rd}/legit/tasks.csv")))
    attempts = list(csv.DictReader(open(f"{rd}/legit/attempts.csv")))
    by_phase = {"warmup": [], "attack": [], "cooldown": []}
    for r in tasks:
        by_phase[phase_of(float(r["t_arrival"]), t0, win)].append(r)
    retries = {}
    for r in attempts:
        retries.setdefault(r["task_id"], 0)
        retries[r["task_id"]] = max(retries[r["task_id"]], int(r["attempt"]))
    return run, by_phase, retries


def phase_metrics(rows, retries, base_p50=None):
    n = len(rows)
    ok = [r for r in rows if r["ok"] == "1"]
    comp = [float(r["total_time"]) for r in ok]
    waste = [float(r["wasted_time"]) for r in rows]
    nret = [retries.get(r["task_id"], 1) - 1 for r in rows]
    m = {
        "n_tasks": n, "n_ok": len(ok), "fail_rate": (n - len(ok)) / n if n else "",
        "p50": pct(comp, 50), "p95": pct(comp, 95), "p99": pct(comp, 99),
        "mean_retries": st.mean(nret) if nret else "",
        "repeat_work_s": sum(waste),
    }
    if base_p50 not in (None, "") and comp:
        m["extra_wait_s"] = sum(max(0.0, c - base_p50) for c in comp)
        thr = 2 * base_p50  # "disrupted" = >2x baseline median or failed (threshold, Mirkovic-style)
        disr = sum(1 for c in comp if c > thr) + (n - len(ok))
        m["disruption_rate"] = disr / n if n else ""
    return m


def peak_bottleneck(rd, run):
    t0, win = run["t_wall_start"], run.get("attack_window", [60, 180])
    a0, a1 = (win[0] or 60) + t0, (win[1] or 180) + t0
    try:
        mon = list(csv.DictReader(open(f"{rd}/monitor.csv")))
    except FileNotFoundError:
        return {}
    atk = [r for r in mon if a0 <= float(r["t"]) <= a1]
    app = [float(r["cpu_pct"]) for r in atk if r["series"].endswith("-app-1") and r["cpu_pct"]]
    db = [float(r["cpu_pct"]) for r in atk if r["series"].endswith("-db-1") and r["cpu_pct"]]
    net = [r for r in atk if r["series"] == "app_net"]
    def mx(rows, key):
        v = [int(r[key]) for r in rows if r.get(key) not in ("", None)]
        return max(v) if v else ""
    return {
        "app_cpu_peak": max(app) if app else "", "db_cpu_peak": max(db) if db else "",
        "tcp_synrecv_peak": mx(net, "tcp_synrecv"), "tcp_estab_peak": mx(net, "tcp_estab"),
        "listen_drops_delta": (mx(net, "listen_drops") or 0) - (int(net[0]["listen_drops"]) if net and net[0]["listen_drops"] else 0),
        "procs_peak": max((int(r["procs"]) for r in atk if r["series"].endswith("-app-1") and r["procs"]), default=""),
        "db_threads_peak": mx(net, "threads_connected") if any(r.get("threads_connected") for r in net) else mx(atk, "threads_connected"),
        "qdisc_drops_delta": (mx(net, "qdisc_drops") or 0),
    }


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/data/raw/full"
    out = sys.argv[2] if len(sys.argv) > 2 else f"{ROOT}/data/processed/run_metrics.csv"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rows = []
    for rd in sorted(glob.glob(f"{base}/runs/*") if os.path.isdir(f"{base}/runs") else glob.glob(f"{base}/*")):
        if not os.path.exists(f"{rd}/run.json"):
            continue
        run, by_phase, retries = load_run(rd)
        base_p50 = phase_metrics(by_phase["warmup"], retries).get("p50")
        rec = {"run_id": os.path.basename(rd), "app": run["app"], "attack": run["attack"],
               "level": run["level"], "mitigation": int(run.get("mitigation", False)),
               "rep": run["rep"], "valid": int(run.get("valid", True)),
               "baseline_p50": base_p50}
        for ph in ("warmup", "attack", "cooldown"):
            bp = base_p50 if ph != "warmup" else None
            for k, v in phase_metrics(by_phase[ph], retries, bp).items():
                rec[f"{ph}_{k}"] = v
        rec.update(peak_bottleneck(rd, run))
        rows.append(rec)
    if not rows:
        sys.exit(f"no runs found under {base}")
    keys = list({k for r in rows for k in r})
    head = ["run_id", "app", "attack", "level", "mitigation", "rep", "valid", "baseline_p50"]
    head += [k for k in keys if k not in head]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=head)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} runs -> {out}")


if __name__ == "__main__":
    main()
