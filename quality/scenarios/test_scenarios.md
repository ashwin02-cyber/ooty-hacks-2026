# Simulation Test Scenarios — The Fireline

> **Scope note:** These are synthetic software verification scenarios for validating simulation logic, API contracts, and UI rendering on a 64×64 (100m × 100m) grid. They do **not** represent claims about real-world wildfire physics or organiser dataset values.

## Scenario Matrix

| ID | Scenario Name | Initial Conditions | Expected Software Behaviour |
| :--- | :--- | :--- | :--- |
| `SC-01` | Single ignition point | 1 ignited cell at center `(32, 32)`, calm wind (`0 m/s`), nominal moisture (`0.5`). | Fire state advances deterministically from `(32, 32)`; contiguous burned area grows cleanly without index-out-of-bounds errors. |
| `SC-02` | Multiple ignition points | 3 separated ignitions at `(10, 10)`, `(32, 32)`, `(54, 54)`. | All 3 fronts evolve concurrently; total burned cell count equals the union (no double-counting when fronts merge). |
| `SC-03` | High-wind conditions | Single ignition at `(32, 16)`, high wind vector (`east`, normalized/extreme value). | Spread rate biases asymmetrically downwind compared to `SC-01`; no numerical overflow or `NaN` values in probabilities (`0.0–1.0`). |
| `SC-04` | Low-moisture conditions | Single ignition at `(32, 32)`, fuel moisture near lower bound (`0.05`). | Burned area after fixed ticks is greater than or equal to `SC-01` under identical wind and resources. |
| `SC-05` | Multiple simultaneous fire zones | 2 active clusters with distinct hazard priorities/weights. | Resource allocator tracks both zones and outputs valid assignments in `snake_case` JSON without dropping either zone. |
| `SC-06` | Limited firefighting resources | Active front with `units_available = 1` and strict `water_budget`. | Suppressant usage never exceeds available budget; engine logs unmet demand instead of producing negative inventory or crashing. |
| `SC-07` | Unreachable fire zones | Ignited cell isolated behind an impassable barrier mask / disconnected cell. | Dispatch module marks zone as unreachable (no infinite pathfinding loop, respects timeout) and reallocates units to reachable threats. |

## Determinism Check (`DET-01`)
Run `SC-01` and `SC-02` **twice** with identical input payloads and random seed:
- Assert `burned_area_ha`, `containment_time_min`, `resource_usage`, and `units_deployed` match exactly across both runs.
- Assert every returned probability/confidence float satisfies `0.0 <= value <= 1.0`.
