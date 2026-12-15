# Choose a model

Tab **2. Choose Model**.

## Voice Model

The list on the left shows each model and whether it is installed. Select one to see the languages
it speaks, how much recording it needs, its licence, and the command that installs it.

| Model | Strengths | Licence |
|-------|-----------|---------|
| **Coqui XTTS-v2** | 17 languages; learns from all your takes | Non-commercial use only. Tick **I Agree To This Model's License** before it can download. |
| **Chatterbox Multilingual** | 23 languages; expressive | MIT. Everything it says carries an inaudible watermark marking it as AI-generated. |
| **F5-TTS v1** | Very natural English and Chinese | Non-commercial use only. Also downloads Whisper to transcribe your clip. |

Your choice is remembered next time.

## Installing a model

A model that is not installed yet shows an **Install Model** button, with the command it runs
written under it. Press it, and the app asks first, then closes. A terminal window runs the
command, in the app's own Python environment; the download can take several minutes. When it is
over, the window says whether the install worked, and the app starts again by itself. Press Enter
to close the window.

The app closes because Windows does not let an install replace files that a running program is
using. If PyTorch is missing, the button is greyed out: install PyTorch first (see
[Getting started](getting-started.md)), because a model installed without it brings a PyTorch that
cannot use the GPU.

The button also appears when a model is installed but not usable yet, for example when another
install changed a library it relies on. Installing it again puts back what it needs.

## Hardware For Training And Speaking

The app finds your processor and any NVIDIA graphics card, and lists them under
**Run The Model On**. The GPU is chosen automatically when it can be used; choose the CPU to keep
the graphics card free for something else.

A GPU shown greyed out with *(needs PyTorch with CUDA)* is there, but PyTorch was installed without
support for it. The note under the list gives the command that fixes it. Press **Detect Again**
after reinstalling and restarting.

The choice applies to both training and speaking.
