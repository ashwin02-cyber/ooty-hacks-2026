
from ultralytics import YOLO
from collections import Counter
import cv2
import os

# 1. Load pretrained YOLO model
print("Loading YOLO model...")

model = YOLO("yolov8n.pt")

# 2. Display supported classes
print("\nSupported object classes:")
print("Number of classes:", len(model.names))

for class_id, class_name in model.names.items():
    print(class_id, ":", class_name)

# 3. Input image
image_path = "images/animal4.jpg"

if not os.path.exists(image_path):
    raise FileNotFoundError(f"Image not found: {image_path}")

# 4. Confidence threshold
CONFIDENCE_THRESHOLD = 0.35

print("\nConfidence threshold:",
      CONFIDENCE_THRESHOLD)

# 5. Run detection
print("\nDetecting objects...")

results = model.predict(
    source=image_path,
    imgsz=416,
    conf=CONFIDENCE_THRESHOLD,
    device="cpu",
    verbose=False
)

# 6. Store detection information
detected_animals = []
confidence_scores = []

# 7. Process results
for result in results:

    for box in result.boxes:

        class_id = int(box.cls[0])
        confidence = float(box.conf[0])

        class_name = model.names[class_id]

        x1, y1, x2, y2 = map(
            int, box.xyxy[0].tolist()
        )

        detected_animals.append(class_name)
        confidence_scores.append(confidence)

        print("\nDetected:", class_name)
        print("Confidence:", round(confidence * 100, 2), "%")
        print("Bounding Box:", x1, y1, x2, y2)

    # 8. Generate annotated image
    annotated_image = result.plot()

    output_path = "images/detection_result.jpg"

    cv2.imwrite(output_path, annotated_image)

# 9. Display analytics
print("\n========== WILDLIFE ANALYTICS ==========")

counts = Counter(detected_animals)

print("Total detections:", len(detected_animals))

for animal, count in counts.items():
    print(animal, ":", count)

if confidence_scores:
    average_confidence = (
        sum(confidence_scores) / len(confidence_scores)
    )

    print(
        "Average confidence:",
        round(average_confidence * 100, 2),
        "%"
    )
else:
    print("No objects detected.")

print("\nSaved result:", output_path)
print("Detection completed!")
