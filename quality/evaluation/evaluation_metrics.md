# Evaluation Framework — Baseline vs. Optimised Strategies

All metrics are computed identically for the **Baseline** strategy (e.g., naive nearest-fire dispatch) and the **Optimised** strategy (AI/ML-assisted allocation) on the same initial scenario snapshot.

## Core Metrics

| Metric | JSON Key (`snake_case`) | Unit | Direction | Definition |
| :--- | :--- | :--- | :--- | :--- |
| Burned area | `burned_area_ha` | Hectares (`ha`) | Lower is better | `total_burned_cells * 1.0` (each 100m × 100m cell = 1 hectare). |
| Containment time | `containment_time_min` | Minutes (`min`) | Lower is better | Elapsed simulated minutes from ignition until zero active burning cells remain (or simulation cap is reached). |
| Resource usage | `resource_usage` | Liters / units | Lower is better | Cumulative water or suppressant consumed across all deployed units. |
| Units deployed | `units_deployed` | Count (`int`) | Lower is better | Peak or total distinct firefighting units dispatched during the run. |
| Coverage | `threatened_coverage` | Ratio (`0.0–1.0`) | Higher is better | `protected_threatened_cells / total_threatened_cells` (Frontend displays as `%`). |

## Comparison Formula

For each metric $m$, report the raw value for both strategies plus relative delta:

$$\Delta_{\%} = \frac{\text{optimised} - \text{baseline}}{\text{baseline}} \times 100$$

- **Edge case:** If `baseline == 0`, report `delta_pct: null` (never return `NaN` or `Infinity`).
- **Contract compliance:** All ratios stay in `[0.0, 1.0]` as native Python `float`; timestamps in ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`).
