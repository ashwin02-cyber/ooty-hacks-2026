# Wildfire Spread Simulation Engine (`ai-service/simulation`)

Offline 2D cellular-automaton wildfire spread engine for **Mission 01 — The Fireline**.

## Specifications
- **Grid dimensions:** `64 × 64` cells
- **Cell resolution:** `100 m × 100 m` (`10,000 m²` = `1.0 ha` = `0.01 km²` per cell)
- **Timestep:** `10 minutes` per step
- **Offline operation:** Pure Python + NumPy; requires no network access or external datasets.

## Coordinate & Wind Conventions
- **Grid coordinates:** `(row, col)` where `row = 0` is North, `row = 63` is South, `col = 0` is West, `col = 63` is East.
- **Wind direction (`wind_direction_deg`):** Meteorological bearing indicating where the wind blows **FROM**:
  - `0°` = North wind (blowing South, `+row`)
  - `90°` = East wind (blowing West, `-col`)
  - `180°` = South wind (blowing North, `-row`)
  - `270°` = West wind (blowing East, `+col`)

## Assumptions & Limitations
- **Not scientifically validated:** Spread probabilities use simplified empirical multipliers (distance, fuel density, fuel moisture, wind alignment, terrain slope) and are **not** calibrated against historical wildfires or operational fire-behavior models (e.g., FARSITE/Prometheus).
- **Uniform static wind:** Wind speed and direction are constant across the grid and across timesteps within a single simulation run.
- **Local spread only:** Fire propagates strictly to the 8-connected Moore neighborhood; long-range ember spotting, crown-fire transitions, and suppression interventions are not modeled.
- **Discrete cell states:** Cells transition `UNBURNED -> BURNING -> BURNED` with configurable `burn_duration_steps`.
- **Synthetic test inputs:** Unit tests use clearly labeled synthetic terrain, fuel, moisture, and wind arrays; no organiser datasets are fabricated or assumed.
