# FIRELINE + THE BLACKOUT — Final Project Status

- **Repository:** `E:\ooty-hacks-2026-regression` (`integration/fireline-blackout-adaption` @ `c9748d018be61d36e27da4e34f43107c9e7006f5`)
- **Automated Verification (all exit `0`):** Backend `116 passed, 63 subtests` | AI-service Workspace B `78 passed` | AI-service Workspace A `53 passed` | Frontend Vitest `20/20` (`90/90` tests) | Build `754` modules (`799ms`) | ESLint `0/0` | `git diff --check` exit `0`.
- **Live Services:** Backend (`:8000`), AI Service (`:8001` CUDA), Frontend (`:5173`) — all `[200] OK`.
- **ML v2.0.0:** `rf_warm_start_finetuned` (`Macro F1: 0.4288`, `ROC-AUC: 0.6909` on untouched `2025` holdout; `frp_mw` excluded).
- **Optimisation:** `60.0 ha` vs `131.8 ha` mean across 5 seeds (`-54.5%`, `4/5` wins).
- **Adaption AI:** `completed_cached` (`500/500`, `2.66 MB`, SHA-256 `c54776fa4d070721c3ed6b2d04526a15233574fd207371e0bdf605f50e647fd4`), API `DISCONNECTED`, AutoScientist `NOT EXECUTED`.
- **External Blockers:** Official `CAL01`/`BLIND01`/`BLIND02` files, live backend GIS `crs`/`origin`, optional AutoScientist credit budget.
- **Decision:** **`READY WITH DOCUMENTED LIMITATIONS`**.
