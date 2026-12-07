# DDoS_Cost — Project Documentation

Master reference for the project: what it is, how the repository is organized, what every
file and folder does, how data flows from the testbed to the final PDFs, and how to reproduce
the whole thing end to end.

For the step-by-step build-from-a-bare-host instructions, see
[REPRODUCE.md](REPRODUCE.md). For the condensed tree, see [LAYOUT.md](LAYOUT.md). For how the
attack intensity levels were chosen, see [analysis/calibration.md](../analysis/calibration.md).
This document ties all of those together.

---

## 1. What this project is

The study measures the **task-level disruption and economic cost of DDoS-induced service
degradation**. Instead of asking only "is the server up?", it measures what real users
experience — how long their tasks take and how often they fail — under four classes of
denial-of-service attack at graded intensities, and converts that measured disruption into a
separated, non-overlapping cost model (user time lost, permanent loss, extra expense),
annualized to an ALE and run through a break-even analysis for mitigation.

Everything runs inside a **self-contained, network-isolated Docker testbed** on a single
dedicated Linux host. All attack traffic is confined to internal bridges with no route to the
Internet; isolation is verified before any attack runs. No human subjects; all user data is
synthetic.

### Deliverables
- **`paper/`** — 6-page IEEE conference paper (the core measurement study).
- **`journal/`** — 10-page journal version: the full paper plus a project-management chapter
  (PMBOK 7-framed: scope/WBS, schedule, cost/resource, risk, quality, stakeholders, lessons).
- **Overleaf bundles** — `DDoS_paper_overleaf.zip` and `DDoS_journal_overleaf.zip` at the repo
  root: self-contained, upload-and-compile archives of each document.
- **Reproducibility docs** — this folder (`docs/`).

### The headline result (so the data makes sense)
Two of the three workloads stay **clean** (0% baseline failure in every phase), so classic
downtime/failure-rate cost models see *nothing* even while users wait far longer — partial
degradation is invisible to them. At the high end (the shop under SYN/HTTP/slow floods), failure
climbs to 80–95%, costing roughly \$233k–\$288k per event and an ALE near \$3M/yr. Mitigations
are attack-specific: SYN cookies collapse the SYN flood to 0%, per-source rate limiting kills
the HTTP flood but **not** slowloris or the volumetric UDP flood.

---

## 2. The repository at a glance

```
DDoS_Cost/
├── proposal/          the spec: approved proposal + PROJECT_BRIEF.md
├── testbed/           create the isolated Docker networks + verify isolation
├── apps/              the 3 target applications (shop, lms, book): deploy, seed, snapshot
├── workloads/         the legitimate-user traffic generator (scripted tasks + Poisson driver)
├── monitoring/        1 Hz host-side monitor (CPU, TCP states, drops, link, DB)
├── experiments/       attack launchers + one-run executor + the randomized matrix scheduler
├── model/             economic parameters + the cost model (ALE, tornado, Monte-Carlo)
├── analysis/          raw → metrics, then figures, tables, and PM charts
├── figures/           all generated figure PDFs (charts + TikZ system diagrams)
│   └── src/           TikZ sources for the Visio-style system diagrams
├── data/
│   ├── raw/           per-run logs (pilot/ and full/)
│   └── processed/     the CSVs the paper is built from
├── paper/             6-page IEEE paper (main.tex + its own figures/ + tables/)
├── journal/           10-page journal version (adds PM chapter + pm_tables.tex)
├── docs/              this documentation
├── templates/         two prior papers, used only as a visual-style reference
├── scratch_probe/     throwaway probing scripts (not part of the pipeline)
├── DDoS_paper_overleaf.zip     self-contained Overleaf bundle (paper)
└── DDoS_journal_overleaf.zip   self-contained Overleaf bundle (journal)
```

---

## 3. The end-to-end pipeline

```
 config                 testbed                    experiment loop
 ───────                ───────                    ───────────────
 intensity.yaml ─┐   testbed/create_networks.sh   schedule.py plan ─► schedule.csv
 params.yaml     │   apps/setup_all.sh (snapshots)        │
                 └───────────────┬──────────────► schedule.py run ─► run_one.py (×375)
                                 │                          │
                                 ▼                          ▼
                       data/raw/<batch>/runs/<run_id>/{legit/*.csv, monitor.csv, run.json}
                                 │
          analysis/process.py ──► data/processed/run_metrics.csv
                                 │
     ┌───────────────┬──────────┴───────────┬─────────────────────┐
     ▼               ▼                       ▼                     ▼
 figures.py      model/cost.py           tables.py            pm_charts.py /
 F1,F3,F4   +params.yaml                 T1,T3,T4,T5          pm_figures.py
                F5,F6,F8 +               (LaTeX)              PM1,PM2,PM3
                cost_by_condition.csv,
                sensitivity.csv
                                 │
            figures/src/*.tex (TikZ) ─► testbed.pdf, pipeline.pdf, wbs.pdf
                                 │
                  (copy figures into paper/figures/ + journal/figures/)
                                 │
                 paper/main.tex ─► latexmk ─► paper/main.pdf   ─► DDoS_paper_overleaf.zip
                 journal/main.tex ─► latexmk ─► journal/main.pdf ─► DDoS_journal_overleaf.zip
```

