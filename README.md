# Voice Cloning Workbench

**[Website and user manual](https://charette-ai-group.github.io/voiceCloningWorkbench/)** - the
site lives in [`docs/`](docs/) and is published from there.

A desktop app (PySide6) that clones your voice in four steps, one tab each:

1. **Record Voice** - record yourself for a set number of seconds or minutes, reading the text on screen.
2. **Choose Model** - pick an AI voice model and whether it runs on the GPU or the CPU.
3. **Train Voice** - the model learns your voice from the recordings you tick.
4. **Test Voice** - type any text and hear it spoken in your cloned voice; compare the samples
   side by side, describe them, and keep the best in Favorite Samples.

The interface is in English or French: **Options > Language**. It follows the Windows language
the first time, and the app restarts to switch.

## Download

For Windows 10 and 11, from the
[Releases](https://github.com/Charette-AI-Group/voiceCloningWorkbench/releases) page:

- `voiceCloningWorkbenchSetup-<version>.exe` installs the app for your Windows account, with no
  administrator prompt, and adds it to the Start menu.
- `VoiceCloningWorkbench-<version>-portable.zip` is the same app as a folder. Unzip it somewhere
  you can write to (not Program Files: the app installs PyTorch and the voice models into it) and
  run `VoiceCloningWorkbench.exe`.

Neither is signed, so Windows SmartScreen may stop the first run: **More info > Run anyway**.
PyTorch and the voice models are not included; the app installs them from the **Choose Model**
tab (see the [user manual](docs/manual/getting-started.md)).

## One-time setup

To run the app from this checkout instead:

```powershell
cd W:\projects\26VCWB
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

That is enough to run the app and record. To train and speak you also need PyTorch and at least
one voice model.

### PyTorch

With an NVIDIA GPU (much faster):

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

CPU only:

```powershell
pip install torch torchaudio torchcodec
```

The **Choose Model** tab shows what it found: the GPU, and whether this PyTorch can use it. While
PyTorch is missing, a banner across the top of the tab (`ui/workbench/torchBanner.py`) says every
model needs it first, and its **Install PyTorch** button, which also stands beside each greyed
Install Model, runs the right one of these for this computer, the way Install Model does below. A
PyTorch that cannot use the NVIDIA GPU that is there gets the button under Hardware instead.
Replacing a CPU-only PyTorch takes `pip install --force-reinstall --no-deps ...` from the CUDA
index (`appConfig.torchCudaReplaceCommand`): plain `pip install torch` sees torch installed and
leaves it.

### Voice models

Install them in the order listed (see below).

| Model | Install | Languages | Needs | Licence |
|-------|---------|-----------|-------|---------|
| Chatterbox Multilingual | `pip install -e ".[chatterbox]"`, then `pip install "transformers>=5.18,<5.21"` | 23 | 5 s minimum, uses the first 10 s | MIT (output is watermarked) |
| Coqui XTTS-v2 | `pip install -e ".[xtts]"` | 17 | 6 s minimum, 1 min+ best | CPML, non-commercial |
| F5-TTS v1 | `pip install -e ".[f5tts]"` | English, Chinese | 4 s minimum, uses one 12 s clip | CC BY-NC weights |
| F5-TTS Québec | `pip install -e ".[f5tts]"` | French, Québec accent | 4 s minimum, uses one 12 s clip | CC BY-NC weights |

F5-TTS Québec is a community checkpoint,
[tontate/f5-tts-quebec-french-finetune](https://huggingface.co/tontate/f5-tts-quebec-french-finetune):
the older `F5TTS_Base` architecture, trained further on 12 h of Common Voice clips whose speakers
gave their accent as Québécois or Canadian. It runs on the same `f5-tts` library as F5-TTS v1.
Its repository also holds over 16 GB of training checkpoints and data, so
`services/engines/f5TtsQuebecEngine.py` downloads only `model_quebec_v1.safetensors` and
`vocab.txt`, from a pinned commit.

Or from the app: **Choose Model > Install Model** closes the app and opens a PowerShell window
that waits for it to exit, runs the model's `installCommand` (from its `EngineInfo`) with the
app's own interpreter (`python -m pip`), then starts the app again. The app has to be closed
because it loads PyTorch at startup to detect the GPU, and Windows will not let pip replace a DLL
that a running program has loaded. See `services/engines/installService.py`. PyTorch goes first,
with **Install PyTorch** on the same tab or by hand: a model installed without it brings a
CPU-only PyTorch, so Install Model waits for it.

All four models share one environment, installed in the order they are listed. That order was
tested from a fresh environment: PyTorch, then the app's own install commands for Chatterbox,
XTTS-v2 and F5-TTS, after which all four learned a voice and spoke, and Whisper heard the right
words. `engineRegistry.allEngines()` is that order, and `engineRegistry.installFirst()` names the
model still to install before another: Choose Model greys that other model in the list and
disables its Install Model until then. A model with the same install command, F5-TTS Québec after
v1, does not wait for it. Each command names exact versions (`chatterbox-tts==0.1.7`,
`coqui-tts==0.28.0`, `f5-tts==1.2.0`), so a later install gets the combination that was tested
rather than whatever is newest; their own dependencies are not pinned.

Chatterbox pins `transformers==5.2.0` and XTTS-v2 needs 5.18-5.20, but Chatterbox runs on 5.20
(tried: it learns a voice and speaks). So its `installCommand` has two steps,
`pip install chatterbox-tts==0.1.7; pip install "transformers>=5.18,<5.21"`: `installService` runs
the steps between `; ` in turn and stops at the first that fails, and PowerShell runs the text as
shown. Its pins of `safetensors==0.5.3` and `gradio==6.8.0` are as loose in practice, and F5-TTS
asks for gradio 6.15 or later but uses it only for its own web demo. So pip ends these installs
with red conflict lines that do not matter. Each model downloads its weights (1.4 to 3 GB) the
first time it is used.
Each `EngineInfo.downloads` lists those files, and `services/engines/modelCache.py` looks for them
in the hub cache, so the loading message and the Choose Model status mention the download only while
one is still to come.

The `xtts` extra pins three things `coqui-tts` 0.28 gets wrong on its own: it will not import
without `torchcodec` (PyTorch 2.9+), it imports `six` without declaring it, and speaking crashes
with `transformers` 5.21 or later. A `transformers` older than 5.18 is flagged too: installing
`chatterbox-tts` by itself brings 5.2.0, and pip allows it because `coqui-tts` accepts anything
from 4.57. If any of
those drift, the Choose Model and Train Voice tabs say so before anything runs, and Choose Model
offers **Install Model**, whose command puts `transformers` back in range.

"Training" here means the model computes a profile of your voice from your recordings
(speaker embedding and conditioning), and the profile is saved so later speech does not need to
redo it. Full fine-tuning of the model weights is not part of this app yet. Measured with XTTS-v2
on an NVIDIA TITAN RTX, from 31 seconds of speech:

| Step | Time |
|------|------|
| Load the model (once per session; the first run also downloads 1.8 GB) | 22 s |
| Learn the voice | 0.5 s |
| Speak 6.6 s of English / 18.3 s split into two parts | 3.5 s / 11.1 s |

## Daily workflow

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
voice-cloning-work-bench
```

Or without the script entry point:

```powershell
python -m voiceCloningWorkBench.main
```

Or just double-click **`runApp.cmd`** in the project folder (needs the one-time setup done first).

## Where things are kept

What the app makes, and the AI models it downloads, live in `Documents\Voice Cloning Workbench\`,
one folder each. **Options > File Locations** moves any of them elsewhere (`ui/foldersMenu.py`,
`services/folderService.py`), and its **Open App Folder** shows that folder in File Explorer:

| Folder | Contents |
|--------|----------|
| `Original Voices\` | The user's takes of their own voice, as 24 kHz mono WAV files: what the cloned voices are trained from |
| `Cloned Voices\<name>\` | One folder per trained voice: `profile.json`, the joined reference audio, and the model's voice profile |
| `Generated Samples\` | Everything the Test Voice tab has spoken, each WAV carrying its text, voice and description |
| `Favorite Samples\` | The samples the user keeps, with Save As on the Test Voice tab |
| `Models\` | The models' downloads: a Hugging Face hub cache, which the app points `HF_HUB_CACHE` at |

Each choice is saved under `[folders]` in `settings.ini` and applies at the next start. A move the
user asks for is saved under `[folderMoves]` and carried out at that start, before the window
opens, on a thread behind a progress box (`ui/dialogs/folderMoveDialog.py`). Nothing has a file
open then: a loaded model keeps its files locked on Windows, and `huggingface_hub` reads
`HF_HUB_CACHE` only once, when it is first imported. A move never overwrites anything; whatever
clashes stays behind and is reported. The first start after this change also moves the old
`%APPDATA%\Voice Cloning Workbench\workspace\` folders, if they hold anything.

Settings and logs stay in `%APPDATA%\Voice Cloning Workbench\`:

| File | Contents |
|------|----------|
| `settings.ini` | Your choices: model, device, record length, licence agreements, interface language, theme, folders, and the window's last position and size |
| `voiceCloningWorkbench.log` | The app's log; failures point here |
| `console.log` | Output from the model libraries when started with `runApp.cmd` |

## Tests and lint

```powershell
pytest
ruff check src tests
```

The tests use a fake voice model and fake hardware, so they need neither PyTorch nor a GPU.

## App icon

The icon is the app in one picture: a studio microphone, the voice you record, beside a
waveform played once in white and then again, the same shape, in gold: the copy the model learns
to speak. It sits on a raspberry tile, so it is not mistaken for the group's indigo or violet
apps, the orange Image Search Workbench or the teal File Rename Processing Workbench. It is drawn
in code, the way Image Search Workbench's is: `tools/makeIcons.py` paints it separately at each
size from 16 to 256 px - small sizes keep the microphone and one bar of each colour, drop the
grille and the shadow, and put their lines on whole pixels rather than shrinking them to a
blur - and packs them into `src/voiceCloningWorkBench/resources/voiceCloningWorkBench.ico`,
with a 1024 px PNG beside it.

Startup (`main.setAppIdentity`) sets it on every window and gives the app its own Windows taskbar
ID, `Charette-AI-Group.VoiceCloningWorkbench`, so a window started by `pythonw.exe` (as
`runApp.cmd` does) is not filed under Python with Python's icon. To redraw it after changing the
design:

```powershell
.venv\Scripts\python.exe tools/makeIcons.py
```

A test fails if the drawing was changed and the icon not redrawn.

## Splash screen

`ui/splashScreen.py` puts up a frameless window drawn in code (the icon on its raspberry, the
name, the tagline, the version, and a line saying what is loading) while the main window is
imported and built. That takes about 0.7 seconds, and two to three times as long from a cold
disk, the first time after Windows starts. It is Image Search Workbench's design: its own window
rather than `QSplashScreen`, which was slow to appear, and `main.py` imports `MainWindow` only
once the splash is up, since that import is most of a cold start. A test fails if anything
`main.py` imports at the top brings the window in early.

The splash stays on top, so it steps aside for a box that opens before the window: folders being
moved, or a folder that cannot be used. Set `VOICE_CLONING_WORKBENCH_NO_SPLASH=1` to start
without it.

## Website

The website, <https://charette-ai-group.github.io/voiceCloningWorkbench/>, is `docs/index.html`
and `docs/style.css`: one self-contained page with no frameworks and nothing fetched from
elsewhere, built on the stylesheet of the sibling CloakClip and FRWB sites with this app's
raspberry as the accent. GitHub Pages publishes it from `main`, folder `/docs`; `docs/.nojekyll`
serves the files as they are, so `docs/manual/` stays plain Markdown (the site links to its
French copy on GitHub). Preview it with `python -m http.server 8732 --directory docs`.

Its pictures in `docs/img/` are the real window, never mock-ups. `tools/makeSiteImages.py`
drives the app with demo takes, voices and samples in a scratch folder, a stand-in microphone
and graphics card, and the same calls the recorder and the voice jobs make, so nothing is
recorded, trained or played and nothing of yours is read or written. Run it again after a
change to how a tab looks:

```powershell
.venv\Scripts\python.exe tools/makeSiteImages.py
```

The version on the page (hero, download, footer) is typed in: change it with each release.
**Help > App Website** opens the page in the browser; its address is `siteUrl` in `appConfig.py`.
The page has a manual section of its own, in English, for people who have not installed the app
yet, so a change to `docs/manual/` may belong there too.

## Releases and the packaged app

`.github/workflows/build.yml` runs the tests and builds the packaged app on every push; the
installer and the portable zip are under the run's **Artifacts**. Pushing a version tag also
publishes them as a GitHub Release, with the tag's message as the release notes:

```powershell
git tag -a v0.9.0 -m "What changed"
git push origin v0.9.0
```

The tag must match `appConfig.appVersion` (and `pyproject.toml`), or the workflow stops before
building.

The packaged app is not frozen with PyInstaller, as Active Control Beam & Plate is: this app
installs PyTorch and the voice models while it runs, through its own Python and pip, and a frozen
app has no Python to run pip with. `tools/buildBundle.py` builds a folder instead:

- `python\`: a copy of the Python 3.14 that runs the build, with pip, PySide6 and the app
  installed into it. The parts of Qt the app never loads (WebEngine, QML, 3D, Qt's tools and
  most translations) are left out, which takes it from 740 MB to about 165 MB.
- `VoiceCloningWorkbench.exe`: a small launcher (`tools/launcher/launcher.cs`, compiled with the C#
  compiler that ships with Windows) that carries the icon and the version, starts
  `python\pythonw.exe -m voiceCloningWorkBench.main`, and shuts that Python off from the user's
  own Python setup (`PYTHONNOUSERSITE`, no `PYTHONHOME` or `PYTHONPATH`).
- `docs\manual\`: the manuals, which `appConfig.findAppRoot` finds beside the Python when there
  is no checkout around the package.

The build then checks that the expected files landed, reads the launcher's version stamp back,
and runs `VoiceCloningWorkbench.exe --selftest`, which builds the window offscreen against
scratch folders and checks the resources, the manuals, Qt Multimedia, and that the app's Python
has pip and no user site folder (`src/voiceCloningWorkBench/selftest.py`).
`tools/buildInstaller.py` compiles `installer/voiceCloningWorkbench.iss` with Inno Setup 6 into a
per-user installer: under `LOCALAPPDATA\Programs` the folder belongs to the user, so pip can write
to it later. An upgrade replaces the app, Qt and pip but keeps PyTorch and the models installed
since; uninstalling removes them too, but never the recordings, voices or downloads in Documents.

To build both locally (Inno Setup: `winget install JRSoftware.InnoSetup`):

```powershell
.venv\Scripts\python.exe tools\buildBundle.py
.venv\Scripts\python.exe tools\buildInstaller.py
```

## Translations

Every piece of text a user can see goes through `tr()` from `services/translationService.py`;
the English in the code is the key. The French is in
`src/voiceCloningWorkBench/resources/translations/fr.json`, and the reading passage in
`resources/readingScript.fr.txt`. Text defined at module level, before the language is set, is
marked with `trNoop()` instead and passed through `tr()` where it is shown.

`tests/testServices/testTranslationCatalogue.py` reads the source and fails when a `tr()` string
has no French, when the French drops or renames a `{placeholder}`, when `fr.json` holds text
the code no longer uses, or when a label, button or message is given English that bypasses
`tr()`. So after changing any text: run `pytest`, then add or update the lines it names in
`fr.json`. Log messages stay in English.

Qt's own text (Yes and No on message boxes, the copy and paste menu) comes from the French
translations that ship with PySide6.

The user manual is in `docs/manual/` and its French copy in `docs/manual/fr/`, page for page.
When you change an English page, change its French page too:
`tests/testServices/testManualTranslation.py` fails when the two differ in sections, steps or
table rows, when the French names a button differently from `fr.json`, or when a link is broken.

**Help > User Manual** shows the manual in the interface language in a window of the app's own,
`ui/dialogs/manualViewer.py`, drawn from the Markdown on this disk: no browser, no internet. It
follows Image Search Workbench's, and adds **Back** and **Contents**, since this manual is several
pages. Links between pages open in it, at a heading when they name one the way GitHub does
(`#setting-the-volume`; `services/manualService.py`), and links to anywhere else open in the
browser. The website's address (`manualUrl` in `appConfig.py`) is given only if the copy on disk
cannot be read.

Text starts at `appConfig.manualTextSize` (13 pt, against the app's 9 pt). **Smaller Text** and
**Larger Text** (Ctrl+- and Ctrl++, or Ctrl and the wheel) change it by a point within
`manualTextSizeRange`, keeping the paragraph at the top of the view there, and
`services/manualTextSize.py` remembers it under `manual/textSize`. Qt gives links the theme's
colour when a page is loaded, so a change of theme loads the page again.

## Structure

| Layer | Folder | Purpose |
|-------|--------|---------|
| Entry | `src/voiceCloningWorkBench/main.py` | Logging, `QApplication`, the app's icon and taskbar ID, main window; `--selftest` runs `selftest.py` |
| Config | `src/voiceCloningWorkBench/appConfig.py` | Paths, recording format, defaults, install commands |
| Resources | `src/voiceCloningWorkBench/resources/` | Reading passages, `translations/fr.json`, and the app icon (`.ico`, `.png`) drawn by `tools/makeIcons.py` |
| UI | `src/voiceCloningWorkBench/ui/` | Widgets and dialogs only; `splashScreen` covers the start |
| UI: workbench | `ui/workbench/` | The four tabs: `recordView`, `modelView`, `trainView`, `speakView`; `levelPanel` is the Record tab's volume, Check Level and meter; `samplesPanel` is the Test Voice tab's list of samples; `torchBanner` is Choose Model's banner while PyTorch is missing |
| Services | `src/voiceCloningWorkBench/services/` | Business logic (no Qt widgets); settings, theme, window position, interface language and restart at the top level |
| Services: recording | `services/recording/` | Microphone capture (recording, or listening only to check the level), the recording volume, playback, WAV helpers, the takes folder; `inputLevel` is the meter's arithmetic |
| Services: hardware | `services/hardware/` | CPU/GPU detection (PyTorch, then `nvidia-smi`), on a worker thread |
| Services: engines | `services/engines/` | One adapter per AI model behind `VoiceEngine`; `engineRegistry` lists them; `installService` installs one in a terminal window |
| Services: cloning | `services/cloning/` | Training and speaking (`voiceCloningService`), the voice library, saved choices, and the job thread |
| Services: samples | `services/samples/` | The spoken samples: `sampleFile` keeps each one's text, voice and description inside its WAV (a `vcwb` JSON chunk for the app, standard INFO tags for File Explorer); `sampleLibraryService` lists, describes and deletes them |
| Models | `src/voiceCloningWorkBench/models/` | Plain dataclasses: recordings, engine info, hardware, voice profiles, spoken samples |
| Tools | `tools/`, `installer/` | The icon, the packaged app and its launcher, the installer, and the website's pictures; see above |

Training and speaking run on one long-lived `QThread` (`voiceJobWorker.py`) that keeps the loaded
model between jobs, so the window never freezes and a model loads once. To add a model, write a
`VoiceEngine` subclass in `services/engines/` and add it to `engineRegistry.allEngines()`.

See `AGENTS.md` for architecture and naming conventions (for you and AI agents).

## Licence

The app is under the [MIT License](LICENSE), © 2026 Charette AI Group, LLC. That covers this
repository's code, not the voice models the app downloads: each has its own licence, given in the
table under [Voice models](#voice-models), and Coqui XTTS-v2 (CPML) and both F5-TTS models
(CC BY-NC) are for non-commercial use only. The packaged app also carries Python and Qt (through
PySide6), under their own licences, in its `python\` folder; its copy of this licence is
`LICENSE.txt`, beside `VoiceCloningWorkbench.exe`.

---
*Created from the Qt App Template.*
