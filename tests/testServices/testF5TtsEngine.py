"""Tests for the F5-TTS adapter that need no model download."""

from __future__ import annotations

import pytest

from voiceCloningWorkBench.services.engines.f5TtsEngine import (
    SoundfileTorchaudio,
    readClipsWithoutFfmpeg,
)

torch = pytest.importorskip("torch")
soundfile = pytest.importorskip("soundfile")
numpy = pytest.importorskip("numpy")


def testAClipIsReadAsTorchaudioWouldReadIt(tmp_path) -> None:
    samples = numpy.array([[0.0, 0.5], [0.25, -0.5], [-1.0, 0.75]], dtype="float32")
    path = tmp_path / "clip.wav"
    soundfile.write(str(path), samples, 24000, subtype="FLOAT")

    audio, rate = SoundfileTorchaudio.load(path)

    assert rate == 24000
    assert audio.dtype == torch.float32
    assert audio.shape == (2, 3)  # (channels, frames), as torchaudio returns it
    assert audio.tolist() == samples.T.tolist()


def testF5TtsReadsItsClipWithoutFfmpeg() -> None:
    """Regression: torchaudio 2.9+ needs FFmpeg's DLLs to load, so speaking failed."""
    utilsInfer = pytest.importorskip("f5_tts.infer.utils_infer")
    torchaudio = pytest.importorskip("torchaudio")
    original = utilsInfer.torchaudio
    try:
        readClipsWithoutFfmpeg()
        readClipsWithoutFfmpeg()

        assert isinstance(utilsInfer.torchaudio, SoundfileTorchaudio)
        assert utilsInfer.torchaudio.torchaudio is torchaudio
        assert utilsInfer.torchaudio.transforms is torchaudio.transforms
    finally:
        utilsInfer.torchaudio = original
