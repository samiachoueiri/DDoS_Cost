# Repository layout

Condensed map of every directory and the role of each file. For the full narrative — pipeline,
data schemas, build steps, gotchas — see [PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md).

```
DDoS_Cost/
├── proposal/
│   ├── PROJECT_BRIEF.md       the spec (research questions, metrics Sec.6, constraints)
│   └── Revised Proposal ….docx   approved proposal
├── testbed/
│   ├── create_networks.sh     create the 4 isolated Docker bridges (tb_edge/shop/lms/book)
│   ├── check_isolation.sh     probe every testbed net for a route out (run before any attack)
│   ├── isolation_check.md         recorded isolation evidence (PASS)
│   └── isolation_check_output.txt
├── apps/
│   ├── shop/  docker-compose.yml, seed.sh, langpack/   PrestaShop @172.30.0.10
│   ├── lms/   docker-compose.yml, seed.php, seed_quiz.php   Moodle @172.30.0.20
│   ├── book/  docker-compose.yml, install.py, seed.sh,
│   │          seed_providers.sql, ci_config.php        Easy!Appointments @172.30.0.30 (24 providers)
│   ├── setup_all.sh           build + seed + snapshot all three apps
│   └── snapshot.sh            save/restore an app's clean state (per-run reset)
├── workloads/
│   ├── tasks.py               scripted user task per app (the steps a user performs)
│   ├── driver.py              open-loop Poisson generator + retry policy + self-monitoring
│   └── image/Dockerfile       tb-loadgen:1 (python + requests + locust)
├── monitoring/
│   └── collect.py             1 Hz host monitor: CPU/mem/procs, TCP states, backlog/link drops, DB
├── experiments/
│   ├── attacks.py             SYN/UDP/HTTP/slow launchers + target guard (172.30.0.0/24 only)
│   ├── linkcap.sh             100 Mbit tc cap on an app's veth (volumetric attack needs a link)
│   ├── intensity.yaml         L1–L4 knob values per attack; baseline load; link cap
│   ├── run_one.py             execute ONE run (restore→prepare→warmup→attack→cooldown→log)
│   ├── schedule.py            plan the randomized matrix; run it (resumable)
│   └── image/Dockerfile       tb-attack:1 (hping3 + slowhttptest)
├── model/
│   ├── params.yaml            economic params: value, range, source, assumed-flag
│   └── cost.py                3 non-overlapping cost categories + ALE + tornado + Monte-Carlo
│                              → F5, F6, F8, cost_by_condition.csv, sensitivity.csv
├── analysis/
│   ├── process.py             raw runs → per-run per-phase metrics (data/processed/)
│   ├── figstyle.py            SHARED matplotlib style (soft palette, 8pt) — imported by all charts
│   ├── figures.py             F1_overview, F3_timeseries, F4_bottleneck
│   ├── tables.py              LaTeX tables T1, T3, T4, T5
│   ├── pm_figures.py          PM1_gantt (journal)
│   ├── pm_charts.py           PM2_risk_matrix, PM3_breakeven (journal)
│   ├── calibration.md         how L1–L4 were chosen (evidence)
│   └── verify_doi.py, search_ref.py   reference checking against Crossref
├── figures/                   generated figure PDFs (F1,F3–F6,F8,PM1–PM3,testbed,pipeline,wbs)
│   └── src/                   TikZ standalone sources: testbed.tex, pipeline.tex, wbs.tex
├── data/
│   ├── raw/<batch>/runs/<run_id>/    legit/*.csv, monitor.csv, run.json  (+ schedule.csv, meta)
│   └── processed/             run_metrics.csv, cost_by_condition.csv, sensitivity.csv, pilot_metrics.csv
├── paper/                     6-page IEEE paper: main.tex, references*.bib, IEEEtran.*, figures/, tables/
├── journal/                   10-page version: + pm_tables.tex, tables/T6,T7, figures/PM*, wbs
├── docs/                      PROJECT_DOCUMENTATION.md, REPRODUCE.md, LAYOUT.md
│                              (calibration write-up lives at analysis/calibration.md)
├── templates/                 2 prior papers — visual-style reference only (not compiled)
├── scratch_probe/             ad-hoc bring-up probes (NOT part of the pipeline)
├── DDoS_paper_overleaf.zip    self-contained Overleaf bundle (paper)
└── DDoS_journal_overleaf.zip  self-contained Overleaf bundle (journal)
```

## Data flow

```
intensity.yaml ─┐
                ├─► schedule.py plan ─► schedule.csv ─► schedule.py run ─► run_one.py ─┐
apps (snapshots)┘                                                                      │
                                                        ┌──────────────────────────────┘
                                 data/raw/<batch>/runs/<run_id>/{legit,monitor.csv,run.json}
                                                        │
      process.py ─► run_metrics.csv ─► figures.py (F1,F3,F4), tables.py (T1,T3–T5),
                                        cost.py + params.yaml ─► cost_by_condition.csv,
                                        sensitivity.csv, figures F5,F6,F8;
                                        pm_figures.py/pm_charts.py ─► PM1–PM3
                                        figures/src/*.tex ─► testbed/pipeline/wbs.pdf
                                                        │
                      copy figures ─► paper/figures/ + journal/figures/   (manual, mandatory)
                                                        │
                       paper/main.tex, journal/main.tex ─► latexmk ─► *.pdf ─► *_overleaf.zip
```
```
