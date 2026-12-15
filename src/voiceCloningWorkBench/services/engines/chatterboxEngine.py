"""Resemble AI Chatterbox, multilingual edition."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine, splitIntoChunks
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
    installCommand="pip install chatterbox-tts",
    downloadNote=trNoop("The model is about 3 GB and downloads on first use."),
    # It pins transformers 5.2.0 (XTTS-v2 is installed with 5.18-5.20) and
    # gradio 6.8.0 (F5-TTS needs 6.15 or later).
    installNote=trNoop(
        "Chatterbox needs other versions of two libraries than Coqui XTTS-v2 "
        "(transformers) and F5-TTS (gradio) do, so install it only in an environment "
        "that has neither of them."
    ),
)


class ChatterboxEngine(VoiceEngine):
    info = chatterboxInfo

    def __init__(self) -> None:
        super().__init__()
        self.model: Any = None

    def loadModel(self, device: str, context: JobContext) -> None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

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
