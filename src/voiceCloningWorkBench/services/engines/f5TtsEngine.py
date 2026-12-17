"""F5-TTS v1, which clones from a short clip and its transcript."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.translationService import tr, trNoop

referenceFileName = "f5Reference.wav"

# Both F5-TTS models also download the vocoder that turns their output into
# sound, and Whisper, which writes down what is said in the clip at training.
vocoderFiles = (
    ModelFile("charactr/vocos-mel-24khz", "config.yaml"),
    ModelFile("charactr/vocos-mel-24khz", "pytorch_model.bin"),
)
whisperFiles = (
    ModelFile("openai/whisper-large-v3-turbo", "config.json"),
    ModelFile("openai/whisper-large-v3-turbo", "model.safetensors"),
)

f5TtsInfo = EngineInfo(
    engineId="f5-tts",
    displayName="F5-TTS v1",
    summary=trNoop(
        "Very natural English and Chinese from a 12-second clip. Training also writes "
        "down what you said in the clip, using OpenAI Whisper, because the model "
        "needs the words as well as the sound."
    ),
    languages=(("en", trNoop("English")), ("zh", trNoop("Chinese"))),
    defaultLanguage="en",
    minSeconds=4,
    recommendedSeconds=12,
    referenceNote=trNoop("Uses one clip of up to 12 seconds, cut at a pause, plus its transcript."),
    licenseName=trNoop("CC BY-NC 4.0 model weights (non-commercial use only)"),
    licenseUrl="https://huggingface.co/SWivid/F5-TTS",
    requiresLicenseAgreement=False,
    modules=("torch", "f5_tts"),
    installCommand="pip install f5-tts==1.2.0",
    downloadNote=trNoop(
        "The model is about 1.4 GB, plus 1.6 GB for Whisper, and downloads on first use."
    ),
    downloads=(
        ModelFile("SWivid/F5-TTS", "F5TTS_v1_Base/model_1250000.safetensors"),
        *vocoderFiles,
        *whisperFiles,
    ),
)


class SoundfileTorchaudio:
    """torchaudio as F5-TTS's inference code sees it, but load() reads with soundfile.

    torchaudio 2.9 and later leaves load() to torchcodec, which needs FFmpeg's DLLs
    installed in Windows. Without them F5-TTS could not read its own reference
    clip, and speaking failed. The clip is a WAV file, which soundfile reads by
    itself. Everything else, such as Resample, is torchaudio's own.
    """

    def __init__(self, torchaudio: Any) -> None:
        self.torchaudio = torchaudio

    def __getattr__(self, name: str) -> Any:
        return getattr(self.torchaudio, name)

    @staticmethod
    def load(uri: Any, *args: Any, **kwargs: Any) -> tuple[Any, int]:
        """Like torchaudio.load: float samples shaped (channels, frames), and the rate."""
        import soundfile
        import torch

        data, rate = soundfile.read(str(uri), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), rate


def readClipsWithoutFfmpeg() -> None:
    """Point F5-TTS's inference code at SoundfileTorchaudio. Safe to call again."""
    from f5_tts.infer import utils_infer

    if not isinstance(utils_infer.torchaudio, SoundfileTorchaudio):
        utils_infer.torchaudio = SoundfileTorchaudio(utils_infer.torchaudio)


class F5TtsEngine(VoiceEngine):
    info = f5TtsInfo

    def __init__(self) -> None:
        super().__init__()
        self.model: Any = None

    def loadModel(self, device: str, context: JobContext) -> None:
        from f5_tts.api import F5TTS

        self.model = F5TTS(model="F5TTS_v1_Base", device=device)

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
        from f5_tts.infer.utils_infer import preprocess_ref_audio_text

        context.report(tr("Choosing a clip of up to 12 seconds and transcribing it..."))
        clipPath, transcript = preprocess_ref_audio_text(
            str(reference), "", show_info=context.report
        )
        shutil.copyfile(clipPath, profileDir / referenceFileName)
        context.report(tr("Heard: {words}").format(words=transcript.strip()))
        return {"referenceFile": referenceFileName, "referenceText": transcript}

    def synthesize(
        self,
        profile: VoiceProfile,
        text: str,
        language: str,
        outputPath: Path,
        context: JobContext,
    ) -> None:
        readClipsWithoutFfmpeg()
        context.report(tr("Speaking..."))
        self.model.infer(
            ref_file=str(profile.folder / profile.engineData["referenceFile"]),
            ref_text=profile.engineData["referenceText"],
            gen_text=text,
            show_info=context.report,
            file_wave=str(outputPath),
        )
