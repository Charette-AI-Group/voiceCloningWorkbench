"""Coqui XTTS-v2, through the maintained coqui-tts package."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines.voiceEngine import (
    VoiceEngine,
    installedVersion,
    splitIntoChunks,
)
from voiceCloningWorkBench.services.translationService import tr, trNoop

modelName = "tts_models/multilingual/multi-dataset/xtts_v2"
# coqui-tts 0.28 was released against transformers 5.18-5.20. Later releases
# renamed the generation cache argument, and speaking crashes on the first word.
# Older ones arrive when Chatterbox is installed, which pins 5.2.0; coqui-tts
# itself accepts anything from 4.57, so pip lets that happen with a warning.
transformersRange = ">=5.18,<5.21"
firstSupportedTransformers = (5, 18)
firstBrokenTransformers = (5, 21)
supportedTransformers = ("5.18", "5.20")
outputSampleRate = 24000
# The rate XTTS computes speaker conditioning at.
conditioningSampleRate = 22050
maxSecondsPerTake = 60
conditioningFileName = "xttsConditioning.pt"

xttsInfo = EngineInfo(
    engineId="xtts-v2",
    displayName="Coqui XTTS-v2",
    summary=trNoop(
        "Clones a voice from as little as 6 seconds and speaks 17 languages. Every "
        "selected take contributes to the voice, so several minutes of varied speech "
        "give the most faithful result."
    ),
    languages=(
        ("en", trNoop("English")),
        ("fr", trNoop("French")),
        ("es", trNoop("Spanish")),
        ("de", trNoop("German")),
        ("it", trNoop("Italian")),
        ("pt", trNoop("Portuguese")),
        ("pl", trNoop("Polish")),
        ("tr", trNoop("Turkish")),
        ("ru", trNoop("Russian")),
        ("nl", trNoop("Dutch")),
        ("cs", trNoop("Czech")),
        ("ar", trNoop("Arabic")),
        ("zh-cn", trNoop("Chinese")),
        ("hu", trNoop("Hungarian")),
        ("ko", trNoop("Korean")),
        ("ja", trNoop("Japanese")),
        ("hi", trNoop("Hindi")),
    ),
    defaultLanguage="en",
    minSeconds=6,
    recommendedSeconds=60,
    referenceNote=trNoop("Uses up to 60 seconds of each selected take."),
    licenseName=trNoop("Coqui Public Model License (non-commercial use only)"),
    licenseUrl="https://coqui.ai/cpml",
    requiresLicenseAgreement=True,
    # coqui-tts will not even import without torchcodec on PyTorch 2.9 and
    # later, although this adapter never asks it to decode anything; and
    # 0.28 imports six without declaring it.
    modules=("torch", "torchcodec", "six", "TTS"),
    # Exact versions: the ones tested together with the other models (README).
    installCommand=f'pip install "coqui-tts[codec]==0.28.0" six "transformers{transformersRange}"',
    downloadNote=trNoop("The model is about 1.9 GB and downloads on first use."),
    downloads=tuple(
        ModelFile("tts-hub/XTTS-v2", name)
        for name in ("model.pth", "config.json", "vocab.json", "speakers_xtts.pth", "mel_stats.pth")
    ),
)


def loadTake(path: Path) -> Any:
    """A take as a mono float tensor of shape (1, samples) at the conditioning rate."""
    import soundfile
    import torch
    import torchaudio

    data, rate = soundfile.read(str(path), dtype="float32", always_2d=True)
    audio = torch.from_numpy(data.T.copy()).mean(dim=0, keepdim=True)
    if rate != conditioningSampleRate:
        audio = torchaudio.functional.resample(audio, rate, conditioningSampleRate)
    return audio.clamp(-1.0, 1.0)


class XttsEngine(VoiceEngine):
    info = xttsInfo

    def __init__(self) -> None:
        super().__init__()
        self.model: Any = None

    def loadModel(self, device: str, context: JobContext) -> None:
        # coqui-tts asks for the licence on the console, which a windowed app
        # does not have. The cloning service only gets here once the user has
        # ticked the agreement on the Model tab.
        os.environ["COQUI_TOS_AGREED"] = "1"
        from TTS.api import TTS

        tts = TTS(modelName, progress_bar=False).to(device)
        self.model = tts.synthesizer.tts_model

    def releaseModel(self) -> None:
        self.model = None

    def setupProblem(self) -> str | None:
        """A transformers outside 5.18-5.20, which Install Model puts back in range."""
        version = installedVersion("transformers")
        if version is None or firstSupportedTransformers <= version < firstBrokenTransformers:
            return None
        if version >= firstBrokenTransformers:
            problem = tr(
                "{model} cannot speak with transformers {version}, which changed something "
                "it relies on."
            )
        else:
            problem = tr(
                "{model} is set up for transformers {lowest} to {highest}, but this "
                "environment has {version}, probably because installing another model "
                "replaced it."
            )
        repair = tr(
            "Press Install Model on the Choose Model tab to put the right version back. Or "
            "run this in a terminal, in the project folder with the environment activated, "
            "then restart the app:\n\n{command}"
        )
        lowest, highest = supportedTransformers
        return "\n\n".join([problem, repair]).format(
            model=self.info.displayName,
            version=".".join(str(number) for number in version),
            lowest=lowest,
            highest=highest,
            command=f'pip install "transformers{transformersRange}"',
        )

    def buildVoice(
        self,
        takes: list[Path],
        reference: Path,
        profileDir: Path,
        language: str,
        context: JobContext,
    ) -> dict[str, str]:
        import torch

        context.report(tr("Learning your voice from each take..."))
        # What Xtts.get_conditioning_latents does, minus its file loading:
        # that goes through torchaudio.load, which since torchaudio 2.9 needs
        # torchcodec and FFmpeg's DLLs just to read a WAV. The settings are the
        # ones the XTTS authors use in their own demo for longer samples.
        rate = conditioningSampleRate
        with torch.inference_mode():
            audios = [
                loadTake(path)[:, : rate * maxSecondsPerTake].to(self.model.device)
                for path in takes
            ]
            speakerEmbedding = torch.stack(
                [self.model.get_speaker_embedding(audio, rate) for audio in audios]
            ).mean(dim=0)
            gptCondLatent = self.model.get_gpt_cond_latents(
                torch.cat(audios, dim=-1), rate, length=30, chunk_length=4
            )
        torch.save(
            {
                "gptCondLatent": gptCondLatent.cpu(),
                "speakerEmbedding": speakerEmbedding.cpu(),
            },
            profileDir / conditioningFileName,
        )
        return {"conditioningFile": conditioningFileName}

    def synthesize(
        self,
        profile: VoiceProfile,
        text: str,
        language: str,
        outputPath: Path,
        context: JobContext,
    ) -> None:
        import numpy
        import soundfile
        import torch

        conditioning = torch.load(
            profile.folder / profile.engineData["conditioningFile"],
            map_location="cpu",
            weights_only=True,
        )
        # Split here rather than with enable_text_splitting, which needs spaCy
        # and its language models just to find the ends of sentences.
        limit = self.model.tokenizer.char_limits.get(language.split("-")[0], 250)
        chunks = splitIntoChunks(text, limit)
        pieces = []
        for index, chunk in enumerate(chunks, start=1):
            context.checkCancelled()
            percent = (index - 1) * 100 // len(chunks)
            context.report(
                tr("Speaking part {index} of {count}...").format(index=index, count=len(chunks)),
                percent,
            )
            result = self.model.inference(
                chunk,
                language,
                conditioning["gptCondLatent"],
                conditioning["speakerEmbedding"],
            )
            pieces.append(result["wav"])
        soundfile.write(str(outputPath), numpy.concatenate(pieces), outputSampleRate)
