# Choose a model

Tab **2. Choose Model**.

## Voice Model

The list on the left shows each model and whether it is installed. Select one to see the languages
it speaks, how much recording it needs, its licence, and the command that installs it.

| Model | Strengths | Licence |
|-------|-----------|---------|
| **Chatterbox Multilingual** | 23 languages; expressive | MIT. Everything it says carries an inaudible watermark marking it as AI-generated. |
| **Coqui XTTS-v2** | 17 languages; learns from all your takes | Non-commercial use only. Tick **I Agree To This Model's License** before it can download. |
| **F5-TTS v1** | Very natural English and Chinese | Non-commercial use only. Also downloads Whisper to transcribe your clip. |
| **F5-TTS Québec** | French with a Québec accent | Non-commercial use only. Also downloads Whisper to transcribe your clip. |

**F5-TTS Québec** is F5-TTS trained further on 12 hours of Québécois French, so the voice it
clones speaks with a Québec accent. It speaks French only. Write numbers out in words
(*quatre-vingt-dix-sept*, not *97*): it says them more reliably. It was shared on Hugging Face by an
independent author, not by the makers of F5-TTS. It runs on the same library as **F5-TTS v1**, so
installing one installs both.

Your choice is remembered next time.

## Installing a model

A model that is not installed yet shows an **Install Model** button, with the command it runs
written under it. Press it, and the app asks first, then closes. A terminal window runs the
command, in the app's own Python environment; the download can take several minutes. When it is
over, the window says whether the install worked, and the app starts again by itself. Press Enter
to close the window.

The models install one after the other, in the order listed, which is the order they were tested
in together. A model whose turn has not come is grey in the list: select it, and its status names
the model to install first, and its **Install Model** button is unavailable. Installing that model
makes the next one available.

Before that last line, pip may print version conflicts in red, starting with *ERROR: pip's
dependency resolver*. They are known and harmless: the models work with the versions installed.
If one ever does not, its status on this tab says so and what to do.

A model's files download from the internet the first time you train or speak with it, and stay in
the `Models` folder. They do not download again: the status then reads *Installed and downloaded.*,
and loading the model takes seconds rather than minutes.

The app closes because Windows does not let an install replace files that a running program is
using. If PyTorch is missing, the button is greyed out, and **Install PyTorch** stands beside it:
install PyTorch first, because a model installed without it brings a PyTorch that cannot use the
GPU. Since that holds for every model, a banner across the top of the tab says it too, with the
same button, until PyTorch is installed.

The button also appears when a model is installed but not usable yet, for example when another
install changed a library it relies on. Installing it again puts back what it needs.

## Hardware For Training And Speaking

The app finds your processor and any NVIDIA graphics card, and lists them under
**Run The Model On**. The GPU is chosen automatically when it can be used; choose the CPU to keep
the graphics card free for something else.

A GPU shown greyed out with *(needs PyTorch with CUDA)* is there, but PyTorch was installed without
support for it, or not at all. Press **Install PyTorch**, below the list, or in the banner at the
top of the tab when PyTorch is missing altogether: it installs the version the GPU needs, in place
of any there, and the app starts again. The note under the list gives the command it
runs. **Detect Again** looks again without restarting, for example after a driver update.

The choice applies to both training and speaking.
