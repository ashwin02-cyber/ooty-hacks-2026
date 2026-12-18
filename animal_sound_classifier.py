
import librosa
import torch

from transformers import pipeline

# 1. Configure CPU
torch.set_num_threads(2)

# 2. Model configuration
MODEL_NAME = (
    "MIT/ast-finetuned-audioset-10-10-0.4593"
)

AUDIO_PATH = "audio/animal.wav"

print("Loading Audio Spectrogram Transformer...")

# 3. Load pretrained classifier
classifier = pipeline(
    task="audio-classification",
    model=MODEL_NAME,
    device=-1
)

print("Model loaded successfully!")

# 4. Load audio at 16 kHz
print("\nLoading audio...")

audio, sample_rate = librosa.load(
    AUDIO_PATH,
    sr=16000,
    mono=True
)

print("Sample Rate:", sample_rate)
print("Duration:", round(len(audio) / sample_rate, 2))

# 5. Prepare audio input
audio_input = {
    "raw": audio,
    "sampling_rate": sample_rate
}

# 6. Run classification

# Run classification across all supported classes
print("\nClassifying audio...")

all_predictions = classifier(
    audio_input,
    top_k=527
)

# Display top 10 predictions
print("\n========== TOP 10 PREDICTIONS ==========")

for index, prediction in enumerate(
    all_predictions[:10], start=1
):
    print(
        f"{index}. {prediction['label']}: "
        f"{prediction['score'] * 100:.2f}%"
    )

# Search for animal-related classes
keywords = [
    "howl",
    "canidae",
    "wolf",
    "wild animal",
    "animal",
    "dog",
    "growling",
    "bark"
]

print("\n========== ANIMAL-RELATED SCORES ==========")

animal_predictions = [
    prediction
    for prediction in all_predictions
    if any(
        keyword in prediction["label"].lower()
        for keyword in keywords
    )
]

animal_predictions.sort(
    key=lambda item: item["score"],
    reverse=True
)

for prediction in animal_predictions:
    print(
        f"{prediction['label']}: "
        f"{prediction['score'] * 100:.4f}%"
    )

print("\nAnalysis completed!")
