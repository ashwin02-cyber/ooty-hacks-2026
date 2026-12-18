import sqlite3
import json
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "wildlife_observations.db"


def get_connection():
    """Creates and returns a connection to the SQLite database."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """Creates the observations table if it doesn't already exist."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            event_type TEXT,
            image_source TEXT,
            audio_source TEXT,
            top_visual_class TEXT,
            top_visual_conf REAL,
            visual_detections_json TEXT,
            top_audio_class TEXT,
            top_audio_conf REAL,
            audio_predictions_json TEXT,
            correlation_status TEXT,
            notes TEXT
        )
    """)

    conn.commit()
    conn.close()


def save_observation(report: dict, notes: str = "") -> int:
    """
    Takes a report dict (matching multimodal_report.json) and inserts it into SQLite.
    Returns the newly created observation ID.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    event_type = report.get("event_type", "Unknown")

    visual = report.get("visual_evidence", {})
    image_source = visual.get("source", "")
    visual_detections = visual.get("detections", [])

    # Extract top visual detection for quick sorting/filtering
    if visual_detections:
        top_visual = max(visual_detections, key=lambda x: x.get("confidence", 0))
        top_visual_class = top_visual.get("class", "None")
        top_visual_conf = float(top_visual.get("confidence", 0.0))
    else:
        top_visual_class = "None"
        top_visual_conf = 0.0

    audio = report.get("audio_evidence", {})
    audio_source = audio.get("source", "")
    audio_predictions = audio.get("predictions", [])

    # Extract top audio prediction
    if audio_predictions:
        top_audio = max(audio_predictions, key=lambda x: x.get("confidence", 0))
        top_audio_class = top_audio.get("class", "None")
        top_audio_conf = float(top_audio.get("confidence", 0.0))
    else:
        top_audio_class = "None"
        top_audio_conf = 0.0

    correlation_status = report.get("correlation_status", "Unverified")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO observations (
            timestamp, event_type, image_source, audio_source,
            top_visual_class, top_visual_conf, visual_detections_json,
            top_audio_class, top_audio_conf, audio_predictions_json,
            correlation_status, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        timestamp,
        event_type,
        image_source,
        audio_source,
        top_visual_class,
        top_visual_conf,
        json.dumps(visual_detections),
        top_audio_class,
        top_audio_conf,
        json.dumps(audio_predictions),
        correlation_status,
        notes
    ))

    obs_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return obs_id


def get_all_observations():
    """Fetches all observations ordered by most recent first."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row  # Lets us access columns by name
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM observations ORDER BY id DESC")
    rows = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return rows


if __name__ == "__main__":
    # Quick standalone test using your existing multimodal_report.json
    init_db()
    print("Database initialized.")

    try:
        with open("multimodal_report.json", "r") as f:
            sample_report = json.load(f)

        new_id = save_observation(sample_report, notes="Imported from existing multimodal_report.json")
        print(f"Saved observation with ID: {new_id}")

        all_obs = get_all_observations()
        print(f"Total observations in DB: {len(all_obs)}")
        print("Latest record summary:", {
            "id": all_obs[0]["id"],
            "timestamp": all_obs[0]["timestamp"],
            "top_visual": all_obs[0]["top_visual_class"],
            "top_visual_conf": all_obs[0]["top_visual_conf"],
            "top_audio": all_obs[0]["top_audio_class"],
            "status": all_obs[0]["correlation_status"],
        })
    except FileNotFoundError:
        print("multimodal_report.json not found. Run multimodal_engine.py first.")