The two halves are independent: the **experiment + analysis** half produces numbers and chart
PDFs; the **document** half assembles them into the papers. You can rebuild figures and papers
without re-running the (16–20 h) experiment, as long as `data/processed/run_metrics.csv` exists.

---

## 4. Folder-by-folder reference

### `proposal/` — the spec
- `PROJECT_BRIEF.md` — the authoritative specification. Defines the research questions, the
  metrics (Sec. 6), the workloads, the deadline, and instructor constraints. Everything else
  implements this.
- `Revised Proposal ….docx` — the approved proposal.

### `testbed/` — isolated network + isolation proof
- `create_networks.sh` — creates the four internal Docker bridges: `tb_edge` (generators/attacker
  entry), `tb_shop`, `tb_lms`, `tb_book` (one per app). All are Docker `internal` networks: no
  route to the Internet.
- `check_isolation.sh` — probes every `tb_*` network for a route out and prints `blocked` for each,
  with a positive control that prints `REACHABLE`. **Must pass before any attack runs.**
- `isolation_check.md`, `isolation_check_output.txt` — the recorded isolation evidence (PASS).

### `apps/` — the three target applications
Each app is a Docker-Compose stack pinned to its own CPU cores (app 2–5, DB 6–7) with memory
limits, reachable at a fixed internal IP.

| Dir | App | Stack | IP | Seed / notes |
|---|---|---|---|---|
| `shop/` | PrestaShop online store | `prestashop/prestashop:8.1` + MariaDB | 172.30.0.10 | `seed.sh` builds the search index over 19 demo products; `langpack/` serves the English pack locally (no Internet) |
| `lms/`  | Moodle LMS | `bitnamilegacy/moodle:4.5` + MariaDB | 172.30.0.20 | `seed.php` (course TB101, 200 students, file-upload assignment), `seed_quiz.php` (5-question quiz) |
| `book/` | Easy!Appointments booking | `easyappointments:1.5.1` + MySQL | 172.30.0.30 | `install.py` installs; `seed_providers.sql`+`seed.sh` seed **24 providers** (≈44k slots) so the booking workload never exhausts the calendar; `ci_config.php` disables e-mail and the built-in rate limiter |
- `setup_all.sh` — builds, waits for, seeds, and snapshots all three apps in one shot.
- `snapshot.sh` — `save`/`restore` an app's clean state; used to reset to a cold cache before
  every run. Snapshots live under `/var/lib/tb_snapshots` (outside the repo).

> **The `book` 24-provider seed is load-bearing.** The original single-provider calendar held
> ~900 slots and filled up *during* a run, so `book` baseline failure climbed to 100% with no
> attack. Seeding 24 providers fixed the confound; `workloads/tasks.py:BOOK_PROVIDERS` lists all 24.

### `workloads/` — legitimate-user traffic
- `tasks.py` — the scripted task each simulated user performs per app (the real HTTP steps: browse
  → search → add to cart for shop; log in → open course → submit for lms; pick slot → book for book).
- `driver.py` — the open-loop **Poisson arrival generator** with a retry policy and self-monitoring.
  It records every task and attempt, and reports generator health so saturated runs can be flagged.
- `image/Dockerfile` — builds `tb-loadgen:1` (python + requests + locust).

### `monitoring/` — host-side telemetry
- `collect.py` — samples at **1 Hz**: target CPU/mem/process counts, TCP connection states
  (e.g. `SYN_RECV`, established), listen/backlog drops, link bytes/drops, and DB connection counts.
  Output is `monitor.csv` per run — the evidence for *which resource* each attack exhausts.

### `experiments/` — attacks, one-run executor, scheduler
- `attacks.py` — the attack launchers: SYN flood (`hping3`), UDP flood (`hping3`), HTTP GET flood
  (worker pool), slowloris (`slowhttptest`). `assert_target()` **refuses any target outside
  `172.30.0.0/24`** — the in-code safety guard.
