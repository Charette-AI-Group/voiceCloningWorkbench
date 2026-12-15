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

## Hardware For Training And Speaking

The app finds your processor and any NVIDIA graphics card, and lists them under
**Run The Model On**. The GPU is chosen automatically when it can be used; choose the CPU to keep
the graphics card free for something else.

A GPU shown greyed out with *(needs PyTorch with CUDA)* is there, but PyTorch was installed without
support for it. The note under the list gives the command that fixes it. Press **Detect Again**
after reinstalling and restarting.

The choice applies to both training and speaking.
