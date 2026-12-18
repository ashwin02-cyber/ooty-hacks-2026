
import librosa
import librosa.display
import matplotlib.pyplot as plt
import numpy as np

# 1. Load audio
audio_path = "audio/animal.wav"

signal, sample_rate = librosa.load(
    audio_path,
    sr=None,
    mono=True
)

# 2. Display basic information
duration = len(signal) / sample_rate

print("Sample Rate:", sample_rate, "Hz")
print("Duration:", round(duration, 2), "seconds")
print("Total Samples:", len(signal))

# 3. Plot waveform
plt.figure(figsize=(12, 4))

librosa.display.waveshow(
    signal,
    sr=sample_rate
)

plt.title("Animal Audio Waveform")
plt.xlabel("Time")
plt.ylabel("Amplitude")

plt.tight_layout()
plt.show()

# 4. Generate spectrogram
spectrogram = librosa.amplitude_to_db(
    np.abs(
        librosa.stft(signal)
    ),
    ref=np.max
)

plt.figure(figsize=(12, 5))

librosa.display.specshow(
    spectrogram,
    sr=sample_rate,
    x_axis="time",
    y_axis="hz"
)

plt.colorbar(format="%+2.0f dB")

plt.title("Animal Audio Spectrogram")

plt.tight_layout()
plt.show()

# 5. Extract MFCC
mfcc = librosa.feature.mfcc(
    y=signal,
    sr=sample_rate,
    n_mfcc=13
)

print("MFCC Shape:", mfcc.shape)

# Improve visualization
vmin, vmax = np.percentile(
    mfcc, [5, 95]
)

plt.figure(figsize=(12, 5))

librosa.display.specshow(
    mfcc,
    x_axis="time",
    sr=sample_rate,
    vmin=vmin,
    vmax=vmax
)

plt.colorbar()

plt.title("Improved MFCC Features")
plt.ylabel("MFCC Coefficients")

plt.tight_layout()
plt.show()