- `linkcap.sh` — applies a 100 Mbit `tc` cap on an app's veth so the volumetric UDP flood has a
  link to saturate.
- `intensity.yaml` — the knob values for the four levels **L1–L4** per attack, the baseline
  (no-attack) load, and the link cap. Single source of truth for intensity.
- `run_one.py` — executes **one run**: restore snapshot (cold cache) → prepare the target
  (no-mitigation: `tcp_syncookies=0`; mitigation: cookies on + per-source rate limit) → apply
  link cap → start monitor + generator → **warm-up 60 s → attack 120 s → cool-down 120 s** → stop
  → write `run.json`. Logs config, timing, tool versions, and a validity flag.
- `schedule.py` — `plan` builds the randomized matrix from a saved seed; `run` executes it and is
  **resumable** (re-run the same command after any interruption; it skips runs that already have a
  valid `run.json`).
- `image/Dockerfile` — builds `tb-attack:1` (hping3 + slowhttptest).

The full matrix = **3 apps × 4 attacks × 4 levels × 5 reps + baselines + a mitigation subset =
375 runs**, ~16–20 h unattended.

### `model/` — the economic cost model
- `params.yaml` — the economic parameters, each with a value, a range, a **source**, and an
  **assumed-vs-sourced flag**. Top-level keys: `global` (staff cost, mitigation cost, ARO, etc.)
  and `workloads` (per-app arrival rate, value per task, failure→permanent-loss rate). Anchored by
  BLS OEWS 15-1212 (\$59.97/h) and WooCommerce AOV (\$105).
- `cost.py` — reads measured metrics + `params.yaml` and computes the three **non-overlapping**
  cost categories, then ALE, a **one-at-a-time sensitivity (tornado)**, and a Monte-Carlo band.
  Writes `data/processed/cost_by_condition.csv`, `sensitivity.csv`, and figures **F5, F6, F8**.

  The model (see also the paper):
  ```
  UserTime  = λ·T·(extra_wait + repeat_work)
  PermLoss  = λ·T·FailRate·(1−r)·V
  ExtraExp  = h_resp·c_staff + C_mitigation
  OrgCost   = PermLoss + ExtraExp
  ALE       = ARO·OrgCost
  ```

### `analysis/` — raw → metrics → figures/tables
- `process.py` — turns raw run logs into **per-run, per-phase** task metrics
  (`data/processed/run_metrics.csv`), splitting attempts into warm-up/attack/cool-down by the
  attack window in `run.json`. Also produced `pilot_metrics.csv` for the pilot batch.
- `figstyle.py` — **shared matplotlib style module** imported by every chart script. Defines the
  soft, desaturated palette (per-attack colors, assumed/sourced colors, risk bands, attack/recovery
  fills), 8 pt fonts, dotted grid, and the standard figure sizes. Change the look in one place here.
- `figures.py` — the result figures: **F1_overview** (2×3: task-time p95 top row / failure rate
  bottom row, one column per app), **F3_timeseries**, **F4_bottleneck**. (Also still emits the
  legacy single-panel `F1_completion_time` and `F2_failure_rate`, which `F1_overview` superseded.)
- `tables.py` — emits LaTeX tables **T1** (attack taxonomy), **T3** (parameters), **T4**
  (conditions), **T5** (results) into `paper/tables/`.
- `pm_figures.py` — **PM1_gantt** (planned-vs-actual project timeline; result-independent).
- `pm_charts.py` — **PM2_risk_matrix** (risk register on a 5×5 probability–impact grid) and
  **PM3_breakeven** (avoided ALE vs mitigation cost per attack class); reuses `model/cost.py` so the
  numbers agree with the paper.
- `calibration.md` — how L1–L4 were chosen (the evidence they are graded).
- `verify_doi.py`, `search_ref.py` — reference-checking helpers (Crossref); used to keep the
  bibliography honest. Not part of the figure pipeline.

### `figures/` — generated figure PDFs
All chart PDFs the documents include live here (F1, F3–F6, F8, PM1–PM3, plus the TikZ diagrams
`testbed.pdf`, `pipeline.pdf`, `wbs.pdf`). The scripts above write **here** (the top-level
`figures/`); the documents read from their **own** `paper/figures/` and `journal/figures/` copies
(see §6 — this is the one manual step that bites).
- `src/` — the TikZ **standalone** sources for the Visio-style diagrams: `testbed.tex` (testbed
  architecture), `pipeline.tex` (measurement→cost pipeline), `wbs.tex` (work-breakdown structure,
  journal only). Each compiles to a tight-cropped PDF authored at ~`\textwidth` so its fonts render
  at ≈ body-text size (no LaTeX up/down-scaling).

