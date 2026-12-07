# DDoS_Cost

Measuring the **task-level disruption and economic cost of DDoS-induced service degradation** in a
network-isolated Docker testbed, and turning the measured disruption into a separated cost model
(user time, permanent loss, extra expense), an ALE, and a mitigation break-even analysis.

**Deliverables:** a 6-page IEEE paper (`paper/`), a 10-page journal version with a project-management
chapter (`journal/`), and self-contained Overleaf bundles (`DDoS_*_overleaf.zip`).

## Documentation
- **[docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md)** — master reference: what the
  project is, the full annotated tree, the end-to-end pipeline, and how every figure/table/document
  is produced. **Start here.**
- [docs/REPRODUCE.md](docs/REPRODUCE.md) — step-by-step rebuild from a bare host (testbed → data →
  figures → papers → zips).
- [docs/LAYOUT.md](docs/LAYOUT.md) — condensed map of every folder and file.
- [analysis/calibration.md](analysis/calibration.md) — how the L1–L4 attack intensities were chosen.

> **Safety:** all attack traffic stays inside `172.30.0.0/24`; isolation is verified before any
> attack runs; all user data is synthetic; no human subjects.
