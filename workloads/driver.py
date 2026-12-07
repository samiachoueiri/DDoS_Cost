#!/usr/bin/env python3
"""Open-loop legitimate-user generator.

Tasks arrive as a Poisson process with rate --rate (tasks/s) for --duration seconds, so arrivals
do not slow down when the server does (an open system; a closed-loop generator would understate
delay under attack). Each task runs in its own thread.

Retry policy (a scripted ASSUMPTION, not observed human behaviour): if an attempt fails, wait
2 s, retry the whole task from the start; if it fails again wait 4 s and retry once more. After
3 failed attempts the task counts as failed.

Outputs (in --out directory):
  attempts.csv  one row per attempt: task_id, attempt, t_start, t_end, ok, failed_step, error_kind, n_req
  tasks.csv     one row per task:    task_id, t_arrival, t_done, ok, attempts, total_time, wasted_time
  gen.csv       1 Hz generator health: time, cpu%, threads in flight, intended vs. achieved arrivals
  meta.json     parameters and summary; 'generator_saturated' is True if a task could not be started
"""
import argparse
import csv
import json
import os
import random
import sys
import threading
import time

import psutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tasks import TASKS, StepError  # noqa: E402

BACKOFF = [2.0, 4.0]
MAX_INFLIGHT = 400


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, choices=TASKS)
    ap.add_argument("--rate", type=float, required=True, help="task arrivals per second")
    ap.add_argument("--duration", type=float, required=True, help="seconds of arrivals")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--drain", type=float, default=60.0, help="max seconds to wait for in-flight tasks")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    task_fn = TASKS[a.app]
    arr_rng = random.Random(a.seed)
    lock = threading.Lock()
    att_f = open(os.path.join(a.out, "attempts.csv"), "w", newline="")
    task_f = open(os.path.join(a.out, "tasks.csv"), "w", newline="")
    att_w, task_w = csv.writer(att_f), csv.writer(task_f)
    att_w.writerow(["task_id", "attempt", "t_start", "t_end", "ok", "failed_step", "error_kind", "n_req"])
    task_w.writerow(["task_id", "t_arrival", "t_done", "ok", "attempts", "total_time", "wasted_time"])
    state = {"inflight": 0, "started": 0, "skipped": 0}
    pending = {}

    def run_task(tid, t_arr, seed):
        rng = random.Random(seed)
        wasted = 0.0
        ok = False
        n_att = 0
        for attempt in range(1 + len(BACKOFF)):
            n_att = attempt + 1
            t0 = time.time()
            step, kind, nreq = "", "", 0
            try:
                nreq = task_fn(rng)
                ok = True
            except StepError as e:
                step, kind = e.step, e.kind
            except Exception as e:  # parsing error on a degraded page counts as a content failure
                step, kind = "unexpected", type(e).__name__
            t1 = time.time()
            with lock:
                att_w.writerow([tid, n_att, f"{t0:.4f}", f"{t1:.4f}", int(ok), step, kind, nreq])
            if ok:
                break
            wasted += t1 - t0
            if attempt < len(BACKOFF):
                time.sleep(BACKOFF[attempt])
                wasted += BACKOFF[attempt]
        t_done = time.time()
        with lock:
            task_w.writerow([tid, f"{t_arr:.4f}", f"{t_done:.4f}", int(ok), n_att,
                             f"{t_done - t_arr:.4f}", f"{wasted:.4f}"])
            state["inflight"] -= 1
            pending.pop(tid, None)

    # generator self-monitoring (PROJECT_BRIEF 5.4: monitor the traffic generators too)
    stop = threading.Event()
    proc = psutil.Process()
    t_start = time.time()

    def monitor():
        with open(os.path.join(a.out, "gen.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t", "cpu_pct", "inflight", "threads", "intended_arrivals", "started", "skipped"])
            proc.cpu_percent(None)
            while not stop.wait(1.0):
                with lock:
                    w.writerow([f"{time.time():.3f}", proc.cpu_percent(None), state["inflight"],
                                threading.active_count(), round(a.rate * (time.time() - t_start), 1),
                                state["started"], state["skipped"]])
                f.flush()

    mon = threading.Thread(target=monitor, daemon=True)
    mon.start()

    tid = 0
    t_next = t_start
    t_end = t_start + a.duration
    while True:
        t_next += arr_rng.expovariate(a.rate)
        if t_next >= t_end:
            break
        delay = t_next - time.time()
        if delay > 0:
            time.sleep(delay)
        tid += 1
        with lock:
            if state["inflight"] >= MAX_INFLIGHT:
                state["skipped"] += 1  # generator limit reached -> run will be flagged invalid
                continue
            state["inflight"] += 1
            state["started"] += 1
            pending[tid] = t_next
        threading.Thread(target=run_task, args=(tid, t_next, arr_rng.getrandbits(64)), daemon=True).start()

    deadline = time.time() + a.drain
    while time.time() < deadline:
        with lock:
            if state["inflight"] == 0:
                break
        time.sleep(0.2)
    stop.set()
    mon.join(timeout=2)
    with lock:
        unfinished = state["inflight"]
        # tasks still in flight at drain end never completed within the scripted patience: record
        # them as failures (dropping them would hide the worst, most-degraded tasks).
        t_cut = time.time()
        for utid, uarr in list(pending.items()):
            task_w.writerow([utid, f"{uarr:.4f}", f"{t_cut:.4f}", 0, 1 + len(BACKOFF),
                             f"{t_cut - uarr:.4f}", f"{t_cut - uarr:.4f}"])
            att_w.writerow([utid, 1 + len(BACKOFF), f"{uarr:.4f}", f"{t_cut:.4f}", 0, "drain", "unfinished", 0])
        att_f.flush(); task_f.flush()
    meta = {"app": a.app, "rate": a.rate, "duration": a.duration, "seed": a.seed, "t_start": t_start,
            "arrivals": tid, "started": state["started"], "skipped": state["skipped"],
            "unfinished_at_exit": unfinished, "max_inflight": MAX_INFLIGHT, "backoff": BACKOFF,
            "generator_saturated": state["skipped"] > 0}
    with open(os.path.join(a.out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