### `data/`
- `raw/pilot/`, `raw/full/` — each batch has `schedule.csv`, `schedule_meta.json`, and
  `runs/<run_id>/` with `legit/{tasks,attempts,gen}.csv`, `monitor.csv`, `run.json`. Run IDs encode
  the condition, e.g. `shop_syn_L4_m0_r3` = shop, SYN flood, level 4, no-mitigation (`m0`), rep 3.
- `processed/` — `run_metrics.csv` (the master metrics table the paper is built from),
  `cost_by_condition.csv` (48 conditions), `sensitivity.csv`, `pilot_metrics.csv`.

### `paper/` and `journal/` — the documents
Each is a complete IEEEtran project: `main.tex`, `references.bib`, `IEEEtran.cls`, `IEEEtran.bst`,
its own `figures/` and `tables/`, and build artifacts (`main.pdf`, `.aux`, `.bbl`, `.log`, …).
- `paper/` — 6 pages. `references_verified.bib` is the vetted bibliography.
- `journal/` — 10 pages. Adds `pm_tables.tex` (the PM chapter's hand-authored LaTeX tables: risk
  register, RACI, EVM-style schedule) and two extra tables `tables/T6_crossworkload.tex`,
  `tables/T7_schedule.tex`. Figures PM1–PM3 and `wbs.pdf` appear only here.

### Other
- `templates/` — two prior papers (`samia-final.pdf`, `m40825-choueiri-final_1.pdf`) kept **only**
  as a visual-style reference (soft nested containers, green=legit / red=attack). Not compiled.
- `scratch_probe/` — ad-hoc probing scripts used during bring-up; **not** part of the pipeline.
- `README.md` — stub.

---

## 5. Reproduce from zero (experiment → data)

Full detail (prerequisites, isolation check, safety) is in **[REPRODUCE.md](REPRODUCE.md)**. The
short version, from the repo root on a dedicated Linux host:

```bash
# 1. prerequisites + helper images (see REPRODUCE.md §1)
# 2. isolated network + isolation proof  (MUST pass)
sudo bash testbed/create_networks.sh
sudo bash testbed/check_isolation.sh | tee testbed/isolation_check_output.txt
# 3. deploy + seed + snapshot the apps
sudo bash apps/setup_all.sh
# 4. run the randomized matrix (resumable; ~16–20 h)
python3 experiments/schedule.py plan --out data/raw/full --reps 5
python3 experiments/schedule.py run  --out data/raw/full
# 5. raw -> metrics
python3 analysis/process.py data/raw/full data/processed/run_metrics.csv
```

---

## 6. Reproduce the figures and the documents

This is the part the original REPRODUCE.md did not spell out. Run from the repo root.

### 6a. Chart figures and LaTeX tables (from processed metrics)
```bash
python3 analysis/figures.py    data/processed/run_metrics.csv   # F1_overview, F3, F4
python3 model/cost.py          data/processed/run_metrics.csv   # F5, F6, F8 + cost/sensitivity CSVs
python3 analysis/tables.py     data/processed/run_metrics.csv   # T1, T3, T4, T5 (LaTeX)
python3 analysis/pm_figures.py                                  # PM1_gantt (journal)
python3 analysis/pm_charts.py                                   # PM2_risk_matrix, PM3_breakeven (journal)
```
All of these write their PDFs into the **top-level `figures/`**.

### 6b. TikZ system diagrams
```bash
cd figures/src
for f in testbed pipeline wbs; do latexmk -pdf "$f.tex"; done
cp testbed.pdf pipeline.pdf wbs.pdf ../        # into top-level figures/
cd ../..
```

### 6c. ⚠️ Sync figures into each document's own `figures/`
The documents include `figures/<name>.pdf` **relative to the .tex file**, so they read from
`paper/figures/` and `journal/figures/`, *not* the top-level `figures/`. After regenerating any
figure you must copy it across, or the PDF will embed the **stale** copy (the tell-tale symptom:
a standalone render of `figures/X.pdf` looks fixed but the compiled page still shows the old one).

```bash
# paper uses the result figures + the two shared TikZ diagrams
cp figures/{F1_overview,F3_timeseries,F4_bottleneck,F5_usertime,F6_orgcost,F8_tornado,testbed,pipeline}.pdf paper/figures/
# journal uses those plus the PM figures and the WBS
cp figures/{F1_overview,F3_timeseries,F4_bottleneck,F5_usertime,F6_orgcost,F8_tornado,testbed,pipeline,wbs,PM1_gantt,PM2_risk_matrix,PM3_breakeven}.pdf journal/figures/
```
(There is deliberately no auto-sync script — keep this explicit so it is obvious which figures each
document depends on. If you add one, put it in `docs/` and reference it here.)

