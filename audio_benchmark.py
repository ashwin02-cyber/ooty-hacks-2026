
import librosa
import torch
import os

from transformers import pipeline

torch.set_num_threads(2)

MODEL_NAME = "MIT/ast-finetuned-audioset-10-10-0.4593"

classifier = pipeline(
    "audio-classification",
    model=MODEL_NAME,
    device=-1
)

# Add your reference recordings here
TEST_FILES = {
    "Wolf": "audio/animal.wav",
    "Dog": "audio/dog.wav",
    "Bird": "audio/bird.wav",
}

for expected, path in TEST_FILES.items():

    print("\n==============================")
    print("EXPECTED SOUND:", expected)

    if not os.path.exists(path):
        print("Recording not found:", path)
        continue

    audio, sr = librosa.load(
        path,
        sr=16000,
        mono=True
    )

    predictions = classifier(
        {
            "raw": audio,
            "sampling_rate": sr
        },
        top_k=5
    )

    print("TOP PREDICTIONS:")

    for prediction in predictions:
        print(
            prediction["label"],
            round(prediction["score"] * 100, 2),
            "%"
        )
