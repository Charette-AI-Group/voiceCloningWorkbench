"""F5-TTS trained further on Québécois French, so the voice it clones has that accent.

The checkpoint is a community one, shared on Hugging Face by an independent
author rather than by the makers of F5-TTS: 12 hours of Common Voice clips whose
speakers gave their accent as Québécois or Canadian. It runs on the same f5-tts
library as F5-TTS v1, but with the older F5TTS_Base architecture it was trained
from, so it is a model of its own here rather than a setting of that one.

Its repository also holds training checkpoints and the training set, over
16 GB in all. Only the two files speaking needs are downloaded, from a pinned
commit, so what loads is always the checkpoint this app was set up for.
"""

from __future__ import annotations

from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines.f5TtsEngine import (
    F5TtsEngine,
    f5TtsInfo,
    vocoderFiles,
    whisperFiles,
)
from voiceCloningWorkBench.services.translationService import trNoop

quebecRepo = "tontate/f5-tts-quebec-french-finetune"
quebecRevision = "c59b5de7008a03336c19caa75a126fb902c327f5"
# The weights alone (EMA), as safetensors, which cannot run code when loaded.
checkpointFile = "model_quebec_v1.safetensors"
vocabFile = "vocab.txt"
architecture = "F5TTS_Base"

f5TtsQuebecInfo = EngineInfo(
    engineId="f5-tts-quebec",
    displayName="F5-TTS Québec",
    summary=trNoop(
        "F5-TTS trained further on 12 hours of Québécois French, so the voice it clones "
        "speaks with a Québec accent. French only; write numbers out in words. Like "
        "F5-TTS v1, training also writes down what you said in the clip, using OpenAI "
        "Whisper. Shared on Hugging Face by an independent author, not by the makers "
        "of F5-TTS."
    ),
    languages=(("fr", trNoop("French")),),
    defaultLanguage="fr",
    minSeconds=f5TtsInfo.minSeconds,
    recommendedSeconds=f5TtsInfo.recommendedSeconds,
    referenceNote=f5TtsInfo.referenceNote,
    licenseName=f5TtsInfo.licenseName,
    licenseUrl=f"https://huggingface.co/{quebecRepo}",
    requiresLicenseAgreement=False,
    modules=f5TtsInfo.modules,
    installCommand=f5TtsInfo.installCommand,
    downloadNote=f5TtsInfo.downloadNote,
    installNote=trNoop(
        "It runs on the same library as F5-TTS v1, so installing one installs both."
    ),
    downloads=(
        ModelFile(quebecRepo, checkpointFile, quebecRevision),
        ModelFile(quebecRepo, vocabFile, quebecRevision),
        *vocoderFiles,
        *whisperFiles,
    ),
)


class F5TtsQuebecEngine(F5TtsEngine):
    info = f5TtsQuebecInfo

    def loadModel(self, device: str, context: JobContext) -> None:
        from f5_tts.api import F5TTS
        from huggingface_hub import hf_hub_download

        checkpoint = hf_hub_download(quebecRepo, checkpointFile, revision=quebecRevision)
        vocab = hf_hub_download(quebecRepo, vocabFile, revision=quebecRevision)
        self.model = F5TTS(
            model=architecture, ckpt_file=checkpoint, vocab_file=vocab, device=device
        )
