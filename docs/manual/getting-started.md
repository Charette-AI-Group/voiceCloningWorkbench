# Getting started

The app opens and records without anything extra. To train a voice and hear it, it also needs
**PyTorch** (the library the AI models run on) and at least one **voice model**. PyTorch is
installed once, from a terminal; voice models install from inside the app.

## 1. PyTorch

Open PowerShell in the project folder and activate its environment:

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
```

If the computer has an NVIDIA graphics card, install the GPU build. Training and speaking are many
times faster on it:

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

Without an NVIDIA card:

```powershell
pip install torch torchaudio torchcodec
```

Restart the app afterwards.

## 2. A voice model

On **2. Choose Model**, select a model and press **Install Model**. The app asks first, then
closes, and a terminal window runs the install command shown under the button. When it is over,
the window says whether the install worked, and the app starts again by itself. See
[Choose a model](choose-a-model.md#installing-a-model) for more.

All four models share one environment, and each install changes libraries the others use. They
were tested together installed in the order they are listed: **Chatterbox Multilingual**, then
**Coqui XTTS-v2**, then **F5-TTS** (v1 and Québec are one install). So the tab offers them in that
order: at first only Chatterbox can be installed, and the models below it are grey until their
turn. pip prints version conflicts in red before the green line; they can be ignored.

The model's files (1.4 to 3 GB) download the first time you train or speak with it, so the first
run takes a few minutes.

To install a model from a terminal instead, run its command in the activated environment, then
restart the app. For Coqui XTTS-v2:

```powershell
pip install "coqui-tts[codec]" six "transformers>=5.18,<5.21"
```
