"""Resemble AI Chatterbox, multilingual edition."""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from typing import Any

from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines.installService import stepSeparator
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine, splitIntoChunks
from voiceCloningWorkBench.services.engines.xttsEngine import transformersRange
from voiceCloningWorkBench.services.translationService import tr, trNoop

conditionalsFileName = "chatterboxConditionals.pt"

chatterboxInfo = EngineInfo(
    engineId="chatterbox-multilingual",
    displayName="Chatterbox Multilingual (Resemble AI)",
    summary=trNoop(
        "Natural, expressive speech in 23 languages from a 10-second sample. Openly "
        "licensed. Everything it says carries an inaudible watermark marking it as "
        "AI-generated."
    ),
    languages=(
        ("en", trNoop("English")),
        ("fr", trNoop("French")),
        ("es", trNoop("Spanish")),
        ("de", trNoop("German")),
        ("it", trNoop("Italian")),
        ("pt", trNoop("Portuguese")),
        ("nl", trNoop("Dutch")),
        ("da", trNoop("Danish")),
        ("sv", trNoop("Swedish")),
        ("no", trNoop("Norwegian")),
        ("fi", trNoop("Finnish")),
        ("pl", trNoop("Polish")),
        ("ru", trNoop("Russian")),
        ("el", trNoop("Greek")),
        ("tr", trNoop("Turkish")),
        ("ar", trNoop("Arabic")),
        ("he", trNoop("Hebrew")),
        ("hi", trNoop("Hindi")),
        ("ms", trNoop("Malay")),
        ("sw", trNoop("Swahili")),
        ("zh", trNoop("Chinese")),
        ("ja", trNoop("Japanese")),
        ("ko", trNoop("Korean")),
    ),
    defaultLanguage="en",
    minSeconds=5,
    recommendedSeconds=15,
    referenceNote=trNoop(
        "Uses only the first 10 seconds of speech, so put your clearest take first."
    ),
    licenseName="MIT",
    licenseUrl="https://github.com/resemble-ai/chatterbox/blob/master/LICENSE",
    requiresLicenseAgreement=False,
    modules=("torch", "chatterbox"),
    # chatterbox-tts pins transformers 5.2.0, which XTTS-v2 cannot use, but runs on
    # XTTS-v2's 5.18-5.20 (tried on 5.20.2: it learns a voice and speaks). So the
    # install puts that range back, and the two share one environment whichever is
    # installed first. Its pins of safetensors 0.5.3 and gradio 6.8.0 are as strict
    # for no reason: it runs on what transformers brings, and never imports gradio.
    installCommand=(
        "pip install chatterbox-tts==0.1.7"
        + stepSeparator
        + f'pip install "transformers{transformersRange}"'
    ),
    downloadNote=trNoop("The model is about 3 GB and downloads on first use."),
    installNote=trNoop(
        "Its install also puts back the version of the transformers library that Coqui "
        "XTTS-v2 needs: Chatterbox asks for an older one but works with it. pip then lists "
        "version conflicts in red; they can be ignored."
    ),
    downloads=tuple(
        ModelFile("ResembleAI/chatterbox", name)
        for name in (
            "t3_mtl23ls_v2.safetensors",
            "s3gen.pt",
            "ve.pt",
            "conds.pt",
            "grapheme_mtl_merged_expanded_v1.json",
            "Cangjie5_TC.json",
        )
    ),
)


# What the kernels package says when the transformers Chatterbox pins (5.2.0)
# asks it for a GPU kernel the way kernels used to allow. transformers uses
# kernels only if it is installed, and nothing in this app needs it.
kernelsClash = "Either a revision or a version must be specified."


def kernelsProblem() -> str:
    """Why Chatterbox cannot start beside a newer kernels package, and the fix."""
    return tr(
        "Chatterbox could not start: the kernels package installed here ({kernels}) is "
        "too new for transformers {transformers}, the version Chatterbox needs. Nothing "
        "in this app uses kernels. To remove it, run this in a terminal, in the project "
        "folder with the environment activated, then restart the app:\n\n{command}"
    ).format(
        kernels=distributionVersion("kernels"),
        transformers=distributionVersion("transformers"),
        command="pip uninstall kernels",
    )


def distributionVersion(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "?"


class ChatterboxEngine(VoiceEngine):
    info = chatterboxInfo

    def __init__(self) -> None:
        super().__init__()
        self.model: Any = None

    def loadModel(self, device: str, context: JobContext) -> None:
        try:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        except ValueError as exc:
            if kernelsClash not in str(exc):
                raise
            raise RuntimeError(kernelsProblem()) from exc

        self.model = ChatterboxMultilingualTTS.from_pretrained(device=device)

    def releaseModel(self) -> None:
        self.model = None

    def buildVoice(
        self,
        takes: list[Path],
        reference: Path,
        profileDir: Path,
        language: str,
        context: JobContext,
    ) -> dict[str, str]:
        context.report(tr("Learning your voice from the first 10 seconds of speech..."))
        self.model.prepare_conditionals(str(reference))
        self.model.conds.save(profileDir / conditionalsFileName)
        return {"conditionalsFile": conditionalsFileName}

    def synthesize(
        self,
        profile: VoiceProfile,
        text: str,
        language: str,
        outputPath: Path,
        context: JobContext,
    ) -> None:
        import soundfile
        import torch
        from chatterbox.mtl_tts import Conditionals

        self.model.conds = Conditionals.load(
            profile.folder / profile.engineData["conditionalsFile"],
            map_location="cpu",
        ).to(self.device)
        chunks = splitIntoChunks(text)
        pieces = []
        for index, chunk in enumerate(chunks, start=1):
            context.checkCancelled()
            percent = (index - 1) * 100 // len(chunks)
            context.report(
                tr("Speaking part {index} of {count}...").format(index=index, count=len(chunks)),
                percent,
            )
            pieces.append(self.model.generate(chunk, language_id=language))
        audio = torch.cat(pieces, dim=-1).squeeze(0).numpy()
        soundfile.write(str(outputPath), audio, self.model.sr)
