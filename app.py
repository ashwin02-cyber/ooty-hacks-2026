
import streamlit as st
import pandas as pd
import cv2
import io

from PIL import Image
from collections import Counter
from ultralytics import YOLO

# -------------------------------
# 1. PAGE CONFIGURATION
# -------------------------------

st.set_page_config(
    page_title="Wildlife AI",
    page_icon="🐘",
    layout="wide"
)

st.title("Wildlife AI Detection System")

st.caption(
    "AI-powered wildlife detection using "
    "YOLOv8 and Computer Vision"
)

# -------------------------------
# 2. LOAD MODEL
# -------------------------------

@st.cache_resource
def load_model():
    return YOLO("yolov8n.pt")

model = load_model()

# -------------------------------
# 3. SIDEBAR SETTINGS
# -------------------------------

st.sidebar.header("Detection Settings")

confidence = st.sidebar.slider(
    "Confidence Threshold",
    min_value=0.10,
    max_value=0.90,
    value=0.35,
    step=0.05
)

st.sidebar.info(
    "Higher thresholds filter out more "
    "low-confidence detections."
)

st.sidebar.write("Processing device: CPU")

# -------------------------------
# 4. IMAGE UPLOAD
# -------------------------------

uploaded_file = st.file_uploader(
    "Upload a wildlife photograph",
    type=["jpg", "jpeg", "png"]
)

if uploaded_file is not None:

    image = Image.open(uploaded_file).convert("RGB")

    st.subheader("Uploaded Photograph")

    st.image(
        image,
        caption="Original wildlife image",
        use_container_width=True
    )

    # -------------------------------
    # 5. RUN DETECTION
    # -------------------------------

    if st.button("Detect Wildlife", type="primary"):

        with st.spinner("Analysing image..."):

            results = model.predict(
                source=image,
                imgsz=416,
                conf=confidence,
                device="cpu",
                verbose=False
            )

        result = results[0]

        # -------------------------------
        # 6. EXTRACT DETECTIONS
        # -------------------------------

        detections = []

        for box in result.boxes:

            class_id = int(box.cls[0])
            class_name = model.names[class_id]

            score = float(box.conf[0])

            x1, y1, x2, y2 = map(
                int, box.xyxy[0].tolist()
            )

            detections.append({
                "Animal": class_name,
                "Confidence (%)": round(score * 100, 2),
                "X1": x1,
                "Y1": y1,
                "X2": x2,
                "Y2": y2
            })

        # -------------------------------
        # 7. ANNOTATED IMAGE
        # -------------------------------

        annotated_bgr = result.plot()
        annotated_rgb = cv2.cvtColor(
            annotated_bgr,
            cv2.COLOR_BGR2RGB
        )

        # -------------------------------
        # 8. DISPLAY RESULTS
        # -------------------------------

        st.divider()

        st.subheader("Detection Results")

        col1, col2 = st.columns(2)

        with col1:
            st.image(
                image,
                caption="Original Image",
                use_container_width=True
            )

        with col2:
            st.image(
                annotated_rgb,
                caption="AI Detection Output",
                use_container_width=True
            )

        # -------------------------------
        # 9. ANALYTICS
        # -------------------------------

        st.subheader("Wildlife Analytics")

        total = len(detections)

        species_count = Counter(
            item["Animal"] for item in detections
        )

        average_confidence = (
            sum(item["Confidence (%)"] for item in detections)
            / total if total else 0
        )

        c1, c2, c3 = st.columns(3)

        c1.metric("Total Detections", total)

        c2.metric(
            "Species Categories",
            len(species_count)
        )

        c3.metric(
            "Average Confidence",
            f"{average_confidence:.2f}%"
        )

        # -------------------------------
        # 10. SPECIES DISTRIBUTION
        # -------------------------------

        if species_count:

            st.subheader("Species Distribution")

            chart_data = pd.DataFrame(
                list(species_count.items()),
                columns=["Animal", "Count"]
            ).set_index("Animal")

            st.bar_chart(chart_data)

            # -------------------------------
            # 11. DETECTION TABLE
            # -------------------------------

            st.subheader("Individual Detections")

            df = pd.DataFrame(detections)

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

            # -------------------------------
            # 12. DOWNLOAD RESULT
            # -------------------------------

            buffer = io.BytesIO()

            Image.fromarray(annotated_rgb).save(
                buffer,
                format="PNG"
            )

            st.download_button(
                label="Download Detection Image",
                data=buffer.getvalue(),
                file_name="wildlife_detection.png",
                mime="image/png"
            )

        else:

            st.warning(
                "No objects detected above the selected "
                "confidence threshold."
            )

else:

    st.info(
        "Upload an animal photograph to begin detection."
    )
