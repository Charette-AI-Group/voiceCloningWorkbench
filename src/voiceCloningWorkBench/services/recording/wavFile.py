"""WAV reading, writing and joining with the standard library alone.

Recordings are 16-bit PCM. Keeping this free of numpy means the Record tab
works before any AI package is installed.
"""

from __future__ import annotations

import array
import sys
import wave
from pathlib import Path

from voiceCloningWorkBench.models.recording import Recording
from voiceCloningWorkBench.services.translationService import tr

fullScale = 32768
int16Width = 2
floatWidth = 4


def samplesOf(pcm: bytes) -> array.array:
    """16-bit little-endian PCM as signed integers."""
    usable = len(pcm) - len(pcm) % int16Width
    samples = array.array("h")
    samples.frombytes(pcm[:usable])
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def bytesOf(samples: array.array) -> bytes:
    if sys.byteorder == "big":
        samples = array.array("h", samples)
        samples.byteswap()
    return samples.tobytes()


def writeWav(path: Path, pcm: bytes, sampleRate: int, channels: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(int16Width)
        wav.setframerate(sampleRate)
        wav.writeframes(pcm)
    return path


def readRecording(path: Path) -> Recording:
    with wave.open(str(path), "rb") as wav:
        rate = wav.getframerate()
        frames = wav.getnframes()
        return Recording(
            path=path,
            durationSeconds=frames / rate if rate else 0.0,
            sampleRate=rate,
            channels=wav.getnchannels(),
        )


def peakLevel(pcm: bytes) -> float:
    """Loudest sample in a chunk, 0 (silence) to 1 (full scale)."""
    samples = samplesOf(pcm)
    if not samples:
        return 0.0
    return min(1.0, max(max(samples), -min(samples)) / fullScale)


def applyGain(pcm: bytes, gain: float) -> bytes:
    """Make 16-bit samples louder or quieter, cut off at full scale as a real input is."""
    if gain == 1.0:
        return pcm
    top = fullScale - 1
    scaled = array.array(
        "h", (max(-fullScale, min(top, round(s * gain))) for s in samplesOf(pcm))
    )
    return bytesOf(scaled)


def floatToInt16(pcm: bytes) -> bytes:
    """32-bit float samples to 16-bit, for microphones that only offer float."""
    usable = len(pcm) - len(pcm) % 4
    floats = array.array("f")
    floats.frombytes(pcm[:usable])
    if sys.byteorder == "big":
        floats.byteswap()
    ints = array.array("h", (max(-fullScale, min(fullScale - 1, int(v * 32767))) for v in floats))
    return bytesOf(ints)


def trimSilence(
    pcm: bytes,
    channels: int,
    sampleRate: int,
    threshold: float,
    marginSeconds: float = 0.2,
) -> bytes:
    """Drop the quiet before the first word and after the last.

    Models that use only the first few seconds of a recording would otherwise
    spend them on the pause while the speaker drew breath.
    """
    samples = samplesOf(pcm)
    edges = loudEdges(samples, int(threshold * fullScale))
    if edges is None:
        return b""
    first, last = edges
    margin = int(marginSeconds * sampleRate) * channels
    start = max(0, first - margin)
    end = min(len(samples), last + 1 + margin)
    start -= start % channels
    end -= end % channels
    return bytesOf(samples[start:end])


def loudEdges(samples: array.array, limit: int) -> tuple[int, int] | None:
    """Indexes of the first and last sample louder than limit."""
    first = next((i for i, value in enumerate(samples) if abs(value) > limit), None)
    if first is None:
        return None
    last = next(i for i in range(len(samples) - 1, -1, -1) if abs(samples[i]) > limit)
    return first, last


def joinTakes(
    paths: list[Path],
    outputPath: Path,
    threshold: float,
    gapSeconds: float = 0.3,
) -> float:
    """Join takes into one WAV, quiet ends trimmed, a short pause between.

    Returns the seconds written. Raises ValueError, worded for the user, when
    the takes cannot be joined or hold no speech.
    """
    if not paths:
        raise ValueError(tr("No recordings were selected."))
    params: tuple[int, int] | None = None
    chunks: list[bytes] = []
    for path in paths:
        with wave.open(str(path), "rb") as wav:
            if wav.getsampwidth() != int16Width:
                raise ValueError(tr("{name} is not 16-bit audio.").format(name=path.name))
            current = (wav.getnchannels(), wav.getframerate())
            if params is None:
                params = current
            elif current != params:
                raise ValueError(
                    tr(
                        "{name} was recorded in a different format from {first} ({rate} Hz, "
                        "{channels} channel(s) against {firstRate} Hz, {firstChannels} "
                        "channel(s)). Untick one of them and try again."
                    ).format(
                        name=path.name,
                        first=paths[0].name,
                        rate=current[1],
                        channels=current[0],
                        firstRate=params[1],
                        firstChannels=params[0],
                    )
                )
            pcm = wav.readframes(wav.getnframes())
        trimmed = trimSilence(pcm, current[0], current[1], threshold)
        if trimmed:
            chunks.append(trimmed)
    channels, rate = params
    if not chunks:
        raise ValueError(
            tr(
                "The selected recordings are silent. Check the microphone level on the "
                "Record tab and record again."
            )
        )
    gap = bytes(int(gapSeconds * rate) * channels * int16Width)
    joined = gap.join(chunks)
    writeWav(outputPath, joined, rate, channels)
    return len(joined) / (rate * channels * int16Width)
