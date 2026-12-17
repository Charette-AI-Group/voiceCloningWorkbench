# Getting started

The app opens and records without anything extra. To train a voice and hear it, it also needs
**PyTorch** (the library the AI models run on) and at least one **voice model**. Both install from
inside the app, on **2. Choose Model**.

## 1. Install the app

Download it from the [Releases](https://github.com/Charette-AI-Group/voiceCloningWorkbench/releases) page on GitHub:

- **voiceCloningWorkbenchSetup-*version*.exe** installs it for your Windows account and adds it
  to the Start menu. It asks for no administrator rights.
- **VoiceCloningWorkbench-*version*-portable.zip** is the same app as a folder. Unzip it somewhere
  you can write to, such as Documents, and run **VoiceCloningWorkbench.exe** in it. Not in Program
  Files: PyTorch and the voice models install into that folder.

Both bring their own copy of Python, so there is nothing else to install first. They are not
signed, so the first time Windows may say it protected your PC: choose **More info**, then
**Run anyway**.

## 2. PyTorch

Every voice model runs on PyTorch, so it comes first, once, for all of them. While it is missing,
a banner across the top of **2. Choose Model** says so, and every model's **Install Model** button
is greyed out. Press **Install PyTorch**, in the banner or beside the greyed **Install Model**.
It installs the version for this computer: the GPU build if it has an NVIDIA graphics card, where
training and speaking are many times faster, otherwise the CPU build. As with a model, the app
asks first, then closes, and a terminal window runs the install, a download of several gigabytes
for the GPU build. When it is over, the app starts again by itself.

When PyTorch is there but cannot use the NVIDIA card, there is no banner, and the models still
work, on the CPU. **Install PyTorch** is then under **Hardware For Training And Speaking**, and
replaces it with the GPU build. The note above it gives the command it runs.

When you run the app from its source folder, you can instead run that command in its activated
environment, then restart the app. With an NVIDIA card:

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

## 3. A voice model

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

From the source folder, you can instead run a model's command in the activated environment, then
restart the app. For Coqui XTTS-v2:

```powershell
pip install "coqui-tts[codec]==0.28.0" six "transformers>=5.18,<5.21"
```
