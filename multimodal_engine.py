
from ultralytics import YOLO
from transformers import pipeline
from db_manager import init_db, save_observation
import librosa
import torch
import json
from collections import Counter

torch.set_num_threads(2)

print("Loading AI models...")

# Computer Vision model
vision_model = YOLO("yolov8n.pt")

# Audio classification model
audio_model = pipeline(
    "audio-classification",
    model="MIT/ast-finetuned-audioset-10-10-0.4593",
    device=-1
)

print("Models loaded!")

# --------------------------------
# 1. IMAGE ANALYSIS
# --------------------------------

image_path = "images/animal1.jpg"

image_results = vision_model.predict(
    source=image_path,
    imgsz=416,
    conf=0.35,
    device="cpu",
    verbose=False
)

visual_detections = []

for result in image_results:

    for box in result.boxes:

        class_id = int(box.cls[0])
        confidence = float(box.conf[0])

        visual_detections.append({
            "class": vision_model.names[class_id],
            "confidence": round(confidence, 4)
        })

# --------------------------------
# 2. AUDIO ANALYSIS
# --------------------------------

audio_path = "audio/animal.wav"

audio, sr = librosa.load(
    audio_path,
    sr=16000,
    mono=True
)

audio_results = audio_model(
    {
        "raw": audio,
        "sampling_rate": sr
    },
    top_k=5
)

audio_detections = []

for prediction in audio_results:

    audio_detections.append({
        "class": prediction["label"],
        "confidence": round(
            prediction["score"], 4
        )
    })

# --------------------------------
# 3. EVENT INTEGRATION
# --------------------------------

event = {
    "event_type": "Wildlife observation",

    "visual_evidence": {
        "source": image_path,
        "detections": visual_detections
    },

    "audio_evidence": {
        "source": audio_path,
        "predictions": audio_detections
    },

    "correlation_status": "Unverified"
}

# --------------------------------
# 4. DISPLAY RESULTS
# --------------------------------

print("\n===== MULTIMODAL REPORT =====")

print(json.dumps(event, indent=4))

# Save report
with open(
    "multimodal_report.json",
    "w"
) as file:

    json.dump(event, file, indent=4)

print("\nMultimodal analysis completed!")
