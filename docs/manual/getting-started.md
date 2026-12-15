# Getting started

The app opens and records without anything extra. To train a voice and hear it, it also needs
**PyTorch** (the library the AI models run on) and at least one **voice model**. Both are installed
once, from a terminal.

Open PowerShell in the project folder and activate its environment:

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
```

## 1. PyTorch

If the computer has an NVIDIA graphics card, install the GPU build. Training and speaking are many
times faster on it:

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

Without an NVIDIA card:

```powershell
pip install torch torchaudio torchcodec
```

## 2. A voice model

Install one to start with. **Coqui XTTS-v2** is a good first choice:

```powershell
pip install "coqui-tts[codec]" six "transformers>=5.18,<5.21"
```

The **2. Choose Model** tab shows the install command for each model, with a **Copy Command**
button. Chatterbox and F5-TTS cannot be installed side by side; choose one of those two.

Restart the app after installing. The model's files (1.4 to 3 GB) download the first time you
train or speak with it, so the first run takes a few minutes.
