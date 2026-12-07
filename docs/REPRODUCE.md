# Reproducing the testbed, experiments, and results

This is the complete, step-by-step guide to rebuild everything from a bare Ubuntu host: set up the
environment, deploy the apps, run the experiments, and regenerate every figure and table in the
paper. Every command is meant to be run from the repository root unless stated otherwise.

> **Safety first.** All attack traffic must stay inside the isolated testbed. Never point a
> generator at any address outside `172.30.0.0/24`. `experiments/attacks.py` refuses other targets,
> and the batch runner re-checks isolation before every batch. Read [SAFETY](#7-safety-and-ethics).

---

## 0. What you need

- A Linux host (tested: Ubuntu 22.04, kernel 5.15, 16 cores, 31 GB RAM, ~60 GB free disk).
- `sudo` (root) access. The host is assumed **dedicated** to the testbed while running (the floods
  load it for ~1 day).
- Internet access for the host **only during setup** (to install packages and pull images). The
  experiment network itself has no route out.

The whole run takes about: setup ~30 min, app build ~15 min, calibration ~15 min, full matrix
~16–20 h unattended, analysis ~2 min.

---

## 1. Install prerequisites

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 hping3 slowhttptest iperf3 jq rsync \
     texlive-latex-recommended texlive-latex-extra texlive-science texlive-fonts-recommended \
     texlive-pictures latexmk
sudo usermod -aG docker "$USER"   # log out/in, or use sudo for docker
sudo systemctl enable --now docker
pip3 install pyyaml psutil requests beautifulsoup4
```

Build the two helper images (one for legitimate users, one for attacks):

```bash
sudo docker build --network host -t tb-loadgen:1 workloads/image/
sudo docker build --network host -t tb-attack:1  experiments/image/
```

> **GPU note (this host only).** Kernel `5.15.0-204` shipped without a matching NVIDIA DKMS module,
> so the host is pinned to boot `5.15.0-185` via `/etc/default/grub.d/99-pin-kernel-185.cfg`.
> Remove that file and run `sudo update-grub` to undo. Not needed on hosts without this issue.

---

## 2. Create the isolated network and check isolation

```bash
sudo bash testbed/create_networks.sh      # 4 internal bridges: tb_edge, tb_shop, tb_lms, tb_book
sudo bash testbed/check_isolation.sh | tee testbed/isolation_check_output.txt
```

The check must print `blocked` for every probe on every `tb_*` network, and `REACHABLE` only in the
positive-control block. See [testbed/isolation_check.md](../testbed/isolation_check.md) for how to
read it. **If any `tb_*` probe is REACHABLE, stop — the testbed is not isolated.**

---

## 3. Deploy and seed the three apps

```bash
sudo bash apps/setup_all.sh                # builds, seeds, and snapshots shop, lms, book
```

This brings up each stack (`apps/<app>/docker-compose.yml`), waits for it, seeds it, and saves a
clean snapshot under `/var/lib/tb_snapshots`. What each app is and how it is seeded:

| App | Image | Front-end | Seed |
|---|---|---|---|
| shop | `prestashop/prestashop:8.1-apache` + MariaDB | 172.30.0.10 | 19 demo products; search index built (`apps/shop/seed.sh`); English pack served locally from `apps/shop/langpack/` (no internet) |
| lms | `bitnamilegacy/moodle:4.5` + MariaDB | 172.30.0.20 | course TB101, 200 students, file-upload assignment, 5-question quiz (`apps/lms/seed.php`, `seed_quiz.php`) |
| book | `alextselegidis/easyappointments:1.5.1` + MySQL | 172.30.0.30 | installed via `apps/book/install.py`; **24 providers** seeded (`seed_providers.sql`, ≈44k slots) so the booking workload never exhausts the calendar; 30-min service; e-mail + built-in rate limiter disabled |

Each app is pinned to its own CPU cores (app 2–5, DB 6–7) and memory limits; generators use 8–15.
Restore any app to its clean state with `sudo bash apps/snapshot.sh restore <app>`.

---

## 4. (Optional) Re-run calibration

The intensity levels L1–L4 in `experiments/intensity.yaml` were set from a calibration sweep and
confirmed to be graded. See [analysis/calibration.md](../analysis/calibration.md) for the method and
the evidence. To re-check, run short runs with `experiments/run_one.py` at different knob values and
compare the attack-phase p95 (see the commands in `analysis/calibration.md`).

---

## 5. Run the experiment matrix

```bash
# plan the randomized schedule (full matrix: 3 apps x 4 attacks x 4 levels x 5 reps + baselines + mitigation subset)
python3 experiments/schedule.py plan --out data/raw/full --reps 5

# execute (resumable: re-run the same command after any interruption; it skips completed valid runs)
python3 experiments/schedule.py run --out data/raw/full
```

What one run does (`experiments/run_one.py`): restore the app snapshot (cold cache) → prepare the
target (no-mitigation: `tcp_syncookies=0`; mitigation: cookies on + per-source rate limit) → apply
the 100 Mbit link cap → start the host monitor and the legitimate-user generator → **warm-up 60 s →
attack 120 s → cool-down 120 s** → stop → write `run.json`. Run order is randomized from a saved
seed; each run logs its config, timing, tool versions, and a validity flag. A run where the
generator saturated is marked invalid and dropped in analysis.

Outputs per run under `data/raw/full/runs/<run_id>/`:
`legit/tasks.csv`, `legit/attempts.csv`, `legit/gen.csv` (generator health), `monitor.csv`
(target + network, 1 Hz), `run.json` (metadata).

---

## 6. Analysis: figures, tables, and the documents

### 6a. Metrics, chart figures, and LaTeX tables
```bash
python3 analysis/process.py  data/raw/full data/processed/run_metrics.csv   # per-run, per-phase metrics
python3 analysis/figures.py  data/processed/run_metrics.csv                 # F1_overview, F3, F4
python3 model/cost.py        data/processed/run_metrics.csv                 # cost model -> F5, F6, F8 + cost/sens CSVs
python3 analysis/tables.py   data/processed/run_metrics.csv                 # T1, T3, T4, T5 (LaTeX)
python3 analysis/pm_figures.py                                              # PM1_gantt (journal)
python3 analysis/pm_charts.py                                              # PM2_risk_matrix, PM3_breakeven (journal)
```
All chart PDFs land in the top-level `figures/`; LaTeX tables in `paper/tables/`; processed CSVs in
`data/processed/`.

### 6b. TikZ system diagrams (testbed / pipeline / WBS)
```bash
cd figures/src && for f in testbed pipeline wbs; do latexmk -pdf "$f.tex"; done
cp testbed.pdf pipeline.pdf wbs.pdf ../ && cd ../..
```

### 6c. ⚠️ Sync figures into each document's own `figures/` (mandatory)
The documents include `figures/<name>.pdf` **relative to the .tex**, i.e. from `paper/figures/` and
`journal/figures/`, *not* the top-level `figures/`. After regenerating any figure, copy it across or
the compiled PDF keeps the **stale** copy:
```bash
cp figures/{F1_overview,F3_timeseries,F4_bottleneck,F5_usertime,F6_orgcost,F8_tornado,testbed,pipeline}.pdf paper/figures/
cp figures/{F1_overview,F3_timeseries,F4_bottleneck,F5_usertime,F6_orgcost,F8_tornado,testbed,pipeline,wbs,PM1_gantt,PM2_risk_matrix,PM3_breakeven}.pdf journal/figures/
```

### 6d. Compile both documents
```bash
cd paper   && latexmk -pdf main.tex && cd ..   # paper/main.pdf   — 6 pages
cd journal && latexmk -pdf main.tex && cd ..   # journal/main.pdf — 10 pages
```

### 6e. Rebuild the Overleaf bundles (self-contained, bbl included)
```bash
cd journal && rm -f ../DDoS_journal_overleaf.zip && \
  zip -r ../DDoS_journal_overleaf.zip main.tex IEEEtran.cls IEEEtran.bst references.bib main.bbl pm_tables.tex figures tables && cd ..
cd paper   && rm -f ../DDoS_paper_overleaf.zip && \
  zip -r ../DDoS_paper_overleaf.zip main.tex IEEEtran.cls IEEEtran.bst references.bib main.bbl figures tables && cd ..
```
Upload to Overleaf with **New Project → Upload Project**. See
[PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md) §6 for the full build reference and a
zip sanity-check command.

---

## 7. Safety and ethics

- Attack traffic is confined to Docker `internal` networks with no route out (verified in step 2).
- `experiments/attacks.py:assert_target()` refuses any target outside `172.30.0.0/24`.
- Tools are standard open-source load/traffic generators (`hping3`, `slowhttptest`, GET workers). No
  malware or botnet code. No human subjects; all user data is synthetic.
- Spoofed SYN sources are confined to unused in-subnet addresses (needed because the isolated bridge
  has no default route); the backlog-exhaustion mechanism is identical to an Internet-facing server.

## 8. Repository layout

See [docs/LAYOUT.md](LAYOUT.md) for every directory and the role of each script.
