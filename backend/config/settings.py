import os

GRID_SIZE = 64
CELL_SIZE_METERS = 100

SIMULATION_INTERVAL_MINUTES = 10

TOTAL_GRID_CELLS = GRID_SIZE * GRID_SIZE

DATABASE_PATH = os.getenv("FIRELINE_DB_PATH", "backend/data/fireline.db")

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001")
AI_SERVICE_TIMEOUT_SECONDS = float(os.getenv("AI_SERVICE_TIMEOUT_SECONDS", "3.0"))

DEFAULT_RANDOM_SEED = 42

MAX_SIMULATION_STEPS = 144

# Alert proximity thresholds (in grid cells; 1 cell = 100m)
ALERT_CRITICAL_RADIUS_CELLS = float(os.getenv("ALERT_CRITICAL_RADIUS_CELLS", "2.0"))
ALERT_HIGH_RADIUS_CELLS = float(os.getenv("ALERT_HIGH_RADIUS_CELLS", "5.0"))
ALERT_MODERATE_RADIUS_CELLS = float(os.getenv("ALERT_MODERATE_RADIUS_CELLS", "9.0"))
ALERT_LOW_RADIUS_CELLS = float(os.getenv("ALERT_LOW_RADIUS_CELLS", "14.0"))
ALERT_HIGH_RISK_PROB_THRESHOLD = float(os.getenv("ALERT_HIGH_RISK_PROB_THRESHOLD", "0.55"))
ALERT_MODERATE_RISK_PROB_THRESHOLD = float(os.getenv("ALERT_MODERATE_RISK_PROB_THRESHOLD", "0.30"))

# Regional impact thresholds
IMPACT_VULNERABLE_RADIUS_CELLS = float(os.getenv("IMPACT_VULNERABLE_RADIUS_CELLS", "6.0"))
IMPACT_PREDICTED_PROB_THRESHOLD = float(os.getenv("IMPACT_PREDICTED_PROB_THRESHOLD", "0.35"))

# Organiser dataset search paths
DATASET_SEARCH_DIRS = [
    "docs-and-assets/dataset",
    "docs-and-assets/sample_data",
    "data",
]