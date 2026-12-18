
import librosa
import torch

from transformers import pipeline

torch.set_num_threads(2)

MODEL_NAME = "MIT/ast-finetuned-audioset-10-10-0.4593"

TEST_FILES = {
    "Wolf": {
        "path": "audio/animal.wav",
        "keywords": ["howl", "canidae", "wolf"]
    },

    "Dog": {
        "path": "audio/dog.wav",
        "keywords": ["dog", "bark", "canidae"]
    },

    "Bird": {
        "path": "audio/bird.wav",
        "keywords": ["bird", "chirp", "tweet"]
    }
}

print("Loading AST model...")

classifier = pipeline(
    "audio-classification",
    model=MODEL_NAME,
    device=-1
)

for animal, details in TEST_FILES.items():

    print("\n================================")
    print("EXPECTED ANIMAL:", animal)

    audio, sr = librosa.load(
        details["path"],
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

    matched = []

    print("\nTOP 5 PREDICTIONS:")

    for rank, prediction in enumerate(
        predictions, start=1
    ):

        label = prediction["label"]
        score = prediction["score"] * 100

        print(
            f"{rank}. {label}: {score:.2f}%"
        )

        if any(
            keyword in label.lower()
            for keyword in details["keywords"]
        ):
            matched.append(label)

    if matched:
        print("\nRelevant category found:", matched)
    else:
        print("\nNo relevant category found in Top 5.")

print("\nBenchmark completed!")
