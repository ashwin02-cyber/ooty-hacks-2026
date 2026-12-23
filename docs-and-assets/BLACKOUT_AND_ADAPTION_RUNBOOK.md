# FIRELINE + THE BLACKOUT + Adaption AI — Demo & Integration Runbook

## Branch & Status
- Integration branch: `integration/fireline-blackout-adaption` (branched from `feature/fireline-frontend-steps-1-5` @ `a8439b5`).
- Original redesign worktree (`E:\ooty-hacks-2026`, `redesign/forest-incident-operations-desk`) left completely untouched.
- Reference branch `origin/backup/ashwin-frontend-corrections` (`08486b5`) inspected; existing fixes superseded by `a8439b5`.

## Offline Startup (No External API Required)
1. **Backend (port 8000):**
   ```powershell
   E:\OotyHacks2026\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
2. **Frontend (port 5173):**
   ```powershell
   Set-Location E:\ooty-hacks-2026-regression\frontend
   npm.cmd run dev -- --host 127.0.0.1 --port 5173
   ```

## THE BLACKOUT Methodology
- **Causal filter:** Only sensor packets with `available_step <= current_step` are ingested; future packets, duplicate `packet_id`s, out-of-bounds cells (`row/col` outside `0–63`), and implausible readings (`temp < -30` or `> 1200 °C`, `humidity` outside `0–100%`, `confidence` outside `[0, 1]`) are rejected.
- **Hidden-state reconstruction:** Confidence/recency-weighted estimation distinguishing `confirmed_burning`, `confirmed_burned`, `confirmed_unburned`, `estimated_burning`, `conflicting`, and unobserved (`uncertainty = 0.85`). Unknown cells are **never** marked confirmed burning.
- **Distinct forecast horizons:** Noisy-OR spatial spread run for `+3` steps (**30 min**) and `+6` steps (**60 min**) producing distinct newly-affected cell probabilities.
- **Uncertainty-aware containment:** Ranks targets by `0.50 * burning_prob + 0.30 * expected_spread_30m + 0.20 * uncertainty` and matches ready units (`cooldown_remaining == 0`) by travel distance.
- **Dataset status:** Organiser `CAL01`, `BLIND01`, and `BLIND02` files are **not** present locally; `GET /api/blackout/demo` uses `SYNTHETIC_DEMO_BLACKOUT`. Submit real checkpoint packets via `POST /api/blackout/reconstruct` once supplied.

## Adaption AI Setup (When Credentials Are Ready)
- Install SDK in project venv: `pip install adaption`
- Set `ADAPTION_API_KEY` locally as an environment variable (**never** commit or share in chat).
- Cache exported artifacts manifest at `data/adaption_cache/manifest.json` for full offline operation.
- Endpoint `GET /api/adaption/status` reports honest, secret-free status (`sdk_installed`, `api_key_configured`, `connection_status`, `adaptation_status`, `autoscientist_status`, `dataset_id`, `last_operation_id`, `offline_fallback_available`).
- Credit balance note: User reported **1,000 credits** via Ooty Hacks referral link; additional **1,250 participant allocation is NOT yet verified**.

## Known Limitations & External Blockers
1. Supplied `CAL01`, `BLIND01`, `BLIND02` datasets are not yet placed in the workspace.
2. `ADAPTION_API_KEY` is not set and `adaption` SDK is not yet installed, so no genuine Adaptive Data or AutoScientist runs have been executed yet (zero fabricated results).
3. Live `/grid` returns `crs: null` and `origin: null`, so live maps render schematically until real GIS origin/CRS metadata is supplied.
4. AI service on port `8001` is optional/offline in standalone backend mode.