### 6d. Compile the papers
```bash
cd paper   && latexmk -pdf main.tex   # -> paper/main.pdf   (6 pages, 0 undefined refs)
cd ../journal && latexmk -pdf main.tex   # -> journal/main.pdf (10 pages, 0 undefined refs)
```
Verify page counts and undefined references:
```bash
pdfinfo paper/main.pdf | grep Pages        # 6
pdfinfo journal/main.pdf | grep Pages      # 10
grep -c "undefined" paper/main.log journal/main.log   # 0, 0
```

### 6e. Rebuild the Overleaf bundles
Each zip is self-contained (so Overleaf needs no bibtex pass: `main.bbl` is bundled). Build from
inside the document directory so paths are relative:
```bash
cd journal && rm -f ../DDoS_journal_overleaf.zip && \
  zip -r ../DDoS_journal_overleaf.zip main.tex IEEEtran.cls IEEEtran.bst references.bib \
      main.bbl pm_tables.tex figures tables
cd ../paper && rm -f ../DDoS_paper_overleaf.zip && \
  zip -r ../DDoS_paper_overleaf.zip main.tex IEEEtran.cls IEEEtran.bst references.bib \
      main.bbl figures tables
```
Sanity-check a bundle the way Overleaf will see it — unzip into an empty dir and compile:
```bash
mkdir /tmp/zchk && cd /tmp/zchk && unzip -q /home/ubuntu/DDoS_Cost/DDoS_journal_overleaf.zip && \
  pdflatex -interaction=nonstopmode main.tex >/dev/null && pdflatex -interaction=nonstopmode main.tex >/dev/null && \
  pdfinfo main.pdf | grep Pages
```
To use in Overleaf: **New Project → Upload Project → select the zip.**

---

## 7. Figure / table → source map

| Artifact | Produced by | Appears in |
|---|---|---|
| F1_overview (task time + failure rate) | `analysis/figures.py` | paper, journal |
| F3_timeseries | `analysis/figures.py` | paper, journal |
| F4_bottleneck | `analysis/figures.py` | paper, journal |
| F5_usertime | `model/cost.py` | paper, journal |
| F6_orgcost | `model/cost.py` | paper, journal |
| F8_tornado (sensitivity) | `model/cost.py` | paper, journal |
| testbed.pdf, pipeline.pdf | `figures/src/*.tex` (TikZ) | paper, journal |
| wbs.pdf | `figures/src/wbs.tex` (TikZ) | journal only |
| PM1_gantt | `analysis/pm_figures.py` | journal only |
| PM2_risk_matrix, PM3_breakeven | `analysis/pm_charts.py` | journal only |
| T1 taxonomy, T3 params, T4 conditions, T5 results | `analysis/tables.py` | paper, journal |
| T6 crossworkload, T7 schedule, pm_tables | hand-authored LaTeX in `journal/` | journal only |
| run_metrics.csv | `analysis/process.py` | input to everything above |
| cost_by_condition.csv, sensitivity.csv | `model/cost.py` | numbers quoted in prose |

(`F1_completion_time.pdf` and `F2_failure_rate.pdf` in `figures/` are legacy single-panel
versions, superseded by `F1_overview` and no longer included by the documents.)

---

## 8. Conventions and gotchas

- **Run IDs:** `<app>_<attack>_<level>_m<0|1>_r<rep>` — `m0` no-mitigation, `m1` mitigation.
- **Phases:** every run is warm-up (60 s) → attack (120 s) → cool-down (120 s); metrics are split
  by these windows using the attack timestamps in `run.json`.
- **Clean vs degraded:** `shop` is the sensitive workload (fails hard under load); `lms` and `book`
  stay at 0% baseline failure — that contrast *is* the paper's point.
- **Figure fonts:** author each figure at (or very near) its placement width so `\includegraphics`
  scale stays ≈1.0; up-scaling makes fonts look huge, down-scaling makes them tiny. The soft palette
  and 8 pt fonts live in `analysis/figstyle.py` (charts) and in each `figures/src/*.tex` (TikZ).
- **Float placement:** wide `figure*` floats are declared earlier in the body so they rise to the
  top of a later page *alone*, avoiding two wide figures stacking.
- **The figure-sync step (§6c) is manual and mandatory** — the single most common reason a change
  "doesn't show up" in the compiled PDF.
- **Never invent** references, numbers, or results; all attack traffic stays inside
  `172.30.0.0/24`; app data is synthetic; no human subjects.
```
