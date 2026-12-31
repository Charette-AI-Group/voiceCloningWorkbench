# Voice Cloning Workbench — user manual

*[Ce manuel en français](fr/README.md)*

Voice Cloning Workbench makes a copy of your voice with an AI model and lets you hear it say
anything you type. You work through four tabs, left to right:

| # | Page | What it covers |
|---|------|----------------|
| 0 | [Getting started](getting-started.md) | Installing the app, PyTorch and a voice model |
| 1 | [Record your voice](record-your-voice.md) | Recording takes for a set length of time |
| 2 | [Choose a model](choose-a-model.md) | Picking an AI model, and the GPU or CPU to run it on |
| 3 | [Train your voice](train-your-voice.md) | Turning your recordings into a voice |
| 4 | [Test your voice](test-your-voice.md) | Typing text and hearing it in your voice |

Only clone your own voice, or the voice of someone who has agreed to it.

## Language

The app is in English or French. Choose under **Options > Language** (each language is listed
in its own name: **English**, **Français**). The app restarts to switch: choose **Restart Now**,
or **Later** to switch the next time you start it. The first time, it uses the language Windows
is in.

In French, the text to read aloud on **1. Record Voice** is in French too, and a model that speaks
French starts with French chosen on **3. Train Voice**. To clone a voice for speaking French,
record in French.

## The short version

1. On **1. Record Voice**, set **Record For** to 2 minutes, press **Record**, and read the text on
   screen aloud.
2. On **2. Choose Model**, install PyTorch and the models if they are not installed yet (see
   [Getting started](getting-started.md)), choose **Coqui XTTS-v2**, tick the licence agreement,
   and choose the GPU.
3. On **3. Train Voice**, give the voice a name and press **Train Voice**.
4. On **4. Test Voice**, type something and press **Speak** (or Ctrl+Enter).

## Where your files are

Everything the app makes is kept in **Documents\Voice Cloning Workbench**, in a folder for each
kind of file:

| Folder | What is in it |
|--------|---------------|
| `Original Voices` | Your takes: recordings of your own voice, which voices are cloned from |
| `Cloned Voices` | One folder for each voice you have trained |
| `Generated Samples` | Everything the app has spoken, kept by itself |
| `Favorite Samples` | The samples you keep, with **Save As...** on the Test Voice tab |
| `Models` | The AI models the app has downloaded (1.4 to 3 GB each) |

To open it in File Explorer, choose **Open App Folder** at the bottom of
**Options > File Locations**.

To keep any of them somewhere else, such as on a bigger drive, choose **Options > File Locations**,
then **Original Voices...**, **Cloned Voices...**, **Generated Samples...**,
**Favorite Samples...** or **Models...**, and pick a folder. Hovering over each one shows the
folder it uses now. The app offers to move what is already in the old folder (ticked, unless you
untick it), then restarts to switch: choose **Restart Now**, or **Later** to switch the next time
you start it. The move happens as the app starts, before its window opens. Each kind of file needs
a folder of its own: a folder already used for another kind, or inside one, is refused, and the
status bar says why.

Your settings and the app's log stay in `%APPDATA%\Voice Cloning Workbench`. Paste that into the
File Explorer address bar to open it.

While the app starts, a splash screen shows its version and what it is loading. It closes when the
window appears: about a second later, or a few seconds the first time after you turn the computer
on.

The app remembers your choices between sessions, and reopens its window where you last closed it, at the same size, maximized if it was. If that was on a monitor that is no longer connected, it opens on one that is.

## Reading this manual

**Help > User Manual** (or F1) opens this manual in a window of its own, so you can keep it beside
the app while you work. It needs no internet. Links open the other pages; **Back** returns to where
you were, and **Contents** to the first page.

To make the text larger or smaller, use **Larger Text** and **Smaller Text** at the top of the
window, or hold Ctrl and press + or -, or turn the mouse wheel. **Normal Size** (Ctrl+0) goes back
to the usual size. What you are reading stays in view, and the size you choose is kept for next
time.

**Help > App Website**, just below, opens the app's website in your browser. The newest version is
there to download, with a quick start and a shorter manual.

## When something goes wrong

Failures open a message box that says what happened and what to do. If a message mentions the
log file, it is `%APPDATA%\Voice Cloning Workbench\voiceCloningWorkbench.log`.

| Problem | What to do |
|---------|------------|
| "No microphone found" | Plug one in and press **Refresh** on the Record Voice tab. In Windows, check **Settings > Privacy & security > Microphone** allows desktop apps. |
| The level meter stays empty | The wrong microphone is chosen, or it is muted. Press **Check Level** to test it without recording. |
| The meter says **Too Loud - Lower the Volume** | Move **Volume** to the left, or move back from the microphone; distorted takes make a distorted voice. |
| The meter says **Too Quiet - Raise the Volume** with **Volume** at the far right | Raise the microphone's level in Windows: **Settings > System > Sound**, choose the microphone, then **Input volume**. See [Setting the volume](record-your-voice.md#setting-the-volume). |
| The GPU is greyed out | PyTorch was installed without CUDA. Press **Install PyTorch** on **2. Choose Model**. |
| "The GPU ran out of memory" | Close other programs that use the GPU (games, other AI tools), or choose the CPU. |
| The window opens in an awkward place or size | Move or resize it and close the app; it reopens that way. To go back to the default, close the app and delete the `[window]` section from `%APPDATA%\Voice Cloning Workbench\settings.ini`. |
| The install window ends in red | The messages above it say why, often no internet connection. Fix that, then press **Install Model** again. |
| The install window shows red lines about version conflicts | pip compares the versions each library asks for. The conflicts between these models are known and harmless; see [Choose a model](choose-a-model.md#installing-a-model). |
| Another model stopped working after an install | Installing a model can replace a library version another one needs. Coqui XTTS-v2 notices: its status says it is not usable yet, and **Install Model** puts back what it needs. |
| The first Train or Speak takes minutes | The model is downloading (1.4 to 3 GB). It happens once. |
| The cloned voice sounds unlike you | Record more, in a quiet room, with natural expression, and train again. See the tips in [Record your voice](record-your-voice.md). |
